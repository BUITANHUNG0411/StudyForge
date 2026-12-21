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

function sceneCaptions(lessonName: string): string[] {
  const document = recordedDocument(lessonName) as {
    scenes?: Array<{ kind: string; steps?: Array<{ caption: string }> }>;
  };
  const scene = document.scenes?.find((entry) => entry.kind === "scene");
  return scene?.steps?.map((step) => step.caption) ?? [];
}

test("reader renders vi-gpio blocks, embedded diagram, scene viewer, TOC and markers", async ({ page }) => {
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

    const scene = content.getByTestId("scene-viewer");
    await expect(scene).toHaveCount(1);
    await expect(scene.getByTestId("scene-caption")).toHaveText(
      "Chương trình gọi setup, thư viện ghi vào GPFSEL1 để đặt chân 17 làm đầu ra, sau đó output ghi vào GPSET0 để chân lên mức cao và đèn sáng.",
    );
    await expect(scene.getByTestId("ai-marker")).toHaveCount(1);
    await expect(scene.getByTestId("ai-marker")).toHaveText("Do AI tạo, chưa kiểm chứng");
    await expect(scene.getByTestId("scene-step-counter")).toHaveText("Step 1 of 4");
    await expect(scene.getByTestId("scene-step-caption")).toHaveText("Chương trình gọi setup.");
    await expect(scene.getByTestId("scene-previous")).toBeDisabled();
    await expect(scene.getByTestId("scene-next")).toBeEnabled();
    await expect(content).not.toContainText("AI-generated, unverified");
    await expect(content).not.toContainText("scene_gpio_sequence");
    await expect(content).not.toContainText("e_prog");
    await expect(content).not.toContainText("r_call_setup");
    const captions = sceneCaptions("vi-gpio.md");
    await expect(scene.getByTestId("scene-text-alternative").locator("li")).toHaveText(captions);

    await page.keyboard.press("Tab");
    await expect(page.getByTestId("reader-skip-link")).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(page.getByTestId("reader-back")).toBeFocused();
    await page.getByTestId("toc-h2_sodomach").focus();
    await page.keyboard.press("Enter");
    await expect(page.getByTestId("toc-h2_sodomach")).toHaveAttribute("data-active", "true");
    await expect
      .poll(async () =>
        page.evaluate(() => Math.round(document.getElementById("reader-h2_sodomach")?.getBoundingClientRect().top ?? 999)),
      )
      .toBeLessThanOrEqual(32);
    await page.getByTestId("toc-h2_sodomach").click();
    await expect(page.getByTestId("toc-h2_sodomach")).toHaveAttribute("data-active", "true");
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await expect(page.getByTestId("toc-h2_trinhlu")).toHaveAttribute("data-active", "true");

    await scene.scrollIntoViewIfNeeded();
    await scene.getByTestId("scene-next").click();
    await expect(scene).toHaveAttribute("data-step-index", "1");
    await expect(scene.getByTestId("scene-step-counter")).toHaveText("Step 2 of 4");
    await expect(scene.getByTestId("scene-step-caption")).toHaveText(captions[1]);
    await expect(scene.getByTestId("scene-previous")).toBeEnabled();
    await scene.getByTestId("scene-previous").click();
    await expect(scene).toHaveAttribute("data-step-index", "0");
    await scene.focus();
    await page.keyboard.press("ArrowRight");
    await expect(scene).toHaveAttribute("data-step-index", "1");
    await page.keyboard.press("ArrowRight");
    await expect(scene).toHaveAttribute("data-step-index", "2");
    await page.keyboard.press("ArrowLeft");
    await expect(scene).toHaveAttribute("data-step-index", "1");
    await page.keyboard.press("ArrowLeft");
    await expect(scene).toHaveAttribute("data-step-index", "0");
    await page.keyboard.press("ArrowLeft");
    await expect(scene).toHaveAttribute("data-step-index", "0");

    const wideBox = await scene.getByTestId("scene-svg").boundingBox();
    expect(wideBox?.width ?? 0).toBeGreaterThan(600);
    await page.setViewportSize({ width: 1024, height: 900 });
    await expect
      .poll(async () => (await scene.getByTestId("scene-svg").boundingBox())?.width ?? 0)
      .toBeLessThan(wideBox?.width ?? 0);
    const narrowBox = await scene.getByTestId("scene-svg").boundingBox();
    expect((narrowBox?.width ?? 0) / (narrowBox?.height ?? 1)).toBeGreaterThan(1);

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

test("long lessons virtualize offscreen blocks and keep TOC navigation working", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await openReaderForLesson(page, "long.md");
    const content = page.getByTestId("reader-content");
    await expect(content).toHaveClass(/reader-long/);
    await expect(page.getByTestId("reader-toc").locator("a")).toHaveCount(12);
    const placeholders = content.locator('[data-block-placeholder="true"]');
    await expect(placeholders.first()).toBeAttached();
    expect(await placeholders.count()).toBeGreaterThan(0);
    const mounted = content.locator('[data-block-id]:not([data-block-placeholder="true"])');
    expect(await mounted.count()).toBeLessThan(60);
    const visibility = await content
      .locator(".reader-block")
      .first()
      .evaluate((element) => getComputedStyle(element).contentVisibility);
    expect(visibility).toBe("auto");
    await page.getByTestId("toc-h11").click();
    await expect(page.getByTestId("toc-h11")).toHaveAttribute("data-active", "true");
    await expect(content.locator('#reader-h11[data-block-type="heading"]')).toHaveCount(1);
  } finally {
    await api.close();
  }
});

