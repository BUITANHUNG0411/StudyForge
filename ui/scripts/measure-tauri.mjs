// Measure frame pacing while stepping the recorded GPIO scene in the built Tauri app.
// Prerequisites: npx tauri build --debug --no-bundle, tauri-driver and WebKitWebDriver.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const uiRoot = path.resolve(here, "..");
const repoRoot = path.resolve(uiRoot, "..");
const binary = path.join(uiRoot, "src-tauri", "target", "debug", "studyforge");
const tauriDriver = path.join(os.homedir(), ".local", "bin", "tauri-driver");
const webkitDriver = "/usr/bin/WebKitWebDriver";
const lessonPath = path.join(repoRoot, "samples", "vi-gpio", "lesson.md");
const driverPort = 4455;
const outputPath = process.argv[2] ? path.resolve(process.argv[2]) : null;

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function waitForPort(port, timeoutMs = 10_000) {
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
        if (Date.now() - started > timeoutMs) reject(new Error(`port ${port} did not open`));
        else setTimeout(attempt, 100);
      });
    };
    attempt();
  });
}

async function webdriver(method, pathname, body, timeoutMs = 30_000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`http://127.0.0.1:${driverPort}${pathname}`, {
      method,
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
    const text = await response.text();
    const parsed = text ? JSON.parse(text) : {};
    if (!response.ok) throw new Error(`WebDriver ${method} ${pathname} -> ${response.status}: ${text}`);
    return parsed.value;
  } finally {
    clearTimeout(timer);
  }
}

async function execute(sessionId, script, args = []) {
  return webdriver("POST", `/session/${sessionId}/execute/sync`, { script, args });
}

async function stopChild(child) {
  if (!child || child.exitCode !== null) return;
  child.kill("SIGTERM");
  await Promise.race([new Promise((resolve) => child.once("exit", resolve)), sleep(2000)]);
  if (child.exitCode === null) {
    child.kill("SIGKILL");
    await Promise.race([new Promise((resolve) => child.once("exit", resolve)), sleep(1000)]);
  }
}

function apiProcesses() {
  let count = 0;
  for (const entry of readdirSync("/proc")) {
    if (!/^\d+$/.test(entry)) continue;
    try {
      const cmdline = readFileSync(`/proc/${entry}/cmdline`, "utf8").replace(/\0/g, " ");
      if (cmdline.includes(".venv/bin/python") && cmdline.includes("-m api")) count += 1;
    } catch {
      // Processes can exit while scanning.
    }
  }
  return count;
}

async function openReader(sessionId) {
  const deadline = Date.now() + 25_000;
  let ready = false;
  while (Date.now() < deadline) {
    const state = await execute(
      sessionId,
      `const start = document.querySelector('[data-testid="start-run"]');
       const selected = document.querySelector('[data-testid="selected-lesson"]');
       return { start: Boolean(start && !start.disabled), selected: selected ? selected.textContent : null };`,
    );
    if (state?.start && String(state.selected).includes("lesson.md")) {
      ready = true;
      break;
    }
    await sleep(150);
  }
  if (!ready) throw new Error("Tauri app did not become ready");
  await execute(sessionId, "document.querySelector('[data-testid=\"start-run\"]').click(); return true;");
  const runDeadline = Date.now() + 30_000;
  let done = false;
  while (Date.now() < runDeadline) {
    const state = await execute(
      sessionId,
      `const card = document.querySelector('[data-testid="done-card"]');
       const open = document.querySelector('[data-testid="open-lesson"]');
       const error = document.querySelector('[data-testid="error-card"]');
       return { done: Boolean(card), open: Boolean(open && !open.disabled), error: error ? error.textContent : null };`,
    );
    if (state?.error) throw new Error(`run failed in Tauri UI: ${state.error}`);
    if (state?.done && state.open) {
      done = true;
      break;
    }
    await sleep(150);
  }
  if (!done) throw new Error("Tauri run did not complete");
  await execute(sessionId, "document.querySelector('[data-testid=\"open-lesson\"]').click(); return true;");
  const readerDeadline = Date.now() + 20_000;
  while (Date.now() < readerDeadline) {
    const readyScene = await execute(
      sessionId,
      `const scene = document.querySelector('[data-testid="scene-viewer"]');
       if (scene) scene.scrollIntoView({ block: 'center' });
       return Boolean(scene);`,
    );
    if (readyScene) {
      await sleep(400);
      return;
    }
    await sleep(150);
  }
  throw new Error("scene viewer did not open in Tauri reader");
}

