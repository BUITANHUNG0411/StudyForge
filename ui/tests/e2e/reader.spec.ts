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
  await page.goto("/");
}

async function openReaderForLesson(page: Page, lessonName: string) {
  await page.getByTestId("lesson-path-input").fill(`/tmp/${lessonName}`);
  await page.getByTestId("use-path").click();
  await expect(page.getByTestId("selected-lesson")).toContainText(lessonName);
  await page.getByTestId("start-run").click();
  await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
  await expect(page.getByTestId("open-lesson")).toBeEnabled();
  await page.getByTestId("open-lesson").click();
  await expect(page.getByTestId("reader-content")).toBeVisible();
}

test("reader renders vi-gpio blocks, embedded diagram, terminal states, scene placeholder, TOC and markers", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await openReaderForLesson(page, "vi-gpio.md");
    expect(await page.evaluate(() => window.scrollY)).toBe(0);
    await expect(page.getByTestId("reader-toc")).toContainText("Khái niệm");
    await expect(page.getByTestId("toc-h1")).toHaveAttribute("data-active", "true");
    const content = page.getByTestId("reader-content");
    await expect(content.locator('[data-block-type="heading"]')).toHaveCount(7);
    await expect(content.locator('[data-block-type="theory"]')).toHaveCount(3);
    await expect(content.locator('[data-testid="embedded-diagram"]')).toHaveCount(1);
    await page.waitForFunction(() => {
      const image = document.querySelector('[data-testid="embedded-diagram"]');
      return image instanceof HTMLImageElement && image.complete && image.naturalWidth > 0;
    });
    await expect(content.locator('[data-testid="reference-diagram"]')).toHaveCount(1);
    const codeBlock = content.locator('[data-block-type="code"]');
    await expect(codeBlock).toContainText("python");
    await expect(codeBlock.locator('[data-token="keyword"]').first()).toBeVisible();
    const terminal = content.locator('[data-block-type="terminal"]');
    await expect(terminal.getByTestId("terminal-unknown-output")).toHaveText(
      "Run the command to see its output.",
    );
    await expect(terminal.getByTestId("terminal-output")).toHaveCount(0);
    await expect(terminal.getByTestId("ai-marker")).toHaveCount(0);
    await expect(content.locator('[data-block-type="table"] tbody tr')).toHaveCount(3);
    const scene = content.locator('[data-testid="scene-placeholder"]');
    await expect(scene).toHaveCount(1);
    await expect(scene).toContainText("4 steps");
    await expect(scene).toContainText("Scene viewer coming next");
    await expect(scene.getByTestId("ai-marker")).toHaveText("Do AI tạo, chưa kiểm chứng");
    await expect(content).not.toContainText("AI-generated, unverified");

    await page.keyboard.press("Tab");
    await expect(page.getByTestId("reader-skip-link")).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(page.getByTestId("reader-back")).toBeFocused();
    await page.getByTestId("toc-h2_sodomach").focus();
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("toc-h2_sodomach")).toHaveAttribute("data-active", "true");
    await page.getByTestId("toc-h2_sodomach").click();
    await expect(page.getByTestId("toc-h2_sodomach")).toHaveAttribute("data-active", "true");
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await expect(page.getByTestId("toc-h2_trinhlu")).toHaveAttribute("data-active", "true");
    await page.getByTestId("reader-back").click();
    await expect(page.getByTestId("start-run")).toBeVisible();
  } finally {
    await api.close();
  }
});

test("degrades a broken embedded diagram to its captioned placeholder", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await page.route("**/runs/*/assets/assets/led-circuit.svg", (route) => {
      if (route.request().method() !== "GET") return route.continue();
      return route.fulfill({
        status: 200,
        contentType: "image/svg+xml",
        headers: { "Access-Control-Allow-Origin": "*" },
        body: "<svg",
      });
    });
    await configurePage(page, api);
    await openReaderForLesson(page, "vi-gpio.md");
    const content = page.getByTestId("reader-content");
    const embeddedBlock = content.locator("#reader-d_led");
    const placeholder = embeddedBlock.getByTestId("reference-diagram");
    await expect(placeholder).toBeVisible();
    await expect(placeholder).toContainText("Illustration unavailable.");
    await expect(embeddedBlock.locator('[data-testid="embedded-diagram"]')).toHaveCount(0);
    await expect(embeddedBlock.getByRole("figure")).toContainText("Mạch LED");
  } finally {
    await api.close();
  }
});

