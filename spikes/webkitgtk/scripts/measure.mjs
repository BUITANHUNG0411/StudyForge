import { spawn, execFileSync } from "node:child_process";
import { readFileSync, readdirSync } from "node:fs";
import { mkdir, readFile, writeFile, rm } from "node:fs/promises";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const here = path.dirname(fileURLToPath(import.meta.url));
const spikeRoot = path.resolve(here, "..");
const previewPort = 4173;
const previewUrl = `http://127.0.0.1:${previewPort}/`;
const tauriPort = 4444;
const webkitPort = 4455;
const resultsRoot = path.join(spikeRoot, "results");
const measurementPath = path.join(resultsRoot, "measurements.json");
const screenshotsRoot = path.join(resultsRoot, "screenshots");
const tauriBinary = path.join(spikeRoot, "src-tauri", "target", "release", "studyforge-spike");
const shrinkScript = path.join(here, "shrink_png.py");
const tauriDriver = path.join(os.homedir(), ".local", "bin", "tauri-driver");
const webkitDriver = "/usr/bin/WebKitWebDriver";
const miniBrowser = "/usr/libexec/webkit2gtk-4.1/MiniBrowser";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function percentile(values, fraction) {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const rank = Math.min(sorted.length, Math.max(1, Math.ceil(fraction * sorted.length)));
  return sorted[rank - 1];
}

function median(values) {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 0 ? (sorted[mid - 1] + sorted[mid]) / 2 : sorted[mid];
}

function round(value, digits = 3) {
  return value === null || value === undefined ? value : Math.round(value * 10 ** digits) / 10 ** digits;
}

function checkUiResults(label, bundle, initial, afterRight, afterLeft, afterNext, afterPrev, lab) {
  const first = bundle.scenes[0];
  const last = bundle.scenes[2];
  const expectedFirstSteps = first.scene.steps.map((step) => step.caption);
  const expectedLastSteps = last.scene.steps.map((step) => step.caption);
  const checks = {
    initialAtFirstStep: initial.state.sceneIndex === 0 && initial.state.stepIndex === 0,
    arrowRightAdvances: afterRight.state.stepIndex === 1,
    arrowLeftReturns: afterLeft.state.stepIndex === 0,
    nextButtonAdvances: afterNext.state.stepIndex === 1,
    previousButtonReturns: afterPrev.state.stepIndex === 0,
    vietnameseMarkerShown:
      initial.markers.length === 1 && initial.markers[0] === "Do AI tạo, chưa kiểm chứng",
    englishMarkerShown: lab.markers.length === 1 && lab.markers[0] === "AI-generated, unverified",
    textAlternativeFirstOrder: JSON.stringify(initial.steps) === JSON.stringify(expectedFirstSteps),
    textAlternativeLastOrder: JSON.stringify(lab.steps) === JSON.stringify(expectedLastSteps),
  };
  const failed = Object.entries(checks).filter(([, value]) => !value).map(([key]) => key);
  if (failed.length > 0) {
    throw new Error(`${label} UI checks failed: ${failed.join(", ")}`);
  }
  return {
    checks,
    markers: { first: initial.markers, last: lab.markers },
    stepCount: { first: initial.steps.length, last: lab.steps.length },
  };
}

async function webDriverUiChecks(port, sessionId, bundle) {
  const readState = () =>
    executeSync(
      port,
      sessionId,
      "return { state: window.__spike.getState(), markers: Array.from(document.querySelectorAll('.ai-marker')).map(function (e) { return e.textContent; }), steps: Array.from(document.querySelectorAll('.step-list-caption')).map(function (e) { return e.textContent; }) };",
    );
  await executeSync(port, sessionId, "window.__spike.setView(0, 0); return true;");
  const initial = await readState();
  await executeSync(port, sessionId, "window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true })); return true;");
  await sleep(90);
  const afterRight = await readState();
  await executeSync(port, sessionId, "window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft', bubbles: true })); return true;");
  await sleep(90);
  const afterLeft = await readState();
  await executeSync(port, sessionId, "document.querySelector('.control-button.is-primary').click(); return true;");
  await sleep(90);
  const afterNext = await readState();
  await executeSync(port, sessionId, "document.querySelector('.control-button:not(.is-primary)').click(); return true;");
  await sleep(90);
  const afterPrev = await readState();
  await executeSync(port, sessionId, "window.__spike.setView(2, 0); return true;");
  await sleep(90);
  const lab = await readState();
  await executeSync(port, sessionId, "window.__spike.setView(0, 0); return true;");
  return checkUiResults("webdriver", bundle, initial, afterRight, afterLeft, afterNext, afterPrev, lab);
}