async function measureRun(runIndex) {
  const value = await webdriver("POST", "/session", {
    capabilities: { alwaysMatch: { "tauri:options": { application: binary } } },
  });
  const sessionId = value.sessionId;
  if (!sessionId) throw new Error("Tauri session was not created");
  try {
    await openReader(sessionId);
    await execute(
      sessionId,
      `const scene = document.querySelector('[data-testid="scene-viewer"]');
       if (scene) scene.scrollIntoView({ block: 'center' });
       window.__sfMeasure = { done: false, phase: 'idle' };
       const idle = [];
       let previous = null;
       let idleSamples = 0;
       const idleLoop = (timestamp) => {
         if (previous !== null) idle.push(timestamp - previous);
         previous = timestamp;
         idleSamples += 1;
         if (idleSamples < 31) requestAnimationFrame(idleLoop);
         else {
           idle.sort((a, b) => a - b);
           window.__sfMeasure = { done: false, phase: 'stepping', nominalFrameMs: idle[Math.floor(idle.length / 2)] || 16.7 };
         }
       };
       requestAnimationFrame(idleLoop);
       return true;`,
    );
    const idleDeadline = Date.now() + 5000;
    while (Date.now() < idleDeadline) {
      const phase = await execute(sessionId, "return window.__sfMeasure ? window.__sfMeasure.phase : null;");
      if (phase === "stepping") break;
      await sleep(60);
    }
    await execute(
      sessionId,
      `const measure = window.__sfMeasure;
       const scene = document.querySelector('[data-testid="scene-viewer"]');
       scene.scrollIntoView({ block: 'center' });
       scene.focus({ preventScroll: true });
       const intervals = [];
       let previous = null;
       let recording = true;
       const loop = (timestamp) => {
         if (!recording) return;
         if (previous !== null) intervals.push(timestamp - previous);
         previous = timestamp;
         requestAnimationFrame(loop);
       };
       requestAnimationFrame((timestamp) => {
         previous = timestamp;
         requestAnimationFrame(loop);
       });
       const targets = [0, 1, 2, 3, 2, 1, 0, 1, 2, 3];
       let current = 0;
       let cursor = 0;
       const startedAt = performance.now();
       const go = () => {
         if (cursor >= targets.length) {
           recording = false;
           const sorted = [...intervals].sort((a, b) => a - b);
           const count = sorted.length;
           const median = count ? sorted[Math.floor(count / 2)] : 0;
           const p95Index = count ? Math.max(0, Math.ceil(0.95 * count) - 1) : 0;
           const threshold = measure.nominalFrameMs * 1.5;
           const dropped = intervals.filter((value) => value > threshold).length;
           const aboveSpikeThreshold = intervals.filter((value) => value > 25.5).length;
           measure.result = {
             nominalFrameMs: measure.nominalFrameMs,
             frameCount: count,
             medianFrameMs: median,
             p95FrameMs: count ? sorted[p95Index] : 0,
             droppedFrames: dropped,
             droppedFrameThresholdMs: threshold,
             framesAbove25_5Ms: aboveSpikeThreshold,
             maxFrameMs: count ? sorted[count - 1] : 0,
             totalDurationMs: performance.now() - startedAt,
             frameIntervalsMs: intervals.map((value) => Math.round(value * 1000) / 1000),
           };
           measure.done = true;
           measure.phase = 'done';
           return;
         }
         const target = targets[cursor];
         cursor += 1;
         while (current < target) {
           const button = document.querySelector('[data-testid="scene-next"]');
           if (!button || button.disabled) break;
           button.click();
           current += 1;
         }
         while (current > target) {
           const button = document.querySelector('[data-testid="scene-previous"]');
           if (!button || button.disabled) break;
           button.click();
           current -= 1;
         }
         setTimeout(go, cursor === 1 ? 360 : 420);
       };
       setTimeout(go, 0);
       return true;`,
    );
    const deadline = Date.now() + 20_000;
    let result = null;
    while (Date.now() < deadline) {
      result = await execute(
        sessionId,
        "return window.__sfMeasure && window.__sfMeasure.done ? window.__sfMeasure.result : null;",
      );
      if (result) break;
      await sleep(150);
    }
    if (!result) throw new Error(`measurement run ${runIndex} timed out`);
    return result;
  } finally {
    try {
      await webdriver("DELETE", `/session/${sessionId}`, undefined, 5_000);
    } catch {
      // Best-effort session cleanup.
    }
    await sleep(500);
  }
}