test("long lessons apply content-visibility virtualization and keep TOC navigation working", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await openReaderForLesson(page, "long.md");
    const content = page.getByTestId("reader-content");
    await expect(content).toHaveClass(/reader-long/);
    await expect(content.locator('[data-block-type="heading"]')).toHaveCount(12);
    const visibility = await content
      .locator(".reader-block")
      .first()
      .evaluate((element) => getComputedStyle(element).contentVisibility);
    expect(visibility).toBe("auto");
    await page.getByTestId("toc-h11").click();
    await expect(page.getByTestId("toc-h11")).toHaveAttribute("data-active", "true");
  } finally {
    await api.close();
  }
});

test("reader renders 04 maths summary, AI-generated blocks and Vietnamese markers", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await openReaderForLesson(page, "04-maths-formulas.md");
    const content = page.getByTestId("reader-content");
    await expect(content.locator('[data-role="summary"]')).toHaveCount(1);
    await expect(content.locator('[data-role="summary"]').getByTestId("ai-marker")).toHaveText(
      "Do AI tạo, chưa kiểm chứng",
    );
    const aiBlocks = content.locator('[data-provenance]:not([data-provenance="source"])');
    expect(await aiBlocks.count()).toBeGreaterThanOrEqual(1);
    for (let index = 0; index < await aiBlocks.count(); index += 1) {
      const text = await aiBlocks.nth(index).textContent();
      expect(text).toContain("Do AI tạo, chưa kiểm chứng");
    }
    const scene = content.locator('[data-testid="scene-placeholder"]');
    await expect(scene).toHaveCount(1);
    await expect(scene).toContainText("3 steps");
    await expect(scene).toContainText("Scene viewer coming next");
    await expect(content).not.toContainText("AI-generated, unverified");
    await expect(page.getByTestId("reader-toc")).toContainText("Các bước giải phương trình bậc hai");
  } finally {
    await api.close();
  }
});

test("reader renders 06 long lab table, summary and English markers in an English lesson", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api, "vi-VN");
    await openReaderForLesson(page, "06-long-lab.md");
    const content = page.getByTestId("reader-content");
    await expect(content.locator('[data-block-type="table"] tbody tr')).toHaveCount(3);
    await expect(content.locator('[data-role="summary"]')).toHaveCount(1);
    const markers = content.getByTestId("ai-marker");
    expect(await markers.count()).toBeGreaterThanOrEqual(2);
    for (let index = 0; index < await markers.count(); index += 1) {
      await expect(markers.nth(index)).toHaveText("AI-generated, unverified");
    }
    await expect(content).not.toContainText("Do AI tạo, chưa kiểm chứng");
    const scene = content.locator('[data-testid="scene-placeholder"]');
    await expect(scene).toContainText("3 bước");
    await expect(scene).toContainText("Trình xem cảnh sẽ có ở bước tiếp theo");
    await expect(page.getByTestId("reader-toc")).toContainText("Procedure");
    await expect(page.getByTestId("reader-toc")).toContainText("Results table");
  } finally {
    await api.close();
  }
});

test("opens a past successful run from GET /runs", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await page.getByTestId("lesson-path-input").fill("/tmp/vi-gpio.md");
    await page.getByTestId("use-path").click();
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("recent-runs")).toContainText("vi-gpio.md");
    await page.getByTestId("run-another").click();
    const pastRun = page.locator('[data-testid^="open-past-run-"]').first();
    await expect(pastRun).toBeVisible();
    await pastRun.click();
    await expect(page.getByTestId("reader-content")).toContainText("Bài 1: Điều khiển LED bằng GPIO");
  } finally {
    await api.close();
  }
});