test("reader renders 04 maths summary, inline formula wrapping, scene viewer and Vietnamese markers", async ({ page }) => {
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
    const shortCode = content.locator('code[data-inline-code="atomic"]', { hasText: "Δ = b² - 4ac" }).first();
    await expect(shortCode).toBeVisible();
    expect(await shortCode.evaluate((element) => getComputedStyle(element).whiteSpace)).toBe("nowrap");
    const longCode = content
      .locator('code[data-inline-code="wrap"]', { hasText: "Δ = (-5)² - 4 × 1 × 6 = 25 - 24 = 1" })
      .first();
    await expect(longCode).toBeVisible();
    await expect(longCode).toHaveText("Δ = (-5)² - 4 × 1 × 6 = 25 - 24 = 1");
    expect(await longCode.locator(".reader-inline-code-seg").count()).toBeGreaterThan(1);

    const scene = content.getByTestId("scene-viewer");
    await expect(scene).toHaveCount(1);
    await expect(scene.getByTestId("scene-caption")).toHaveText("Quy trình giải phương trình bậc hai.");
    await expect(scene.getByTestId("scene-step-counter")).toHaveText("Step 1 of 3");
    await expect(scene.getByTestId("ai-marker")).toHaveCount(1);
    await expect(scene.getByTestId("ai-marker")).toHaveText("Do AI tạo, chưa kiểm chứng");
    await expect(scene.getByTestId("scene-text-alternative").locator("li")).toHaveText(
      sceneCaptions("04-maths-formulas.md"),
    );
    await expect(content).not.toContainText("AI-generated, unverified");
    await expect(content).not.toContainText("scene_quadratic");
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
    const scene = content.getByTestId("scene-viewer");
    await expect(scene).toHaveCount(1);
    await expect(scene.getByTestId("scene-caption")).toHaveText(
      "The lab procedure moves from preparing the water to timing tablet disappearance and comparing trial averages.",
    );
    await expect(scene.getByTestId("scene-step-counter")).toHaveText("Bước 1/3");
    await expect(scene.getByTestId("ai-marker")).toHaveCount(1);
    await expect(scene.getByTestId("ai-marker")).toHaveText("AI-generated, unverified");
    await expect(scene.getByTestId("scene-text-alternative").locator("li")).toHaveText(
      sceneCaptions("06-long-lab.md"),
    );
    await expect(content).not.toContainText("scene_procedure");
    await expect(page.getByTestId("reader-toc")).toContainText("Procedure");
    await expect(page.getByTestId("reader-toc")).toContainText("Results table");
  } finally {
    await api.close();
  }
});

test("scene viewer respects reduced motion", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await page.emulateMedia({ reducedMotion: "reduce" });
    await configurePage(page, api);
    await openReaderForLesson(page, "vi-gpio.md");
    const scene = page.getByTestId("scene-viewer");
    await expect(scene).toHaveAttribute("data-reduced-motion", "true");
    await expect(scene.getByTestId("scene-svg")).toHaveAttribute("data-reduced-motion", "true");
    const entity = scene.locator("[data-entity-core]").first();
    const transition = await entity.evaluate((element) => getComputedStyle(element).transitionDuration);
    expect(["0s", "0.001ms", "1e-06s"]).toContain(transition);
  } finally {
    await api.close();
  }
});

test("summary reader shows AI section headings, mode badge and generates the full version", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await openReaderForLesson(page, "summary.md");
    await expect(page.getByTestId("reader-mode")).toContainText("Summary");
    await expect(page.getByTestId("generate-other-mode")).toHaveText("Generate full version");
    const content = page.getByTestId("reader-content");
    const heading = content.locator('[data-block-type="heading"]').first();
    await expect(heading).toContainText("Tóm tắt bài học");
    await expect(heading.getByTestId("ai-marker")).toContainText("Do AI tạo, chưa kiểm chứng");
    await expect(content.locator('[data-block-type="table"]').getByTestId("ai-marker")).toBeVisible();
    await page.getByTestId("generate-other-mode").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("done-card").getByTestId("mode-badge")).toContainText("Full");
    const calls = api.requests.filter(
      (entry: { method: string; path: string }) =>
        entry.method === "POST" && entry.path.endsWith("/generate-other"),
    );
    expect(calls).toHaveLength(1);
    expect((calls[0] as { body: { mode?: string } }).body.mode).toBe("full");
  } finally {
    await api.close();
  }
});