async function chromiumUiChecks(page, bundle) {
  const readState = () =>
    page.evaluate(() => ({
      state: window.__spike.getState(),
      markers: Array.from(document.querySelectorAll(".ai-marker")).map((element) => element.textContent),
      steps: Array.from(document.querySelectorAll(".step-list-caption")).map((element) => element.textContent),
    }));
  await page.evaluate(() => window.__spike.setView(0, 0));
  const initial = await readState();
  await page.keyboard.press("ArrowRight");
  await page.waitForTimeout(90);
  const afterRight = await readState();
  await page.keyboard.press("ArrowLeft");
  await page.waitForTimeout(90);
  const afterLeft = await readState();
  await page.locator(".control-button.is-primary").click();
  await page.waitForTimeout(90);
  const afterNext = await readState();
  await page.locator(".control-button:not(.is-primary)").click();
  await page.waitForTimeout(90);
  const afterPrev = await readState();
  await page.evaluate(() => window.__spike.setView(2, 0));
  await page.waitForTimeout(90);
  const lab = await readState();
  await page.evaluate(() => window.__spike.setView(0, 0));
  return checkUiResults("chromium", bundle, initial, afterRight, afterLeft, afterNext, afterPrev, lab);
}

function waitForPort(port, timeoutMs = 8000) {
  const started = Date.now();
  return new Promise((resolve, reject) => {
    const attempt = () => {
      const socket = net.createConnection({ host: "127.0.0.1", port });
      socket.once("connect", () => {
        socket.destroy();
        resolve();
      });
      socket.once("error", () => {
        socket.destroy();
        if (Date.now() - started > timeoutMs) {
          reject(new Error(`port ${port} did not open`));
        } else {
          setTimeout(attempt, 100);
        }
      });
    };
    attempt();
  });
}

function spawnManaged(command, args, options = {}) {
  const child = spawn(command, args, {
    stdio: ["ignore", "pipe", "pipe"],
    ...options,
  });
  child.stdout?.on("data", () => {});
  child.stderr?.on("data", () => {});
  return child;
}

async function stopChild(child) {
  if (!child || child.exitCode !== null) return;
  child.kill("SIGTERM");
  await Promise.race([
    new Promise((resolve) => child.once("exit", resolve)),
    sleep(2000),
  ]);
  if (child.exitCode === null) {
    child.kill("SIGKILL");
    await Promise.race([
      new Promise((resolve) => child.once("exit", resolve)),
      sleep(1000),
    ]);
  }
}

async function webdriverCall(port, method, pathname, body, timeoutMs = 30000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`http://127.0.0.1:${port}${pathname}`, {
      method,
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
    const text = await response.text();
    let parsed = {};
    if (text) {
      try {
        parsed = JSON.parse(text);
      } catch {
        parsed = { raw: text };
      }
    }
    if (!response.ok) {
      throw new Error(`WebDriver ${method} ${pathname} -> ${response.status}: ${JSON.stringify(parsed)}`);
    }
    return parsed.value;
  } finally {
    clearTimeout(timer);
  }
}

async function executeSync(port, sessionId, script, args = []) {
  return webdriverCall(port, "POST", `/session/${sessionId}/execute/sync`, { script, args });
}

