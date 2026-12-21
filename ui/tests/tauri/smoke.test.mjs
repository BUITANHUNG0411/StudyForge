import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const uiRoot = path.resolve(here, "..", "..");
const repoRoot = path.resolve(uiRoot, "..");
const binary = path.join(uiRoot, "src-tauri", "target", "debug", "studyforge");
const tauriDriver = path.join(os.homedir(), ".local", "bin", "tauri-driver");
const webkitDriver = "/usr/bin/WebKitWebDriver";
const lessonPath = path.join(repoRoot, "samples", "vi-gpio", "lesson.md");
const driverPort = 4454;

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

function apiProcesses() {
  const count = { value: 0 };
  for (const entry of readdirSync("/proc")) {
    if (!/^\d+$/.test(entry)) continue;
    try {
      const cmdline = readFileSync(`/proc/${entry}/cmdline`, "utf8").replace(/\0/g, " ");
      if (cmdline.includes(".venv/bin/python") && cmdline.includes("-m api")) count.value += 1;
    } catch {
      // Processes can exit while scanning.
    }
  }
  return count.value;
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

async function readSceneState(sessionId) {
  return execute(
    sessionId,
    `const scene = document.querySelector('[data-testid="scene-viewer"]');
     if (!scene) return { present: false };
     const caption = scene.querySelector('[data-testid="scene-step-caption"]');
     const counter = scene.querySelector('[data-testid="scene-step-counter"]');
     const marker = scene.querySelectorAll('[data-testid="ai-marker"]');
     const next = scene.querySelector('[data-testid="scene-next"]');
     const previous = scene.querySelector('[data-testid="scene-previous"]');
     return {
       present: true,
       step: scene.getAttribute('data-step-index'),
       caption: caption ? caption.textContent : null,
       counter: counter ? counter.textContent : null,
       markerCount: marker.length,
       marker: marker[0] ? marker[0].textContent : null,
       steps: scene.querySelectorAll('[data-testid="scene-text-alternative"] li').length,
       nextDisabled: next ? next.disabled : null,
       previousDisabled: previous ? previous.disabled : null
     };`,
  );
}

async function waitForSceneStep(sessionId, step, timeoutMs = 5000) {
  const deadline = Date.now() + timeoutMs;
  let state = null;
  while (Date.now() < deadline) {
    state = await readSceneState(sessionId);
    if (state?.present && state.step === String(step)) return state;
    await sleep(100);
  }
  return state;
}

test("Tauri app runs a recorded lesson through the real API and stops its sidecar on close", async () => {
  assert.equal(existsSync(binary), true, `missing debug binary ${binary}; run npx tauri build --debug --no-bundle`);
  assert.equal(existsSync(tauriDriver), true, `missing tauri-driver at ${tauriDriver}`);
  assert.equal(existsSync(webkitDriver), true, `missing WebKitWebDriver at ${webkitDriver}`);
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
  let sessionId = null;
  let apiInfo = null;
  try {
    await waitForPort(driverPort);
    const value = await webdriver("POST", "/session", {
      capabilities: { alwaysMatch: { "tauri:options": { application: binary } } },
    });
    sessionId = value.sessionId;
    assert.ok(sessionId, "Tauri session was not created");
    assert.equal(await execute(sessionId, "return Boolean(window.__TAURI_INTERNALS__);"), true);

    const deadline = Date.now() + 20_000;
    let ready = null;
    while (Date.now() < deadline) {
      ready = await execute(
        sessionId,
        `const selected = document.querySelector('[data-testid="selected-lesson"]');
         const start = document.querySelector('[data-testid="start-run"]');
         const trigger = document.querySelector('[data-testid="cli-select"]');
         const badge = document.querySelector('[data-testid="profile-badge"]');
         return {
           selected: selected ? selected.textContent : null,
           startDisabled: start ? start.disabled : null,
           trigger: trigger ? trigger.textContent : null,
           typedInput: Boolean(document.querySelector('[data-testid="lesson-path-input"]')),
           body: document.body.innerText.slice(0, 2000),
           badge: badge ? badge.textContent : null
         };`,
      );
      if (ready?.selected?.includes("lesson.md") && ready?.startDisabled === false) break;
      await sleep(150);
    }
    assert.match(String(ready?.selected), /lesson\.md/, `initial shell lesson not shown: ${JSON.stringify(ready)}`);
    assert.match(String(ready?.trigger), /recorded_adapter/);
    assert.equal(ready?.typedInput, false, "Tauri mode must not expose typed lesson paths");

    apiInfo = await execute(sessionId, "return window.__TAURI_INTERNALS__.invoke('api_context');");
    assert.match(apiInfo.url, /^http:\/\/127\.0\.0\.1:\d+$/);
    assert.ok(apiInfo.token && apiInfo.token.length >= 16);
    assert.equal(ready.body.includes(apiInfo.token), false, "viewer token leaked into visible text");

    await execute(
      sessionId,
      "const full = document.querySelector('[data-testid=\"mode-full\"]'); if (full) full.click();"
      + " document.querySelector('[data-testid=\"start-run\"]').click(); return true;",
    );
    let done = null;
    const runDeadline = Date.now() + 30_000;
    while (Date.now() < runDeadline) {
      done = await execute(
        sessionId,
        `const card = document.querySelector('[data-testid="done-card"]');
         const error = document.querySelector('[data-testid="error-card"]');
         const summary = document.querySelector('[data-testid="done-summary"]');
         const badge = document.querySelector('[data-testid="profile-badge"]');
         const open = document.querySelector('[data-testid="open-lesson"]');
         return {
           done: card ? card.textContent : null,
           error: error ? error.textContent : null,
           summary: summary ? summary.textContent : null,
           badge: badge ? badge.textContent : null,
           openDisabled: open ? open.disabled : null,
           body: document.body.innerText.slice(0, 2000)
         };`,
      );
      if (done?.error || (done?.done && done.openDisabled === false)) break;
      await sleep(150);
    }
    assert.equal(done?.error, null, `run failed in Tauri UI: ${JSON.stringify(done)}`);
    assert.ok(done?.done, `done state not reached: ${JSON.stringify(done)}`);
    assert.equal(done?.openDisabled, false, `validated result did not load: ${JSON.stringify(done)}`);
    assert.match(String(done.summary), /\d+/);
    assert.match(String(done.badge), /embedded/i);
    assert.equal(done.body.includes(apiInfo.token), false, "viewer token leaked after run");

    await execute(sessionId, "document.querySelector('[data-testid=\"open-lesson\"]').click(); return true;");
    let reader = null;
    const readerDeadline = Date.now() + 20_000;
    while (Date.now() < readerDeadline) {
      reader = await execute(
        sessionId,
        `const content = document.querySelector('[data-testid="reader-content"]');
         const toc = document.querySelector('[data-testid="reader-toc"]');
         const marker = content ? content.querySelector('[data-testid="ai-marker"]') : null;
         const scene = content ? content.querySelector('[data-testid="scene-viewer"]') : null;
         const image = content ? content.querySelector('[data-testid="embedded-diagram"]') : null;
         return {
           present: Boolean(content),
           heading: content?.querySelector('[data-block-type="heading"]')?.textContent ?? null,
           toc: toc?.textContent ?? null,
           types: content ? Array.from(content.querySelectorAll('[data-block-type]')).map((e) => e.getAttribute('data-block-type')) : [],
           headingCount: content ? content.querySelectorAll('[data-block-type="heading"]').length : 0,
           marker: marker?.textContent ?? null,
           scene: scene ? scene.textContent : null,
           sceneIdLeaked: content ? content.textContent.includes('scene_gpio_sequence') : false,
           imageComplete: image ? image.complete && image.naturalWidth > 0 : false,
           body: document.body.innerText.slice(0, 4000)
         };`,
      );
      if (reader?.present && reader.imageComplete) break;
      await sleep(150);
    }
    assert.ok(reader?.present, `reader screen did not open: ${JSON.stringify(reader)}`);
    assert.match(String(reader.heading), /Bài 1/);
    assert.match(String(reader.toc), /Khái niệm/);
    for (const type of ["heading", "theory", "code", "terminal", "table", "diagram"]) {
      assert.ok(reader.types.includes(type), `reader missing block type ${type}`);
    }
    assert.match(String(reader.scene), /Chương trình gọi setup/);
    assert.equal(reader.sceneIdLeaked, false, "internal scene ID leaked into visible reader text");
    assert.equal(reader.marker, "Do AI tạo, chưa kiểm chứng");
    assert.equal(reader.imageComplete, true, "embedded diagram did not load from the API");
    assert.equal(reader.body.includes(apiInfo.token), false, "viewer token leaked into reader");

    const initialScene = await readSceneState(sessionId);
    assert.equal(initialScene.present, true, `scene viewer missing: ${JSON.stringify(initialScene)}`);
    assert.equal(initialScene.step, "0");
    assert.equal(initialScene.steps, 4);
    assert.equal(initialScene.markerCount, 1, "scene must show exactly one AI marker");
    assert.equal(initialScene.marker, "Do AI tạo, chưa kiểm chứng");
    assert.equal(initialScene.previousDisabled, true);
    assert.equal(initialScene.nextDisabled, false);
    const initialCaption = initialScene.caption;
    assert.equal(initialScene.caption, "Chương trình gọi setup.");

    const clickNext = await execute(
      sessionId,
      "const button = document.querySelector('[data-testid=\"scene-next\"]'); if (!button || button.disabled) return false; button.click(); return true;",
    );
    assert.equal(clickNext, true);
    const stepOne = await waitForSceneStep(sessionId, 1);
    assert.equal(stepOne.step, "1");
    assert.notEqual(stepOne.caption, initialCaption);
    assert.match(String(stepOne.counter), /2/);
    assert.equal(stepOne.previousDisabled, false);

    await execute(
      sessionId,
      "const scene = document.querySelector('[data-testid=\"scene-viewer\"]'); scene.focus(); scene.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true })); return true;",
    );
    const stepTwo = await waitForSceneStep(sessionId, 2);
    assert.equal(stepTwo.step, "2");
    assert.notEqual(stepTwo.caption, stepOne.caption);
    assert.match(String(stepTwo.counter), /3/);

    await execute(
      sessionId,
      "const scene = document.querySelector('[data-testid=\"scene-viewer\"]'); scene.focus(); scene.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true })); return true;",
    );
    const lastStep = await waitForSceneStep(sessionId, 3);
    assert.equal(lastStep.step, "3");
    assert.equal(lastStep.nextDisabled, true);
    assert.match(String(lastStep.counter), /4/);

    await execute(
      sessionId,
      "const button = document.querySelector('[data-testid=\"scene-previous\"]'); button.click(); return true;",
    );
    const backedUp = await waitForSceneStep(sessionId, 2);
    assert.equal(backedUp.step, "2");
    assert.equal(backedUp.caption, stepTwo.caption);

    const unsafeLink = await execute(
      sessionId,
      `return window.__TAURI_INTERNALS__.invoke('open_external_url', { url: 'file:///etc/passwd' })
         .then(() => null, (error) => String(error));`,
    );
    assert.match(String(unsafeLink), /http\(s\)/);

    await webdriver("DELETE", `/session/${sessionId}`);
    sessionId = null;
    const healthDeadline = Date.now() + 8000;
    let stopped = false;
    while (Date.now() < healthDeadline) {
      try {
        const response = await fetch(`${apiInfo.url}/health`, {
          headers: { Authorization: `Bearer ${apiInfo.token}` },
          signal: AbortSignal.timeout(500),
        });
        if (!response.ok) stopped = true;
      } catch {
        stopped = true;
      }
      if (stopped && apiProcesses() <= beforeProcesses) break;
      await sleep(100);
    }
    assert.equal(stopped, true, "API sidecar still answers after closing the Tauri app");
    const processDeadline = Date.now() + 3000;
    while (Date.now() < processDeadline && apiProcesses() > beforeProcesses) await sleep(50);
    assert.equal(apiProcesses(), beforeProcesses, "Python API sidecar process is still running");
  } finally {
    if (sessionId) {
      try {
        await webdriver("DELETE", `/session/${sessionId}`, undefined, 5_000);
      } catch {
        // Best-effort session cleanup.
      }
    }
    await stopChild(driver);
  }
});
