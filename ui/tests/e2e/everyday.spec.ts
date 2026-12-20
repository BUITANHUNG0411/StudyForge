import { test, expect, type Page } from "@playwright/test";
// @ts-expect-error plain ESM test support module shared with the screenshot script
import { startFakeApi } from "../support/fake-api.mjs";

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
}

async function chooseTypedLesson(page: Page, lessonPath: string) {
  await page.getByTestId("lesson-path-input").fill(lessonPath);
  await page.getByTestId("use-path").click();
  await expect(page.getByTestId("selected-lesson")).toContainText(lessonPath.split("/").pop() ?? lessonPath);
}

test("re-runs the same lesson and remembers the chosen CLI/model", async ({ page }) => {
  const api = await startFakeApi({
    adapters: [{
      adapter: "opencode",
      installed: true,
      version: "2.5.1",
      logged_in: true,
      models: ["provider/first", "provider/second"],
      signed_in_providers: ["provider"],
      error: null,
    }],
  });
  try {
    await configurePage(page, api);
    await page.goto("/");
    await expect(page.getByTestId("cli-select")).toContainText("opencode");
    await page.getByTestId("model-select").click();
    await page.getByRole("option", { name: "provider/second" }).click();
    await expect(page.getByTestId("model-select")).toContainText("provider/second");
    await chooseTypedLesson(page, "/tmp/lesson.md");
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    await page.getByTestId("rerun-lesson").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    const posts = api.requests.filter((entry: { method: string; path: string; body: { path?: string } | null }) =>
      entry.method === "POST" && entry.path === "/runs");
    expect(posts).toHaveLength(2);
    expect(posts.every((entry: { body: { path?: string } | null }) => entry.body?.path === "/tmp/lesson.md")).toBe(true);

    await page.reload();
    await expect(page.getByTestId("model-select")).toContainText("provider/second");
    await expect(page.getByTestId("open-recent-lesson")).toBeVisible();
    await page.getByTestId("open-recent-lesson").click();
    await expect(page.getByTestId("selected-lesson")).toContainText("lesson.md");
  } finally {
    await api.close();
  }
});

test("history screen opens and deletes a run only after confirmation", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await page.goto("/");
    await page.getByTestId("cli-select").waitFor();
    await chooseTypedLesson(page, "/tmp/vi-gpio.md");
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    await page.getByTestId("nav-history").click();
    await expect(page.getByTestId("history-screen")).toBeVisible();
    await expect(page.getByTestId("history-screen")).toContainText("vi-gpio.md");
    await expect(page.getByTestId("history-screen")).not.toContainText("run-");
    const row = page.locator('[data-testid^="history-row-"]').first();
    const rowTestId = await row.getAttribute("data-testid");
    const runId = String(rowTestId).replace("history-row-", "");

    await page.getByTestId(`history-open-${runId}`).click();
    await expect(page.getByTestId("reader-content")).toContainText("Bài 1: Điều khiển LED bằng GPIO");
    await page.getByTestId("reader-back").click();
    await expect(page.getByTestId("history-screen")).toBeVisible();

    await page.getByTestId(`history-delete-${runId}`).click();
    await expect(page.getByTestId(`history-confirm-${runId}`)).toContainText("vi-gpio.md");
    await page.getByTestId(`history-cancel-delete-${runId}`).click();
    await expect(page.getByTestId(`history-row-${runId}`)).toBeVisible();
    expect(api.requests.some((entry: { method: string }) => entry.method === "DELETE")).toBe(false);

    await page.getByTestId(`history-delete-${runId}`).click();
    await page.getByTestId(`history-confirm-delete-${runId}`).click();
    await expect(page.getByTestId(`history-row-${runId}`)).toHaveCount(0);
    await expect(page.getByTestId("history-empty")).toBeVisible();
    expect(api.requests.some((entry: { method: string; path: string }) =>
      entry.method === "DELETE" && entry.path === `/runs/${runId}`)).toBe(true);
  } finally {
    await api.close();
  }
});