function readComm(pid) {
  try {
    return readFileSync(`/proc/${pid}/comm`, "utf8").trim();
  } catch {
    return "unknown";
  }
}

function readChildrenPids(pid) {
  try {
    const raw = readFileSync(`/proc/${pid}/task/${pid}/children`, "utf8").trim();
    if (!raw) return [];
    return raw
      .split(/\s+/)
      .map((value) => Number(value))
      .filter((value) => Number.isInteger(value) && value > 0);
  } catch {
    return [];
  }
}

function readRssKiB(pid) {
  try {
    const raw = readFileSync(`/proc/${pid}/status`, "utf8");
    const line = raw.split("\n").find((item) => item.startsWith("VmRSS:"));
    if (!line) return 0;
    return Number(line.trim().split(/\s+/)[1]) || 0;
  } catch {
    return 0;
  }
}

function sampleMemory(rootPid) {
  const seen = new Set();
  const stack = [rootPid];
  let total = 0;
  let main = 0;
  let children = 0;
  const names = [];
  while (stack.length > 0) {
    const pid = stack.pop();
    if (seen.has(pid)) continue;
    seen.add(pid);
    const rss = readRssKiB(pid);
    total += rss;
    if (pid === rootPid) main += rss;
    else children += rss;
    names.push(`${readComm(pid)}:${pid}`);
    stack.push(...readChildrenPids(pid));
  }
  return {
    total,
    main,
    children,
    processCount: seen.size,
    names,
  };
}

function startMemorySampler(rootPid) {
  const samples = [];
  const started = Date.now();
  const record = () => {
    const sample = sampleMemory(rootPid);
    samples.push({
      atMs: Date.now() - started,
      totalKiB: sample.total,
      mainKiB: sample.main,
      childrenKiB: sample.children,
      processCount: sample.processCount,
      names: sample.names,
    });
  };
  record();
  const timer = setInterval(record, 100);
  return {
    stop() {
      clearInterval(timer);
      record();
      const peakTotal = samples.reduce((best, item) => (item.totalKiB > best.totalKiB ? item : best), samples[0]);
      const peakMain = samples.reduce((best, item) => (item.mainKiB > best.mainKiB ? item : best), samples[0]);
      const peakChildren = samples.reduce((best, item) => (item.childrenKiB > best.childrenKiB ? item : best), samples[0]);
      return {
        peakTotalRssMiB: round(peakTotal.totalKiB / 1024, 2),
        peakMainRssMiB: round(peakMain.mainKiB / 1024, 2),
        peakChildrenRssMiB: round(peakChildren.childrenKiB / 1024, 2),
        peakProcessCount: Math.max(...samples.map((item) => item.processCount)),
        samples: samples.length,
        processesAtPeak: peakTotal.names,
      };
    },
  };
}

function findChromiumRoot() {
  for (const entry of readdirSync("/proc")) {
    if (!/^\d+$/.test(entry)) continue;
    const pid = Number(entry);
    let cmdline = "";
    try {
      cmdline = readFileSync(`/proc/${pid}/cmdline`, "utf8").replace(/\0/g, " ");
    } catch {
      continue;
    }
    if (cmdline.includes("chrome-headless-shell") && !cmdline.includes("--type=")) {
      return pid;
    }
  }
  return null;
}

function collectSystemInfo() {
  const osRelease = readFileSync("/etc/os-release", "utf8");
  const pretty = osRelease.match(/^PRETTY_NAME="?([^"\n]+)"?/m)?.[1] ?? "unknown";
  const kernel = os.release();
  const sessionType = process.env.XDG_SESSION_TYPE ?? "unknown";
  const waylandDisplay = process.env.WAYLAND_DISPLAY ?? null;
  const cpuModel = os.cpus()?.[0]?.model ?? "unknown";
  const totalMemoryGb = round(os.totalmem() / 1024 ** 3, 1);
  let webkitVersion = "unknown";
  try {
    webkitVersion = execFileSync("rpm", ["-q", "--qf", "%{VERSION}-%{RELEASE}", "webkit2gtk4.1"], {
      encoding: "utf8",
    }).trim();
  } catch {
    // Keep unknown when rpm is unavailable.
  }
  return {
    hostname: os.hostname(),
    os: pretty,
    kernel,
    cpuModel,
    cpuCount: os.cpus().length,
    totalMemoryGb,
    sessionType,
    waylandDisplay,
    display: process.env.DISPLAY ?? null,
    webkit2gtkVersion: webkitVersion,
    nodeVersion: process.version,
    measuredAt: new Date().toISOString(),
  };
}

