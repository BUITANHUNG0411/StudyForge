// Capture each run-screen state in both themes for review.
import { chromium } from "playwright";
import { createServer } from "vite";
import { mkdir } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { startFakeApi } from "../tests/support/fake-api.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const uiRoot = path.resolve(here, "..");
const repoRoot = path.resolve(uiRoot, "..");
const outputDir = path.join(repoRoot, "docs", "screenshots", "run-screen");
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

async function capture(browser, name, theme, api, emptyApi) {
  const context = await browser.newContext({
    viewport: { width: 1180, height: 820 },
    locale: "vi-VN",
    colorScheme: theme,
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  try {
    if (name === "no-adapters") {
      await configure(page, emptyApi);
      await page.getByTestId("no-adapters").waitFor();
    } else {
      await configure(page, api);
      await page.getByTestId("cli-select").waitFor();
      if (name === "running" || name === "done") {
        await chooseLesson(page, "/tmp/lesson.md");
        await page.getByTestId("start-run").click();
        await page.getByTestId("progress-card").waitFor();
        await page.getByTestId("profile-badge").filter({ hasText: "coding" }).waitFor();
        if (name === "running") {
          await page.locator('[data-testid="step-generate"][data-status="running"]').waitFor();
        } else {
          await page.getByTestId("done-card").waitFor();
          await page.waitForFunction(() => {
            const node = document.querySelector('[data-testid="done-summary"]');
            return Boolean(node?.textContent?.includes("khối"));
          });
        }
      } else if (name === "error") {
        await chooseLesson(page, "/tmp/error.md");
        await page.getByTestId("start-run").click();
        await page.getByTestId("error-card").waitFor();
      } else if (name === "cancelled") {
        await chooseLesson(page, "/tmp/cancel.md");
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
    await page.screenshot({
      path: path.join(outputDir, `${theme}-${name}.png`),
      fullPage: true,
    });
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
  await mkdir(outputDir, { recursive: true });
  for (const theme of ["light", "dark"]) {
    for (const state of ["idle", "no-adapters", "running", "done", "error", "cancelled"]) {
      await capture(browser, state, theme, api, emptyApi);
      console.log(`Captured ${theme}-${state}.png`);
    }
  }
} finally {
  await browser.close();
  await api.close();
  await emptyApi.close();
  await vite.close();
}
