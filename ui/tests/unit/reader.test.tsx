import { renderToStaticMarkup } from "react-dom/server";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import type {
  BlocksBlock,
  BlocksDiagram,
  BlocksDocument,
  BlocksNote,
  BlocksTable,
  BlocksTerminal,
  BlocksTheory,
} from "../../src/generated/contracts";
import { BlockView, type ReaderBlockContext } from "../../src/reader/BlockView";
import { tokenizeCode } from "../../src/reader/highlight";
import { layoutInlineCode } from "../../src/reader/markdown";
import {
  buildToc,
  detectLessonLanguage,
  isLongLesson,
  isNonLinuxTerminal,
  placeScenes,
  resolveLink,
  slugifyHeading,
  terminalOutputKind,
} from "../../src/reader/model";
import { strings } from "../../src/strings";

const headings = buildToc([
  { id: "h1", type: "heading", provenance: "source", title: "Heading Title", level: 1 },
]);

function context(lessonLocale: "vi" | "en" = "vi"): ReaderBlockContext {
  return {
    text: strings[lessonLocale],
    lessonText: strings[lessonLocale],
    headings,
    assetUrls: { "assets/led.svg": "blob:asset-led" },
    assetErrors: {},
    onAssetRequest: vi.fn(),
    onAssetRelease: vi.fn(),
    onAssetError: vi.fn(),
    onExternal: vi.fn(),
    onAnchor: vi.fn(),
  };
}

function render(node: ReactNode): string {
  return renderToStaticMarkup(node);
}

function renderBlock(block: BlocksBlock, ctx = context()): string {
  return render(<BlockView block={block} ctx={ctx} />);
}

const theory: BlocksTheory = {
  id: "t1",
  type: "theory",
  provenance: "source",
  text: "Plain **bold** and *italic* with `code`.",
};

const noteSummary: BlocksNote = {
  id: "s1",
  type: "note",
  provenance: "ai-generated",
  role: "summary",
  text: "- First point\n- Second point",
};

const code: BlocksBlock = {
  id: "c1",
  type: "code",
  provenance: "source",
  lang: "python",
  source_file: "lesson.md",
  text: "def add(a, b):\n    # sum\n    return a + b\n",
};

const terminal: BlocksTerminal = {
  id: "term1",
  type: "terminal",
  provenance: "source",
  shell: "bash",
  input: "mkdir -p build",
  output: "",
  output_state: "known_empty",
};

const table: BlocksTable = {
  id: "tab1",
  type: "table",
  provenance: "source",
  header: ["Name", "Link"],
  rows: [["alpha", "[site](https://example.org/a)"]],
};

const embeddedDiagram: BlocksDiagram = {
  id: "d1",
  type: "diagram",
  provenance: "source",
  kind: "embedded",
  asset_path: "assets/led.svg",
  caption: "LED circuit",
};