async function runBrowserBenchmark(startBenchmark, getBenchmark, timeoutMs = 30000) {
  const started = Date.now();
  await startBenchmark();
  while (Date.now() - started < timeoutMs) {
    const result = await getBenchmark();
    if (result !== null && result !== undefined) {
      if (result.error) throw new Error(`benchmark failed in page: ${result.error}`);
      return result;
    }
    await sleep(120);
  }
  throw new Error("benchmark timed out");
}

async function screenshotsWebDriver(port, sessionId, engineDir, scenes) {
  for (let sceneIndex = 0; sceneIndex < scenes.length; sceneIndex += 1) {
    const fixture = scenes[sceneIndex];
    for (let stepIndex = 0; stepIndex < fixture.scene.steps.length; stepIndex += 1) {
      await executeSync(port, sessionId, "return window.__spike.setView(arguments[0], arguments[1]);", [sceneIndex, stepIndex]);
      await sleep(380);
      const shot = await webdriverCall(port, "GET", `/session/${sessionId}/screenshot`);
      const target = path.join(engineDir, `${fixture.key}-step-${stepIndex + 1}.png`);
      await writeFile(target, Buffer.from(shot, "base64"));
      execFileSync("python3", [shrinkScript, target], { stdio: "ignore" });
    }
  }
}

async function runWebDriverEngine({ engine, driverProcess, port, createSession, prepareSession, scenes, bundle }) {
  const runs = [];
  const resourceChecks = [];
  const screenshots = [];
  for (let runIndex = 0; runIndex < 3; runIndex += 1) {
    let sessionId = null;
    try {
      const session = await createSession();
      sessionId = session.sessionId;
      const pid = session.pid;
      await prepareSession(sessionId, pid);
      let state = null;
      const readyStarted = Date.now();
      while (Date.now() - readyStarted < 15000) {
        state = await executeSync(port, sessionId, "return window.__spikeReady && window.__spike ? window.__spike.getState() : null;");
        if (state) break;
        await sleep(50);
      }
      if (!state) throw new Error("page did not become ready");
      let uiChecks = null;
      if (runIndex === 0) uiChecks = await webDriverUiChecks(port, sessionId, bundle);
      const resources = await executeSync(
        port,
        sessionId,
        "return { resources: performance.getEntriesByType('resource').map(function (e) { return e.name; }), canvasCount: document.querySelectorAll('canvas').length };",
      );
      resourceChecks.push(resources);
      const sampler = startMemorySampler(pid);
      let benchmark;
      try {
        benchmark = await runBrowserBenchmark(
          () => executeSync(port, sessionId, "return window.__spike.startBenchmark();"),
          () => executeSync(port, sessionId, "return window.__spike.getBenchmark();"),
        );
      } finally {
        const memory = sampler.stop();
        runs.push({
          engine,
          run: runIndex + 1,
          pid,
          firstRenderMs: round(state.firstRenderMs),
          launchToFirstRenderMs: round(state.launchToFirstRenderMs),
          viewport: state.viewport,
          devicePixelRatio: state.devicePixelRatio,
          userAgent: state.userAgent,
          reducedMotion: state.reducedMotion,
          nominalFrameMs: round(benchmark.nominalFrameMs),
          frameCount: benchmark.frameCount,
          medianFrameMs: round(benchmark.medianFrameMs),
          p95FrameMs: round(benchmark.p95FrameMs),
          droppedFrames: benchmark.droppedFrames,
          droppedFrameThresholdMs: benchmark.droppedFrameThresholdMs,
          maxFrameMs: round(benchmark.maxFrameMs),
          totalDurationMs: round(benchmark.totalDurationMs),
          frameIntervalsMs: benchmark.frameIntervalsMs,
          scenesVisited: benchmark.scenesVisited,
          memory,
          resources: resources.resources,
          canvasCount: resources.canvasCount,
          uiChecks,
          completedAt: benchmark.completedAt,
        });
      }
      if (runIndex === 0 && (engine === "tauri" || engine === "webkitgtk")) {
        const engineDir = path.join(screenshotsRoot, engine);
        await mkdir(engineDir, { recursive: true });
        await screenshotsWebDriver(port, sessionId, engineDir, scenes);
        for (const fixture of scenes) {
          for (let stepIndex = 0; stepIndex < fixture.scene.steps.length; stepIndex += 1) {
            screenshots.push(
              path.relative(spikeRoot, path.join(engineDir, `${fixture.key}-step-${stepIndex + 1}.png`)),
            );
          }
        }
      }
    } finally {
      if (sessionId) {
        try {
          await webdriverCall(port, "DELETE", `/session/${sessionId}`);
        } catch {
          // Session teardown is best-effort; script fails on the original error.
        }
        await sleep(180);
      }
    }
  }
  return { runs, resourceChecks, screenshots };
}

