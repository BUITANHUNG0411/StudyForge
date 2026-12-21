import { test, expect, type Page } from "@playwright/test";
// @ts-expect-error plain ESM test support module shared with the screenshot script
import { startFakeApi, recordedDocument } from "../support/fake-api.mjs";

async function configurePage(page: Page, api: { url: string; token: string }, locale = "en-US") {
  await page.addInitScript(
    ({ url, token, language }) => {
      Object.defineProperty(navigator, "language", { value: language, configurable: true });
      Object.defineProperty(navigator, "languages", { value: [language], configurable: true });
      (window as unknown as { __STUDYFORGE_API__: { url: string; token: string } }).__STUDYFORGE_API__ = {
        url,
        token,
      };
    },
    { url: api.url, token: api.token, language: locale },
  );
  await page.goto("/");
}

async function chooseTypedLesson(page: Page, lessonPath: string) {
  await page.getByTestId("lesson-path-input").fill(lessonPath);
  await page.getByTestId("use-path").click();
  await expect(page.getByTestId("selected-lesson")).toContainText(lessonPath.split("/").pop() ?? lessonPath);
}

test("runs a lesson, shows live progress and done counts with profile", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await expect(page.getByTestId("progress-idle")).toHaveText(
      "Progress and results will appear here after you start.",
    );
    await expect(page.getByTestId("progress-idle")).not.toContainText("Lesson file path");
    await expect(page.locator("header")).toContainText("faithful to the source");
    await expect(page.locator("header")).not.toContainText("verifiable");
    await expect(page.getByTestId("cli-select")).toContainText("opencode");
    await chooseTypedLesson(page, "/tmp/lesson.md");
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("progress-card")).toBeVisible();
    await expect(page.getByTestId("profile-badge")).toContainText("Coding");
    await expect(page.getByTestId("profile-badge")).toContainText("code fences");
    await expect(page.getByTestId("profile-badge")).not.toContainText("coding ·");
    await expect(page.getByTestId("elapsed")).toContainText("Elapsed");
    await expect(page.getByTestId("step-generate")).toHaveAttribute("data-status", "running");
    await expect(page.getByTestId("step-elapsed-generate")).toContainText("s");
    await expect(page.getByTestId("step-progress-generate")).toContainText("512 chars received");
    await expect(page.getByTestId("parts-progress")).toContainText("1 of 2 parts");
    await expect(page.getByTestId("part-row-1")).toHaveAttribute("data-status", "done");
    await expect(page.getByTestId("part-row-2")).toHaveAttribute("data-status", "running");
    await expect(page.getByTestId("part-elapsed-1")).toContainText("s");
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    const document = recordedDocument();
    await expect(page.getByTestId("done-summary")).toHaveText(
      `${document.blocks.length} blocks · 1 scene`,
    );
    await expect(page.getByTestId("profile-badge")).toContainText("Coding");
    await expect(page.getByText("Missing or unusable asset: assets/board-photo.png")).toBeVisible();
    expect(api.requests.some((entry: { body: { path?: string } }) => entry.body?.path === "/tmp/lesson.md")).toBe(true);
  } finally {
    await api.close();
  }
});

