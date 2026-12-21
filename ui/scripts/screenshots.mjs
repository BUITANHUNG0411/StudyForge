// Capture run-screen states and reader lessons in both themes for review.
import { chromium } from "playwright";
import { createServer } from "vite";
import { mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { startFakeApi, recordedDocument } from "../tests/support/fake-api.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const uiRoot = path.resolve(here, "..");
const repoRoot = path.resolve(uiRoot, "..");
const runScreenDir = path.join(repoRoot, "docs", "screenshots", "run-screen");
const readerDir = path.join(repoRoot, "docs", "screenshots", "reader");
const scenesDir = path.join(repoRoot, "docs", "screenshots", "scenes");
const historyDir = path.join(repoRoot, "docs", "screenshots", "history");
const appUrl = "http://127.0.0.1:5173";

async function configure(page, api, locale = "vi-VN") {
  await page.addInitScript(
    ({ url, token, language }) => {
      Object.defineProperty(navigator, "language", { value: language, configurable: true });
      Object.defineProperty(navigator, "languages", { value: [language], configurable: true });
      window.__STUDYFORGE_API__ = { url, token };
    },
    { url: api.url, token: api.token, language: locale },
  );
  await page.goto(appUrl);
  await page.evaluate(() => document.fonts.ready);
}

async function chooseLesson(page, lessonPath) {
  await page.getByTestId("lesson-path-input").fill(lessonPath);
  await page.getByTestId("use-path").click();
  await page.getByTestId("selected-lesson").waitFor();
}

async function captureRunState(browser, name, theme, api, emptyApi) {
  const context = await browser.newContext({
    viewport: { width: 1180, height: 820 },
    locale: "vi-VN",
    colorScheme: theme,
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  try {
    api.runs.clear();
    if (name === "no-adapters") {
      await configure(page, emptyApi);
      await page.getByTestId("no-adapters").waitFor();
    } else {
      await configure(page, api);
      await page.getByTestId("cli-select").waitFor();
      if (name === "running" || name === "done") {
        await chooseLesson(page, "/tmp/lesson.md");
        await page.getByTestId("mode-full").click();
        await page.getByTestId("start-run").click();
        await page.getByTestId("progress-card").waitFor();
        await page.getByTestId("profile-badge").filter({ hasText: "Lập trình" }).waitFor();
        if (name === "running") {
          await page.locator('[data-testid="step-generate"][data-status="running"]').waitFor();
          await page.locator('[data-testid="step-progress-generate"]').waitFor();
        } else {
          await page.getByTestId("done-card").waitFor();
          await page.waitForFunction(() => {
            const node = document.querySelector('[data-testid="done-summary"]');
            return Boolean(node?.textContent?.includes("khối"));
          });
        }
      } else if (name === "error") {
        await chooseLesson(page, "/tmp/error.md");
        await page.getByTestId("mode-full").click();
        await page.getByTestId("start-run").click();
        await page.getByTestId("error-card").waitFor();
      } else if (name === "cancelled") {
        await chooseLesson(page, "/tmp/cancel.md");
        await page.getByTestId("mode-full").click();
        await page.getByTestId("start-run").click();
        await page.getByTestId("cancel-run").waitFor();
        await page.locator('[data-testid="step-generate"][data-status="running"]').waitFor();
        await page.getByTestId("cancel-run").click();
        await page.getByTestId("cancelled-card").waitFor();
      } else {
        await page.getByTestId("lesson-path-input").waitFor();
      }
    }
    await page.waitForTimeout(120);
    await page.screenshot({ path: path.join(runScreenDir, `${theme}-${name}.png`), fullPage: true });
  } finally {
    await context.close();
  }
}

async function captureReader(browser, lessonName, theme, api) {
  const context = await browser.newContext({
    viewport: { width: 1180, height: 820 },
    locale: "vi-VN",
    colorScheme: theme,
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  try {
    api.runs.clear();
    await configure(page, api);
    await page.getByTestId("cli-select").waitFor();
    await chooseLesson(page, `/tmp/${lessonName}`);
    if (lessonName !== "summary.md") await page.getByTestId("mode-full").click();
    await page.getByTestId("start-run").click();
    await page.getByTestId("done-card").waitFor();
    await page.getByTestId("open-lesson").waitFor();
    await page.getByTestId("open-lesson").click();
    await page.getByTestId("reader-content").waitFor();
    await page.evaluate(() => document.fonts.ready);
    if (lessonName === "vi-gpio.md") {
      await page.waitForFunction(() => {
        const image = document.querySelector('[data-testid="embedded-diagram"]');
        return image instanceof HTMLImageElement && image.complete && image.naturalWidth > 0;
      });
    }
    await page.waitForTimeout(160);
    const stem = lessonName.replace(/\.md$/, "");
    await page.screenshot({
      path: path.join(readerDir, `${theme}-${stem}.png`),
      fullPage: true,
    });
  } finally {
    await context.close();
  }
}

async function captureSceneSteps(browser, lessonName, theme, api) {
  const context = await browser.newContext({
    viewport: { width: 1180, height: 900 },
    locale: "vi-VN",
    colorScheme: theme,
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  try {
    api.runs.clear();
    await configure(page, api);
    await page.getByTestId("cli-select").waitFor();
    await chooseLesson(page, `/tmp/${lessonName}`);
    await page.getByTestId("mode-full").click();
    await page.getByTestId("start-run").click();
    await page.getByTestId("done-card").waitFor();
    await page.getByTestId("open-lesson").click();
    await page.getByTestId("reader-content").waitFor();
    await page.evaluate(() => document.fonts.ready);
    const viewer = page.getByTestId("scene-viewer");
    await viewer.waitFor();
    const document = recordedDocument(lessonName);
    const scene = document.scenes?.find((entry) => entry.kind === "scene");
    const steps = scene?.steps?.length ?? 0;
    const stem = lessonName.replace(/\.md$/, "");
    for (let step = 1; step <= steps; step += 1) {
      if (step > 1) await page.getByTestId("scene-next").click();
      await page.waitForTimeout(80);
      await viewer.screenshot({
        path: path.join(scenesDir, `${theme}-${stem}-step-${step}.png`),
      });
      console.log(`Captured scene ${theme}-${stem}-step-${step}.png`);
    }
  } finally {
    await context.close();
  }
}

async function captureHistory(browser, theme, api) {
  const context = await browser.newContext({
    viewport: { width: 1180, height: 820 },
    locale: "vi-VN",
    colorScheme: theme,
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  try {
    api.runs.clear();
    await configure(page, api);
    await page.getByTestId("cli-select").waitFor();
    await chooseLesson(page, "/tmp/vi-gpio.md");
    await page.getByTestId("start-run").click();
    await page.getByTestId("done-card").waitFor();
    await page.getByTestId("nav-history").click();
    await page.getByTestId("history-screen").waitFor();
    await page.waitForTimeout(120);
    await page.screenshot({ path: path.join(historyDir, `${theme}-history.png`), fullPage: true });
    const firstDelete = page.locator('[data-testid^="history-delete-"]').first();
    await firstDelete.click();
    await page.locator('[data-testid^="history-confirm-"]').first().waitFor();
    await page.waitForTimeout(80);
    await page.screenshot({ path: path.join(historyDir, `${theme}-delete-confirm.png`), fullPage: true });
  } finally {
    await context.close();
  }
}

const vite = await createServer({
  root: uiRoot,
  logLevel: "error",
  server: { host: "127.0.0.1", port: 5173, strictPort: true },
});
await vite.listen();
const api = await startFakeApi();
const emptyApi = await startFakeApi({ adapters: [] });
const browser = await chromium.launch();
try {
  await mkdir(runScreenDir, { recursive: true });
  await mkdir(readerDir, { recursive: true });
  await mkdir(scenesDir, { recursive: true });
  await mkdir(historyDir, { recursive: true });
  for (const theme of ["light", "dark"]) {
    for (const state of ["idle", "no-adapters", "running", "done", "error", "cancelled"]) {
      await captureRunState(browser, state, theme, api, emptyApi);
      console.log(`Captured run-screen ${theme}-${state}.png`);
    }
    for (const lesson of ["vi-gpio.md", "04-maths-formulas.md", "06-long-lab.md", "summary.md"]) {
      await captureReader(browser, lesson, theme, api);
      console.log(`Captured reader ${theme}-${lesson.replace(/\.md$/, "")}.png`);
    }
    for (const lesson of ["vi-gpio.md", "04-maths-formulas.md", "06-long-lab.md"]) {
      await captureSceneSteps(browser, lesson, theme, api);
    }
    await captureHistory(browser, theme, api);
    console.log(`Captured history ${theme}-history.png and ${theme}-delete-confirm.png`);
  }
} finally {
  await browser.close();
  await api.close();
  await emptyApi.close();
  await vite.close();
}