async function measureTauri(bundle) {
  const scenes = bundle.scenes;
  const driver = spawnManaged(tauriDriver, ["--port", String(tauriPort), "--native-driver", webkitDriver], { cwd: spikeRoot });
  try {
    await waitForPort(tauriPort);
    return await runWebDriverEngine({
      engine: "tauri",
      driverProcess: driver,
      port: tauriPort,
      scenes,
      bundle,
      createSession: async () => {
        const value = await webdriverCall(tauriPort, "POST", "/session", {
          capabilities: { alwaysMatch: { "tauri:options": { application: tauriBinary } } },
        });
        const capabilities = value.capabilities ?? {};
        return {
          sessionId: value.sessionId,
          pid: capabilities["webkit:processID"],
        };
      },
      prepareSession: async () => {},
    });
  } finally {
    await stopChild(driver);
  }
}

async function measureSystemWebKitGTK(bundle) {
  const scenes = bundle.scenes;
  const driver = spawnManaged(webkitDriver, [`--port=${webkitPort}`, "--host=127.0.0.1"], { cwd: spikeRoot });
  try {
    await waitForPort(webkitPort);
    return await runWebDriverEngine({
      engine: "webkitgtk",
      driverProcess: driver,
      port: webkitPort,
      scenes,
      bundle,
      createSession: async () => {
        const value = await webdriverCall(webkitPort, "POST", "/session", {
          capabilities: {
            alwaysMatch: {
              browserName: "MiniBrowser",
              "webkitgtk:browserOptions": { binary: miniBrowser, args: ["--automation"] },
            },
          },
        });
        const capabilities = value.capabilities ?? {};
        return {
          sessionId: value.sessionId,
          pid: capabilities["webkit:processID"],
        };
      },
      prepareSession: async (sessionId) => {
        await webdriverCall(webkitPort, "POST", `/session/${sessionId}/window/rect`, {
          x: 0,
          y: 0,
          width: 1100,
          height: 836,
        });
        await webdriverCall(webkitPort, "POST", `/session/${sessionId}/url`, { url: previewUrl });
      },
    });
  } finally {
    await stopChild(driver);
  }
}