test("history shows each run's mode", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    const choose = async () => {
      await page.getByTestId("lesson-path-input").fill("/tmp/summary.md");
      await page.getByTestId("use-path").click();
      await expect(page.getByTestId("selected-lesson")).toContainText("summary.md");
    };
    await choose();
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    await page.getByTestId("mode-full").click();
    await choose();
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    await page.getByTestId("nav-history").click();
    await expect(page.getByTestId("history-screen")).toBeVisible();
    const modes = page.locator('[data-testid^="history-mode-"]');
    await expect(modes).toHaveCount(2);
    await expect(modes.filter({ hasText: "Full" })).toHaveCount(1);
    await expect(modes.filter({ hasText: "Summary" })).toHaveCount(1);
  } finally {
    await api.close();
  }
});

test("unloads off-screen scenes and diagram blobs and reloads them on return", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await configurePage(page, api);
    await openReaderForLesson(page, "unload.md");
    const content = page.getByTestId("reader-content");
    await expect(content.getByTestId("scene-viewer")).toHaveCount(1);
    await expect(content.getByTestId("embedded-diagram")).toHaveCount(1);
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await expect(content.getByTestId("scene-viewer")).toHaveCount(0);
    await expect(content.getByTestId("scene-lazy")).toHaveCount(1);
    await expect(content.getByTestId("embedded-diagram")).toHaveCount(0);
    await expect(content.getByTestId("diagram-loading")).toHaveCount(1);
    await page.evaluate(() => window.scrollTo(0, 0));
    await expect(content.getByTestId("scene-viewer")).toHaveCount(1);
    await expect(content.getByTestId("embedded-diagram")).toHaveCount(1);
  } finally {
    await api.close();
  }
});

test("aborts an in-flight diagram fetch when scrolled off-screen without leaking blob URLs", async ({ page }) => {
  const api = await startFakeApi();
  try {
    await page.addInitScript(() => {
      let created = 0;
      let revoked = 0;
      const create = URL.createObjectURL.bind(URL);
      const revoke = URL.revokeObjectURL.bind(URL);
      URL.createObjectURL = (blob: Blob | MediaSource) => {
        created += 1;
        return create(blob);
      };
      URL.revokeObjectURL = (url: string) => {
        revoked += 1;
        return revoke(url);
      };
      (window as unknown as { __assetTracker: () => { created: number; revoked: number } })
        .__assetTracker = () => ({ created, revoked });
    });
    let delayed = false;
    await page.route("**/runs/*/assets/assets/led-circuit.svg", async (route) => {
      if (!delayed) {
        delayed = true;
        await new Promise((resolve) => setTimeout(resolve, 900));
      }
      try {
        await route.continue();
      } catch {
        // The reader aborted the in-flight fetch after scrolling away.
      }
    });
    await configurePage(page, api);
    const lessonPath = "/tmp/unload.md";
    await page.getByTestId("lesson-path-input").fill(lessonPath);
    await page.getByTestId("use-path").click();
    await expect(page.getByTestId("selected-lesson")).toContainText("unload.md");
    await page.getByTestId("start-run").click();
    await expect(page.getByTestId("done-card")).toBeVisible({ timeout: 10_000 });
    await page.getByTestId("open-lesson").click();
    await expect(page.getByTestId("reader-content")).toBeVisible();
    const content = page.getByTestId("reader-content");
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await expect(content.getByTestId("scene-viewer")).toHaveCount(0);
    await expect(content.getByTestId("diagram-loading")).toHaveCount(1);
    await page.waitForTimeout(1200);
    expect(await page.evaluate(() =>
      (window as unknown as { __assetTracker: () => { created: number; revoked: number } }).__assetTracker()
    )).toEqual({ created: 0, revoked: 0 });
    await page.evaluate(() => window.scrollTo(0, 0));
    await expect(content.getByTestId("embedded-diagram")).toHaveCount(1);
    await page.waitForFunction(() => {
      const image = document.querySelector('[data-testid="embedded-diagram"]');
      return image instanceof HTMLImageElement && image.complete && image.naturalWidth > 0;
    });
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await expect(content.getByTestId("embedded-diagram")).toHaveCount(0);
    expect(await page.evaluate(() =>
      (window as unknown as { __assetTracker: () => { created: number; revoked: number } }).__assetTracker()
    )).toEqual({ created: 1, revoked: 1 });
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