describe("reader block rendering", () => {
  it("renders every block type with safe content and expected structure", () => {
    const heading = renderBlock({
      id: "h1",
      type: "heading",
      provenance: "source",
      title: "Heading Title",
      level: 2,
    });
    expect(heading).toContain("<h2");
    expect(heading).toContain('data-reader-heading="true"');
    expect(heading).not.toContain("ai-marker");

    const aiHeading = renderBlock({
      id: "h2",
      type: "heading",
      provenance: "ai-generated",
      title: "Tóm tắt",
      level: 2,
    });
    expect(aiHeading).toContain("<h2");
    expect(aiHeading).toContain("Do AI tạo, chưa kiểm chứng");

    const theoryHtml = renderBlock(theory);
    expect(theoryHtml).toContain("<strong>bold</strong>");
    expect(theoryHtml).toContain("<em>italic</em>");
    expect(theoryHtml).toContain("reader-inline-code");
    expect(theoryHtml).not.toContain("ai-marker");

    const summaryHtml = renderBlock(noteSummary);
    expect(summaryHtml).toContain('data-role="summary"');
    expect(summaryHtml).toContain("reader-summary");
    expect(summaryHtml).toContain("<ul");
    expect(summaryHtml).toContain("Do AI tạo, chưa kiểm chứng");

    const codeHtml = renderBlock(code);
    expect(codeHtml).toContain("python");
    expect(codeHtml).toContain('data-token="keyword"');
    expect(codeHtml).toContain('data-token="comment"');
    expect(codeHtml).not.toContain("ai-marker");

    const tableHtml = renderBlock(table);
    expect(tableHtml).toContain("<table");
    expect(tableHtml).toContain('href="https://example.org/a"');
    expect(tableHtml).toContain("alpha");
    expect(tableHtml).not.toContain("ai-marker");

    const embeddedHtml = renderBlock(embeddedDiagram);
    expect(embeddedHtml).toContain("<img");
    expect(embeddedHtml).toContain('src="blob:asset-led"');
    expect(embeddedHtml).toContain('alt="LED circuit"');
    expect(embeddedHtml).toContain("LED circuit");
    expect(embeddedHtml).not.toContain("ai-marker");

    const reference = renderBlock({
      id: "d2",
      type: "diagram",
      provenance: "source",
      kind: "reference",
      caption: "Text diagram",
    });
    expect(reference).toContain('data-testid="reference-diagram"');
    expect(reference).toContain("Text diagram");
  });

  it("renders a failed-part placeholder with heading, cause and AI marker", () => {
    const failedNote: BlocksNote = {
      id: "b2",
      type: "note",
      provenance: "ai-generated",
      title: "Failed section",
      text: "Section not generated: Failed section. First cause: parse error: bad json",
    };
    const html = renderBlock(failedNote, {
      ...context("en"),
      failedParts: {
        b2: { part: 2, heading: "Failed section", cause: "parse error: bad json", block_id: "b2", attempts: 2 },
      },
    });
    expect(html).toContain('data-testid="failed-part-placeholder"');
    expect(html).toContain("Failed section");
    expect(html).toContain("Section not generated: Failed section. First cause: parse error: bad json");
    expect(html).toContain('data-testid="failed-placeholder-label"');
    expect(html).toContain("AI-generated, unverified");
    expect(html).toContain('data-testid="ai-marker"');
  });

  it("renders terminal output states, markers on AI output only, and non-Linux labels", () => {
    const knownEmpty = renderBlock(terminal);
    expect(knownEmpty).toContain("(không có đầu ra)");
    expect(knownEmpty).not.toContain("ai-marker");
    expect(knownEmpty).toContain('data-testid="terminal-input"');

    const unknown = renderBlock({ ...terminal, output_state: "unknown" });
    expect(unknown).toContain("Chạy lệnh để xem kết quả.");
    expect(unknown).not.toContain("(không có đầu ra)");
    expect(unknown).not.toContain("ai-marker");

    const missingState = renderBlock({ ...terminal, output_state: undefined });
    expect(missingState).toContain("Chạy lệnh để xem kết quả.");

    const sourceOutput = renderBlock({ ...terminal, output: "done", output_state: undefined });
    expect(sourceOutput).toContain("Kết quả");
    expect(sourceOutput).not.toContain("ai-marker");

    const aiOutput = renderBlock(
      {
        ...terminal,
        provenance: "ai-generated",
        output: "1 file created",
        output_state: undefined,
      },
      context("en"),
    );
    expect(aiOutput).toContain("AI-generated, unverified");
    expect(aiOutput).toContain("Illustrative output, not executed");
    expect(aiOutput).toContain('data-testid="ai-marker"');
    const inputSection = aiOutput.match(/<code data-testid="terminal-input">.*?<\/code>/s)?.[0] ?? "";
    expect(inputSection).toContain("mkdir -p build");
    expect(inputSection).not.toContain("AI-generated, unverified");
    expect(aiOutput.indexOf('data-testid="ai-marker"')).toBeGreaterThan(
      aiOutput.indexOf('data-testid="terminal-input"'),
    );
    const mixedLocale = renderBlock(
      { ...terminal, provenance: "ai-generated", output: "1 file created", output_state: undefined },
      { ...context("vi"), lessonText: strings.en },
    );
    expect(mixedLocale).toContain("AI-generated, unverified");
    expect(mixedLocale).toContain("Ví dụ minh họa, chưa chạy");

    const windowsTerminal = renderBlock({
      ...terminal,
      shell: "powershell",
      provenance: "source",
      output: "ok",
      output_state: undefined,
    });
    expect(windowsTerminal).toContain("Cần kiểm chứng");
  });

  it("places the AI marker on every non-source block and on no source block", () => {
    const mutableCases: Array<[BlocksBlock, string]> = [
      [theory, "theory"],
      [{ ...noteSummary, role: undefined, id: "n1" }, "note"],
      [code, "code"],
      [{ ...terminal, output: "illustrative", output_state: undefined }, "terminal"],
      [table, "table"],
      [embeddedDiagram, "embedded diagram"],
      [{ id: "d3", type: "diagram", provenance: "source", kind: "reference", caption: "Diagram" }, "reference diagram"],
    ];
    const sourceCases: BlocksBlock[] = [
      theory,
      code,
      table,
      embeddedDiagram,
      { ...embeddedDiagram, kind: "reference", caption: "Reference" },
      { id: "n2", type: "note", provenance: "source", text: "A note" },
      { ...terminal, output: "ok", output_state: undefined },
    ];
    for (const block of sourceCases) {
      const html = renderBlock(block, context("vi"));
      expect(html, `unexpected marker on source ${block.type}`).not.toContain("ai-marker");
    }
    for (const [template, label] of mutableCases) {
      for (const provenance of ["ai-inferred", "ai-generated"] as const) {
        for (const locale of ["vi", "en"] as const) {
          const block = { ...template, provenance } as BlocksBlock;
          const html = renderBlock(block, context(locale));
          const marker = strings[locale].aiMarker;
          expect(html, `marker missing for ${label}/${provenance}/${locale}`).toContain(marker);
          expect(html).toContain('data-testid="ai-marker"');
          const otherMarker = strings[locale === "vi" ? "en" : "vi"].aiMarker;
          expect(html).not.toContain(otherMarker);
        }
      }
    }
    for (const provenance of ["ai-inferred", "ai-generated"] as const) {
      const summary = renderBlock({ ...noteSummary, provenance }, context("vi"));
      expect(summary).toContain(strings.vi.aiMarker);
      expect(summary).toContain('data-testid="ai-marker"');
      expect(summary).not.toContain(strings.en.aiMarker);
    }
  });

  it("renders heading levels 1-6, defaults missing levels, and builds matching TOC entries", () => {
    for (let level = 1; level <= 6; level += 1) {
      const block: BlocksBlock = {
        id: `h${level}`,
        type: "heading",
        provenance: "source",
        title: `Level ${level}`,
        level,
      };
      const html = renderBlock(block);
      expect(html).toContain(`<h${level}`);
      expect(html).toContain(`data-heading-level="${level}"`);
    }
    const defaultLevel = renderBlock({ id: "hx", type: "heading", provenance: "source", title: "Default level" });
    expect(defaultLevel).toContain("<h2");
    const toc = buildToc([
      { id: "a", type: "heading", provenance: "source", title: "Alpha", level: 1 },
      { id: "b", type: "heading", provenance: "source", title: "Beta" },
      { id: "c", type: "heading", provenance: "source", title: "Gamma", level: 4 },
    ]);
    expect(toc.map((item) => item.level)).toEqual([1, 2, 4]);
    expect(toc.map((item) => item.slug)).toEqual(["alpha", "beta", "gamma"]);
  });

  it("escapes hostile Markdown and resolves links per security rules", () => {
    const hostile = [
      "<script>alert('xss')</script>",
      "<img src=x onerror=alert(1)>",
      "[click](javascript:alert(1))",
      "[relative](docs/a.md)",
      "[bad anchor](#missing-heading)",
      "[good anchor](#heading-title)",
      "[external](https://example.org/path)",
      "**bold** *italic* `code`",
      "- item one",
      "1. numbered",
    ].join("\n");
    const html = renderBlock(
      { id: "h1", type: "theory", provenance: "source", text: hostile },
      context("en"),
    );
    expect(html).not.toContain("<script>");
    expect(html).toContain("&lt;script&gt;");
    expect(html).not.toContain("<img");
    expect(html).toContain("&lt;img");
    expect(html).not.toContain('href="javascript:');
    expect(html).toContain("javascript:alert(1)");
    expect(html).not.toContain('href="docs/a.md"');
    expect(html).toContain("docs/a.md");
    expect(html).not.toContain('href="#missing-heading"');
    expect(html).toContain("#missing-heading");
    expect(html).toContain('data-link-kind="anchor"');
    expect(html).toContain('href="#reader-h1"');
    expect(html).toContain('data-link-kind="external"');
    expect(html).toContain('href="https://example.org/path"');
    expect(html).toContain('rel="noopener noreferrer"');
    expect(html).toContain("<strong>bold</strong>");
    expect(html).toContain("<em>italic</em>");
    expect(html).toContain("<ul");
    expect(html).toContain("<ol");
  });

  it("keeps short inline code spans atomic and wraps long ones only at sensible points", () => {
    const short = renderBlock({
      id: "t-inline",
      type: "theory",
      provenance: "source",
      text: "Công thức `Δ = b² - 4ac` và điều kiện `a ≠ 0`.",
    });
    expect(short).toContain('data-inline-code="atomic"');
    expect(short).toContain("reader-inline-code-nowrap");
    expect(short).not.toContain('data-inline-code="wrap"');

    const long = renderBlock({
      id: "t-long",
      type: "theory",
      provenance: "source",
      text: "Ví dụ `Δ = (-5)² - 4 × 1 × 6 = 25 - 24 = 1`.",
    });
    expect(long).toContain('data-inline-code="wrap"');
    expect(long).toContain("reader-inline-code-seg");
    expect(long).toContain("Δ");
    expect(long).toContain("24");

    expect(layoutInlineCode("Δ = b² - 4ac").atomic).toBe(true);
    const spaced = layoutInlineCode("Δ = (-5)² - 4 × 1 × 6 = 25 - 24 = 1");
    expect(spaced.atomic).toBe(false);
    expect(spaced.chunks.map((chunk) => chunk.text).join(" ")).toBe("Δ = (-5)² - 4 × 1 × 6 = 25 - 24 = 1");
    expect(spaced.chunks.every((chunk, index) => index === 0 || chunk.breakBefore?.kind === "space")).toBe(true);

    const formula = layoutInlineCode("someIdentifier(alpha)+beta=gamma");
    expect(formula.atomic).toBe(false);
    expect(formula.chunks.some((chunk) => chunk.breakBefore?.kind === "soft")).toBe(true);
    expect(formula.chunks.map((chunk) => chunk.text).join("")).toBe("someIdentifier(alpha)+beta=gamma");
  });

  it("shows a loading or error placeholder for embedded diagrams without an asset", () => {
    const loading = renderBlock(
      { ...embeddedDiagram, asset_path: "assets/missing.svg" },
      { ...context(), assetUrls: {} },
    );
    expect(loading).toContain('data-testid="diagram-loading"');
    const failed = renderBlock(
      { ...embeddedDiagram, asset_path: "assets/missing.svg" },
      { ...context(), assetUrls: {}, assetErrors: { "assets/missing.svg": true } },
    );
    expect(failed).toContain("Không thể hiển thị hình minh họa.");
    expect(failed).toContain("LED circuit");
  });
});