async function measureChromium(bundle) {
  const scenes = bundle.scenes;
  const runs = [];
  const resourceChecks = [];
  for (let runIndex = 0; runIndex < 3; runIndex += 1) {
    const browser = await chromium.launch({ headless: true });
    try {
      const context = await browser.newContext({
        viewport: { width: 1100, height: 800 },
        deviceScaleFactor: 1,
      });
      const page = await context.newPage();
      const pageRequests = [];
      page.on("request", (request) => pageRequests.push(request.url()));
      const remoteRequests = [];
      page.on("request", (request) => {
        const url = request.url();
        if (!url.startsWith(previewUrl) && !url.startsWith("data:")) remoteRequests.push(url);
      });
      await page.goto(previewUrl, { waitUntil: "load" });
      await page.waitForFunction(() => window.__spikeReady === true && Boolean(window.__spike), null, { timeout: 15000 });
      const state = await page.evaluate(() => window.__spike.getState());
      let uiChecks = null;
      if (runIndex === 0) uiChecks = await chromiumUiChecks(page, bundle);
      const resources = await page.evaluate(() => ({
        resources: performance.getEntriesByType("resource").map((entry) => entry.name),
        canvasCount: document.querySelectorAll("canvas").length,
      }));
      resourceChecks.push({ ...resources, requests: pageRequests, remoteRequests });
      const rootPid = findChromiumRoot();
      if (!rootPid) throw new Error("could not find Chromium root process");
      const sampler = startMemorySampler(rootPid);
      let benchmark;
      try {
        benchmark = await runBrowserBenchmark(
          () => page.evaluate(() => window.__spike.startBenchmark()),
          () => page.evaluate(() => window.__spike.getBenchmark()),
        );
      } finally {
        const memory = sampler.stop();
        runs.push({
          engine: "chromium",
          run: runIndex + 1,
          pid: rootPid,
          firstRenderMs: round(state.firstRenderMs),
          launchToFirstRenderMs: null,
          viewport: state.viewport,
          devicePixelRatio: state.devicePixelRatio,
          userAgent: state.userAgent,
          reducedMotion: state.reducedMotion,
          nominalFrameMs: round(benchmark.nominalFrameMs),
          frameCount: benchmark.frameCount,
          medianFrameMs: round(benchmark.medianFrameMs),
          p95FrameMs: round(benchmark.p95FrameMs),
          droppedFrames: benchmark.droppedFrames,
          droppedFrameThresholdMs: benchmark.droppedFrameThresholdMs,
          maxFrameMs: round(benchmark.maxFrameMs),
          totalDurationMs: round(benchmark.totalDurationMs),
          frameIntervalsMs: benchmark.frameIntervalsMs,
          scenesVisited: benchmark.scenesVisited,
          memory,
          resources: resources.resources,
          requests: pageRequests,
          remoteRequests,
          canvasCount: resources.canvasCount,
          uiChecks,
          completedAt: benchmark.completedAt,
        });
      }
      await context.close();
    } finally {
      await browser.close();
      await sleep(120);
    }
  }
  return { runs, resourceChecks, screenshots: [] };
}

function summarizeEngine(runs) {
  const fields = [
    "firstRenderMs",
    "launchToFirstRenderMs",
    "medianFrameMs",
    "p95FrameMs",
    "droppedFrames",
    "maxFrameMs",
    "totalDurationMs",
  ];
  const summary = {};
  for (const field of fields) {
    const values = runs.map((run) => run[field]).filter((value) => typeof value === "number");
    if (values.length === 0) {
      summary[field] = null;
      continue;
    }
    summary[field] = {
      min: round(Math.min(...values)),
      median: round(median(values)),
      max: round(Math.max(...values)),
    };
  }
  summary.memoryPeakTotalRssMiB = {
    min: round(Math.min(...runs.map((run) => run.memory.peakTotalRssMiB))),
    median: round(median(runs.map((run) => run.memory.peakTotalRssMiB))),
    max: round(Math.max(...runs.map((run) => run.memory.peakTotalRssMiB))),
  };
  summary.frameCountTotal = runs.reduce((sum, run) => sum + run.frameCount, 0);
  return summary;
}