function summarize(runs) {
  const medians = runs.map((run) => run.medianFrameMs).sort((a, b) => a - b);
  const p95s = runs.map((run) => run.p95FrameMs).sort((a, b) => a - b);
  const dropped = runs.map((run) => run.droppedFrames).sort((a, b) => a - b);
  const maxFrames = runs.map((run) => run.maxFrameMs).sort((a, b) => a - b);
  const frameCounts = runs.map((run) => run.frameCount).sort((a, b) => a - b);
  const aboveSpike = runs.map((run) => run.framesAbove25_5Ms).sort((a, b) => a - b);
  const middle = (values) => values[Math.floor(values.length / 2)];
  return {
    runs: runs.length,
    medianFrameMs: middle(medians),
    p95FrameMs: middle(p95s),
    droppedFramesByNominalIdle: middle(dropped),
    framesAbove25_5Ms: middle(aboveSpike),
    frameCount: middle(frameCounts),
    maxFrameMs: middle(maxFrames),
  };
}

if (!existsSync(binary)) throw new Error(`missing debug binary ${binary}; run npx tauri build --debug --no-bundle`);
if (!existsSync(tauriDriver)) throw new Error(`missing tauri-driver at ${tauriDriver}`);
if (!existsSync(webkitDriver)) throw new Error(`missing WebKitWebDriver at ${webkitDriver}`);

const beforeProcesses = apiProcesses();
const driver = spawn(tauriDriver, ["--port", String(driverPort), "--native-driver", webkitDriver], {
  cwd: uiRoot,
  env: {
    ...process.env,
    STUDYFORGE_TEST_ADAPTER: "recorded_adapter",
    STUDYFORGE_TEST_LESSON: lessonPath,
  },
  stdio: ["ignore", "pipe", "pipe"],
});
driver.stdout?.on("data", () => {});
driver.stderr?.on("data", () => {});
try {
  await waitForPort(driverPort);
  const runs = [];
  for (let runIndex = 0; runIndex < 3; runIndex += 1) {
    const result = await measureRun(runIndex + 1);
    runs.push(result);
    console.log(
      `run ${runIndex + 1}: median ${result.medianFrameMs.toFixed(2)} ms, p95 ${result.p95FrameMs.toFixed(2)} ms, >25.5 ms ${result.framesAbove25_5Ms}/${result.frameCount}, max ${result.maxFrameMs.toFixed(2)} ms (idle nominal ${result.nominalFrameMs.toFixed(1)} ms; 1.5x-nominal drops ${result.droppedFrames})`,
    );
  }
  const output = {
    measuredAt: new Date().toISOString(),
    app: "Tauri debug build (npx tauri build --debug --no-bundle)",
    scene: "vi-gpio recorded scene (steps 0→3→0→3), 10 step transitions over ~4.1 s per run",
    definition:
      "rAF frame intervals while stepping; p95 nearest-rank; framesAbove25_5Ms uses the spike's 25.5 ms threshold (1.5×17 ms WebKitGTK nominal); droppedFrames uses 1.5× the 30-frame idle rAF median; 3 fresh app launches",
    runs,
    summary: summarize(runs),
  };
  if (outputPath) {
    mkdirSync(path.dirname(outputPath), { recursive: true });
    writeFileSync(outputPath, `${JSON.stringify(output, null, 2)}\n`, "utf8");
  }
  console.log(JSON.stringify({ summary: output.summary, runs: runs.map(({ frameIntervalsMs: _frames, ...rest }) => rest) }, null, 2));
  const deadline = Date.now() + 4000;
  while (Date.now() < deadline && apiProcesses() > beforeProcesses) await sleep(100);
  if (apiProcesses() > beforeProcesses) throw new Error("API sidecar still running after measurement");
} finally {
  await stopChild(driver);
}