test("filters models to signed-in providers, toggles all models and warns before unsigned run", async ({ page }) => {
  const api = await startFakeApi({
    adapters: [{
      adapter: "opencode",
      installed: true,
      version: "2.5.1",
      logged_in: true,
      models: ["opencode-go/deepseek-v4.1-flash", "opencode-go/second-model", "302ai/alpha"],
      signed_in_providers: ["opencode-go"],
      error: null,
    }],
  });
  try {
    await configurePage(page, api);
    await expect(page.getByTestId("model-select")).toContainText("opencode-go/deepseek-v4.1-flash");
    await expect(page.getByTestId("signed-in-models-hint")).toContainText(
      "Only models from providers you are signed in to",
    );
    await page.getByTestId("model-select").click();
    await expect(page.getByRole("option", { name: "opencode-go/second-model" })).toBeVisible();
    await expect(page.getByRole("option", { name: "302ai/alpha" })).toHaveCount(0);
    await page.getByRole("option", { name: "opencode-go/second-model" }).click();
    await expect(page.getByTestId("model-select")).toContainText("opencode-go/second-model");

    await page.getByTestId("show-all-models").check();
    await expect(page.getByTestId("signed-in-models-hint")).toHaveCount(0);
    await page.getByTestId("model-select").click();
    await page.getByRole("option", { name: "302ai/alpha" }).click();
    await expect(page.getByTestId("model-select")).toContainText("302ai/alpha");
    await expect(page.getByTestId("unsigned-provider-warning")).toContainText("302ai");

    await chooseTypedLesson(page, "/tmp/lesson.md");
    const runs = () => api.requests.filter(
      (entry: { method: string; path: string }) => entry.method === "POST" && entry.path === "/runs",
    );
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("unsigned-provider-confirm")).toContainText("302ai");
    expect(runs()).toHaveLength(0);
    await page.getByTestId("cancel-unsigned-run").click();
    await expect(page.getByTestId("unsigned-provider-confirm")).toHaveCount(0);
    expect(runs()).toHaveLength(0);

    await page.getByTestId("start-run").click();
    await page.getByTestId("confirm-unsigned-run").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    expect(runs()).toHaveLength(1);
    expect((runs()[0] as { body: { model?: string } }).body.model).toBe("302ai/alpha");
  } finally {
    await api.close();
  }
});

test("defaults to Summary, remembers mode and parallel parts, and sends them with the run", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await chooseTypedLesson(page, "/tmp/summary.md");
    await expect(page.getByTestId("mode-summary")).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByTestId("mode-full")).toHaveAttribute("aria-pressed", "false");
    await expect(page.getByTestId("parallel-select")).toHaveValue("2");
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    const posts = () => api.requests.filter(
      (entry: { method: string; path: string }) => entry.method === "POST" && entry.path === "/runs",
    );
    expect((posts()[0] as { body: { mode?: string; parallel_parts?: number } }).body).toMatchObject({
      mode: "summary",
      parallel_parts: 2,
    });
    await expect(page.getByTestId("done-card").getByTestId("mode-badge")).toContainText("Summary");
    await page.getByTestId("mode-full").click();
    await expect(page.getByTestId("done-card").getByTestId("mode-badge")).toContainText("Summary");
    await page.getByTestId("parallel-select").selectOption("1");
    await page.reload();
    await expect(page.getByTestId("mode-full")).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByTestId("parallel-select")).toHaveValue("1");
    await chooseTypedLesson(page, "/tmp/summary.md");
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    expect((posts()[posts().length - 1] as { body: { mode?: string; parallel_parts?: number } }).body).toMatchObject({
      mode: "full",
      parallel_parts: 1,
    });
  } finally {
    await api.close();
  }
});

test("shows the first cause on an error", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await expect(page.getByTestId("cli-select")).toContainText("opencode");
    await chooseTypedLesson(page, "/tmp/error.md");
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("error-card")).toBeVisible({ timeout: 10_000 });
    const cause = await page.getByTestId("error-cause").textContent();
    expect(cause).toContain("parse error:");
    expect(cause).not.toContain("second cause");
  } finally {
    await api.close();
  }
});

test("cancels a running lesson", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await expect(page.getByTestId("cli-select")).toContainText("opencode");
    await chooseTypedLesson(page, "/tmp/cancel.md");
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("cancel-run")).toBeVisible();
    await expect(page.getByTestId("step-generate")).toHaveAttribute("data-status", "running");
    await page.getByTestId("cancel-run").click();
    await expect(page.getByTestId("cancelled-card")).toBeVisible({ timeout: 10_000 });
    expect(api.requests.some((entry: { path?: string }) => entry.path?.endsWith("/cancel"))).toBe(true);
  } finally {
    await api.close();
  }
});