function validateResources(engine, resourceChecks) {
  const bad = [];
  for (const check of resourceChecks) {
    for (const url of [...(check.resources ?? []), ...(check.requests ?? [])]) {
      if (typeof url !== "string") continue;
      if (url.startsWith("data:")) continue;
      if (
        url.startsWith(previewUrl) ||
        url.startsWith("http://127.0.0.1:4173/") ||
        url.startsWith("tauri://localhost/") ||
        url.startsWith("http://tauri.localhost/")
      ) {
        continue;
      }
      bad.push(url);
    }
    if (check.canvasCount !== 0) bad.push(`canvasCount=${check.canvasCount}`);
    for (const remote of check.remoteRequests ?? []) bad.push(remote);
  }
  if (bad.length > 0) {
    throw new Error(`${engine} loaded unexpected resources or canvas: ${bad.join(", ")}`);
  }
}

async function main() {
  const bundle = JSON.parse(await readFile(path.join(spikeRoot, "src", "data", "scenes.json"), "utf8"));
  const preview = spawnManaged(
    process.execPath,
    [path.join(spikeRoot, "node_modules", "vite", "bin", "vite.js"), "preview", "--host", "127.0.0.1", "--port", String(previewPort), "--strictPort"],
    { cwd: spikeRoot },
  );
  try {
    await waitForPort(previewPort);
    await mkdir(screenshotsRoot, { recursive: true });
    for (const engine of ["tauri", "webkitgtk", "chromium"]) {
      await rm(path.join(screenshotsRoot, engine), { recursive: true, force: true });
      await mkdir(path.join(screenshotsRoot, engine), { recursive: true });
    }

    const tauri = await measureTauri(bundle);
    validateResources("tauri", tauri.resourceChecks);
    console.log(`tauri done (${tauri.runs.length} runs)`);

    const webkitgtk = await measureSystemWebKitGTK(bundle);
    validateResources("webkitgtk", webkitgtk.resourceChecks);
    console.log(`webkitgtk done (${webkitgtk.runs.length} runs)`);

    const chromiumResult = await measureChromium(bundle);
    validateResources("chromium", chromiumResult.resourceChecks);
    console.log(`chromium done (${chromiumResult.runs.length} runs)`);

    const screenshots = [...tauri.screenshots, ...webkitgtk.screenshots].sort();
    const engines = {
      tauri: {
        description: "Tauri v2 app on system WebKitGTK 2.54.3",
        runs: tauri.runs,
        summary: summarizeEngine(tauri.runs),
      },
      webkitgtk: {
        description: "System WebKitGTK MiniBrowser driven by WebKitWebDriver",
        runs: webkitgtk.runs,
        summary: summarizeEngine(webkitgtk.runs),
      },
      chromium: {
        description: "Playwright Chromium headless shell (Python/Playwright-launched)",
        runs: chromiumResult.runs,
        summary: summarizeEngine(chromiumResult.runs),
      },
    };
    const output = {
      schemaVersion: 1,
      system: collectSystemInfo(),
      definition: {
        timeToFirstRender:
          "performance.now() at the first requestAnimationFrame callback after the initial scene commit, measured inside the page from its navigation timeOrigin.",
        launchToFirstRender:
          "Tauri only: milliseconds from Rust startup Instant to the first-render IPC call startup_elapsed_ms.",
        frameTimes:
          "requestAnimationFrame deltas collected while automatically stepping through every step of all three scenes with 420 ms per transition; median and nearest-rank 95th percentile.",
        droppedFrame:
          "A requestAnimationFrame interval greater than 1.5 times the median idle frame interval measured over 30 frames before stepping.",
        memory:
          "Peak summed VmRSS of the engine root process plus all descendant processes sampled every 100 ms while the stepping benchmark ran.",
      },
      engines,
      screenshots,
    };
    await writeFile(measurementPath, `${JSON.stringify(output, null, 2)}\n`, "utf8");
    console.log(`wrote ${measurementPath}; screenshots: ${screenshots.length}`);
  } finally {
    await stopChild(preview);
  }
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