describe("reader model and highlighter", () => {
  it("localizes warnings, profile reasons and taglines without promising verification", () => {
    expect(strings.vi.warningText({ code: "missing_asset", detail: "assets/board-photo.png" }))
      .toBe("Thiếu hoặc không dùng được tệp: assets/board-photo.png");
    expect(strings.en.warningText({ code: "missing_asset", detail: "assets/board-photo.png" }))
      .toBe("Missing or unusable asset: assets/board-photo.png");
    expect(strings.vi.warningText({ code: "unknown_new_code", detail: "detail" }))
      .toBe("Cảnh báo khác: detail");
    expect(strings.vi.warningText({ code: "context_window_fallback", detail: "provider/model" }))
      .toBe("Không xác định được cửa sổ ngữ cảnh cho provider/model; dùng mức tối thiểu an toàn");
    expect(strings.en.warningText({ code: "context_window_fallback", detail: "provider/model" }))
      .toBe("Could not determine context window for provider/model; using the safe floor");
    expect(strings.vi.profileName("coding")).toBe("Lập trình");
    expect(strings.vi.profileName("embedded")).toBe("Nhúng");
    expect(strings.vi.profileReason("code_fences")).toBe("có khối mã");
    expect(strings.vi.profileReason("embedded_signals")).toBe("tín hiệu vi điều khiển và cấp thấp");
    expect(strings.en.profileName("general")).toBe("General");
    expect(strings.en.profileName("embedded")).toBe("Embedded");
    expect(strings.en.profileReason("embedded_toolchain")).toBe("embedded toolchain commands");
    expect(strings.en.profileReason("no_code_signals")).toBe(
      "no code fences, shell commands or source files",
    );
    expect(strings.vi.appSubtitle).not.toContain("kiểm chứng");
    expect(strings.en.appSubtitle.toLowerCase()).not.toContain("verif");
    expect(strings.vi.aiMarker).toBe("Do AI tạo, chưa kiểm chứng");
    expect(strings.en.aiMarker).toBe("AI-generated, unverified");
  });

  it("detects lesson language independently from UI locale", () => {
    const viDoc: BlocksDocument = {
      schema_version: 2,
      blocks: [{ id: "b", type: "theory", provenance: "source", text: "Điều khiển đèn LED qua chân GPIO của vi điều khiển." }],
    };
    const enDoc: BlocksDocument = {
      schema_version: 2,
      blocks: [{ id: "b", type: "theory", provenance: "source", text: "Control the LED through a GPIO pin." }],
    };
    expect(detectLessonLanguage(viDoc)).toBe("vi");
    expect(detectLessonLanguage(enDoc)).toBe("en");
  });

  it("builds nested TOC, slugs, links and scene placements", () => {
    const blocks: BlocksBlock[] = [
      { id: "h1", type: "heading", provenance: "source", title: "Bài 1: Giới thiệu", level: 1 },
      theory,
      { id: "h2", type: "heading", provenance: "source", title: "Các bước", level: 2 },
    ];
    const toc = buildToc(blocks);
    expect(toc.map((item) => item.anchorId)).toEqual(["reader-h1", "reader-h2"]);
    expect(slugifyHeading("Bài 1: Giới thiệu")).toBe("bài-1-giới-thiệu");
    expect(resolveLink("https://example.org/x", toc)).toEqual({ kind: "external", url: "https://example.org/x" });
    expect(resolveLink("javascript:alert(1)", toc)).toEqual({ kind: "plain" });
    expect(resolveLink("docs/a.md", toc)).toEqual({ kind: "plain" });
    expect(resolveLink("#missing", toc)).toEqual({ kind: "plain" });
    expect(resolveLink(`#${encodeURIComponent(slugifyHeading("Các bước"))}`, toc)).toEqual({
      kind: "anchor",
      headingId: "h2",
    });
    const scene = {
      schema_version: 2 as const,
      id: "s",
      kind: "scene" as const,
      caption: "Scene",
      block_ids: ["t1", "h2"],
      entities: [{ id: "e", kind: "item", label: "x", provenance: "source" as const }],
      relations: [],
      steps: [{ caption: "Step", actions: [{ action: "introduce" as const, target: "e" }] }],
    } as unknown as import("../../src/generated/contracts").SceneDocument;
    const placements = placeScenes(blocks, [scene]);
    expect(placements.after).toEqual({ h2: [scene] });
    expect(placements.end).toEqual([]);
    const unreferenced = { ...scene, block_ids: ["missing"] as [string, ...string[]] };
    expect(placeScenes(blocks, [unreferenced]).end).toEqual([unreferenced]);
  });

  it("handles terminal states, asset collection and safe tokenization", () => {
    expect(terminalOutputKind(terminal)).toBe("known_empty");
    expect(terminalOutputKind({ ...terminal, output_state: "unknown" })).toBe("unknown");
    expect(terminalOutputKind({ ...terminal, output: "text", output_state: undefined })).toBe("output");
    expect(isNonLinuxTerminal({ ...terminal, shell: "powershell" })).toBe(true);
    expect(isNonLinuxTerminal({ ...terminal, input: "C:\\work\\run.cmd" })).toBe(true);
    expect(isNonLinuxTerminal(terminal)).toBe(false);
    expect(isLongLesson([theory])).toBe(false);
    expect(isLongLesson(Array.from({ length: 60 }, (_, index) => ({ ...theory, id: `t${index}` })))).toBe(true);
    const tokens = tokenizeCode("def f(x):\n  return \"ok\"  # done", "python");
    expect(tokens.some((token) => token.type === "keyword")).toBe(true);
    expect(tokens.some((token) => token.type === "string")).toBe(true);
    expect(tokens.some((token) => token.type === "comment")).toBe(true);
    expect(tokens.map((token) => token.value).join("")).toBe("def f(x):\n  return \"ok\"  # done");
  });
});