test("explains a missing adapter and missing model clearly", async ({ page }) => {
  const noAdapters = await startFakeApi({ adapters: [] });
  try {
    await configurePage(page, noAdapters);
    await expect(page.getByTestId("no-adapters")).toBeVisible();
    await expect(page.getByTestId("start-run")).toBeDisabled();
  } finally {
    await noAdapters.close();
  }
  const noModels = await startFakeApi({
    adapters: [{
      adapter: "opencode",
      installed: true,
      version: "2.5.1",
      logged_in: true,
      models: null,
      signed_in_providers: null,
      error: null,
    }],
  });
  try {
    await configurePage(page, noModels);
    await expect(page.getByTestId("no-models")).toBeVisible();
    await expect(page.getByTestId("start-run")).toBeDisabled();
  } finally {
    await noModels.close();
  }
});

test("remembers interface language setting per user", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api, "vi-VN");
    await expect(page.locator("header")).toContainText("Biến bài học thành tài liệu học tập");
    await expect(page.getByTestId("locale-select")).toHaveValue("system");
    await page.getByTestId("locale-select").selectOption("en");
    await expect(page.locator("header")).toContainText("Turn lessons into clear study material");
    await expect(page.locator("html")).toHaveAttribute("lang", "en");
    await page.reload();
    await expect(page.getByTestId("locale-select")).toHaveValue("en");
    await expect(page.locator("header")).toContainText("Turn lessons into clear study material");
    await page.getByTestId("locale-select").selectOption("vi");
    await expect(page.locator("header")).toContainText("Biến bài học thành tài liệu học tập");
    await page.getByTestId("locale-select").selectOption("system");
    await expect(page.getByTestId("locale-select")).toHaveValue("system");
  } finally {
    await api.close();
  }
});

test("toggles themes by keyboard and respects reduced motion", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await expect(page.getByTestId("cli-select")).toContainText("opencode");
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    await page.getByTestId("toggle-theme").focus();
    await page.keyboard.press("Enter");
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await page.keyboard.press("Space");
    await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
    await chooseTypedLesson(page, "/tmp/lesson.md");
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("progress-card")).toBeVisible();
    const spinner = page.locator(".sf-spinner").first();
    if (await spinner.count()) {
      expect(await spinner.evaluate((element) => getComputedStyle(element).animationName)).toBe("none");
    }
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
  } finally {
    await api.close();
  }
});

test("shows completed-with-errors parts and re-runs failed parts from the reader", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await expect(page.getByTestId("cli-select")).toContainText("opencode");
    await chooseTypedLesson(page, "/tmp/partial.md");
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("done-title")).toHaveText("Completed with errors");
    await expect(page.getByTestId("failed-parts-list")).toContainText("Failed section");
    await expect(page.getByTestId("failed-parts-list")).toContainText("parse error: simulated");
    await page.getByTestId("open-lesson").click();
    await expect(page.getByTestId("reader-content")).toBeVisible();
    await expect(page.getByTestId("failed-parts-banner")).toContainText("Failed section");
    const placeholder = page.getByTestId("failed-part-placeholder");
    await expect(placeholder).toContainText("Failed section");
    await expect(placeholder).toContainText("Section not generated: Failed section");
    await expect(placeholder.getByTestId("ai-marker")).toHaveText("Do AI tạo, chưa kiểm chứng");
    await page.getByTestId("retry-failed-parts").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("done-title")).toHaveText("Lesson ready");
    expect(api.requests.some((entry: { method: string; path: string }) =>
      entry.method === "POST" && entry.path.endsWith("/retry-failed-parts"))).toBe(true);
    await page.getByTestId("open-lesson").click();
    await expect(page.getByTestId("reader-content")).toBeVisible();
    await expect(page.getByTestId("failed-parts-banner")).toHaveCount(0);
  } finally {
    await api.close();
  }
});
