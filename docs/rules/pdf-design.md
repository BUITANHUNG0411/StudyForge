# PDF design rules — Balanced Engineering Handbook (V4)

Enforceable editorial, visual and verification rules for StudyForge's XeLaTeX
output and its in-app reader. Rendering mechanics live in
[docs/render.md](../render.md); content/provenance invariants live in
`CLAUDE.md` and `schema.md`.

## Direction and tokens

- **Balanced Engineering Handbook**: a carefully edited technical handbook for
  Vietnamese embedded-systems, STM32, C/C++, assembly, automotive and Linux
  learning documents. Clear hierarchy, readable Vietnamese typography, meaningful
  contrast and restrained decoration. Avoid both the heavy colourful V2 boxes and
  the washed-out V3 surfaces that made code/terminal blocks blend into paper.
- One semantic palette lives in `config.toml` `[render.colors]` and no component
  hardcodes arbitrary colours or font families:
  - Paper `#FFFFFF`; body/headings `#1E293B`; primary accent `#2563EB`.
  - Code background `#E8EEF6`; code header `#D5DFEC`.
  - Terminal background `#17212E`; terminal header `#253244`; terminal command
    text `#F1F5F9`; terminal output text `#CBD5E1`.
  - Concept background `#E7F2F0`; concept accent `#0F766E`.
  - Table borders `#94A3B8`; semantic muted/amber/red tokens remain in
    `config.toml`.
- Role mapping: slate for headings/body, blue for links/rules/keywords, teal for
  concepts/verified output/types/strings, amber for compact unverified markers,
  blue-gray for source code, dark navy for terminals. Colour is never the only
  signal (labels/text also carry meaning).

## Canonical headings, contents and navigation

- The original Markdown heading tree is the deterministic source of truth for
  structure. `source_outline()` extracts every heading in source order, ignores
  headings inside fenced code blocks, gives duplicate titles distinct identity
  (index/key), and records Markdown depth `1–6` and parent index.
- The renderer reconciles validated blocks with that outline: blocks may carry
  source `title`/`level`, may omit `level` (older recorded blocks), or a model
  may have omitted a parent heading. Missing genuine parent headings are restored
  deterministically without another AI request, before the next matched section.
  Never invent headings absent from the Markdown source, never drop a heading,
  and never merge duplicate heading names.
- Body headings, table of contents entries and PDF bookmarks are emitted from the
  same canonical outline, preserving source order and parent-child hierarchy
  (source depth maps to chapter/section/subsection/subsubsection/paragraph/
  subparagraph, with `bookmarksdepth=5` and `tocdepth=5`). Use `latexmk` passes so
  page numbers resolve. Every heading has one TOC entry, one clickable internal
  destination and one PDF bookmark; duplicate titles stay distinct.
- Verify parent-child relationships and clickable destinations (bookmark pages
  reachable by internal `GoTo` links), not only bookmark counts.
- Localized “Contents”/“Mục lục” chrome is the only non-lesson TOC text.

## Cover, layout and typography

- A balanced typographic cover uses only actual lesson metadata: title, source
  filename when available, localized document-type label, restrained blue side
  accent, source file card and StudyForge footer. Never invent authors,
  institutions, dates or technical facts. Fill the page deliberately rather than
  leaving an accidental half-empty cover; no large decorative artwork and no
  duplicated document title on the first content page.
- A4 print-friendly margins (~2.1–2.2 cm), readable 11 pt Noto Serif body, Noto
  Sans headings/meta, Noto Sans Mono code, DejaVu fallbacks and a symbol fallback
  for arrows. Comfortable leading and spacing; clear heading hierarchy with a
  short blue accent rule under top-level sections.
- Running header: muted document title left, current top-level source section
  right, thin border; footer page number. Do not let subheadings overwrite the
  running section context or leave headers missing on body pages. Cover
  unnumbered; contents roman; body arabic from 1.
- Avoid orphan headings: protect headings with `\Needspace{...}` sized to the
  heading chain (parent + first subsection) and the next meaningful block
  (especially short tables/diagrams), never reserving space for the heading
  alone; top-level/section headings require at least 12 baselines so they never
  sit as the last body line on a page. Keep short tables together when
  practical. Use `\raggedbottom`, widow/club penalties and non-breaking short
  code/terminal boxes. Long code, terminal and table content may span pages with
  localized continuation labels and repeated headers; labels stay with content
  and continuation terminal/code panels keep their panel background and readable
  foreground colours on every line.
- Localize visible chrome labels to Vietnamese when the document is Vietnamese
  (cover label, Contents, Input/Output, illustrative output, Continued, Note,
  Supplementary explanation, Quick summary, Diagram placeholder, missing-image
  placeholder reason `hình ảnh không khả dụng; chỉ để tham khảo` /
  `image not available; reference only`, Needs verification, No output,
  language names). Localize the provenance marker too (Vietnamese
  `Do AI tạo, chưa kiểm chứng`; English `AI-generated, unverified`) while
  keeping unverified content unmistakable.

## Components

- **Tables:** strong visible vertical/horizontal cell boundaries in
  `#94A3B8` (`arrayrulewidth` increased), blue-gray header row, alternating
  light rows; all table cells use one font family (`\sffamily`) with bold
  headers. Short tables (≤10 rows) use a non-breaking `minipage`+`tabular` to
  stay together; long tables use `longtable` with repeated headers. Adaptive
  column widths from weighted content lengths with floors for the longest
  allowed segment, safe wrapping for long identifiers/URLs, preserved
  cells/values, never overlap, clip or overflow. Escape all non-verbatim text
  centrally (including `--`/`---` and quote ligatures) so identifiers such as
  `--gc-sections` survive. Allow identifier breaks at `_`, `.` or `/` boundaries
  only inside narrow table cells (never in running prose, headings, captions or
  inline code in prose), never mid-token, never between two underscores and
  never before a file extension. Every table keeps its provenance marker.
- **Code:** blue-gray source-code container (`code_bg`/`code_header`) with local
  deterministic syntax highlighting (comments muted, keywords/preprocessor blue,
  types/directives/strings teal) implemented without shell escape or external
  execution. Thin filename/language header; omit the source filename when it is
  the lesson's own source file (show it only when it adds information), no
  redundant shell labels; original `.txt` artifact and whitespace/code
  characters remain byte-identical; wrapping must not mutate source code. Long
  boxes continue with a localized title.
- **Terminal:** one coherent dark terminal container per block with command and
  corresponding output visually grouped inside the same frame. Header shows the
  shell once; internal labels distinguish command vs output without repeating the
  shell. Command text uses `#F1F5F9`, output `#CBD5E1` on `#17212E`; apply the
  foreground colour on every verbatim line so continuation text stays readable
  across page breaks. Avoid unnecessary Verbatim vertical spacing/padding inside
  terminal boxes and keep consistent spacing after code/terminal panels. Split
  terminal provenance: `input` is always source-verified/verbatim, block
  provenance describes the output. Output state is truthful: `known_empty`
  (silent-on-success command allowlist: mkdir, cp, gcc -E/-S/-c, ld, objcopy,
  with surrounding context expecting success) shows the localized "(no output)"
  line; `unknown` (source omitted output or expected-failure negative test)
  shows no output label and a neutral localized run-for-output line, never
  "(no output)" and never labelled source. Verified output uses clear labels;
  generated/illustrative output uses the illustrative-output label and compact
  localized amber marker on the output part only (`Do AI tạo, chưa kiểm chứng` /
  `AI-generated, unverified`), never on the header; never claim an unverified
  command executed. Keep input/output labels with at least two following lines
  (label Needspace) so no label sits alone at a page bottom. Non-Linux
  PowerShell/cmd or MSYS2/cmd inputs carry localized “Needs verification”;
  surrounding prose must not refer to a dropped sibling OS variant as if it
  were present (audited live-acceptance check; renderer does not rewrite prose).
- **Diagrams:** preserve original embedded assets and never edit the source SVG
  file; scale for readability (near full text width, capped height), light frame,
  centered caption and semantic V4 palette colours (the render-time SVG copy maps
  generic fills/strokes/markers to semantic config tokens: surface, border,
  accent, heading) without changing technical labels or geometry; captions stay
  in the same figure. Generated TikZ uses design colour definitions and remains
  marked. Invalid/missing diagrams degrade to a captioned placeholder; never fail
  the whole PDF. SVG conversion must keep Vietnamese diagram text extractable
  (current `rsvg-convert`/cairo output uses CID Identity-H subsets for
  non-Latin Vietnamese glyphs and WinAnsi subsets for Latin-1 glyphs, both with
  ToUnicode maps); never modify source assets to achieve this, and record any
  converter limitation in the checklist.
- **Notes and supplementary explanations:** concepts/notes use the restrained
  teal concept surface (`#E7F2F0`/`#0F766E`); non-source supplementary
  theory/notes use the same calm surface with an amber accent/badge so they stay
  visibly separate from source prose. Theory body text stays plain paper; every
  non-source block visibly carries the localized marker and passes the manifest
  check.
- **References/links:** wrap long URLs safely, make trusted `http/https` links
  clickable, keep relative lesson/repo link labels as plain text, and show every
  external URL visibly in breakable monospace in table cells/reference tables
  (never only a clickable label); keep all text escaped and never execute
  model-generated LaTeX.
- **Summaries and lists:** a `note` with `role: "summary"` renders as one compact
  non-breaking teal concept box titled `Tóm tắt nhanh`/`Quick summary` with one
  localized AI marker (it must not split across pages). The summary's own title
  never renders as a heading, TOC entry, bookmark or running header. Theory/note
  Markdown lists render as real `itemize`/`enumerate`; collapsed `• …` / `1) …`
  inline sequences are recovered deterministically, and a trailing non-item
  sentence after the list becomes its own paragraph. When terminal output has
  fewer than two lines, its output label and lines stay together in one
  unbreakable group. Missing-image reference placeholders localize their reason
  line through `LABELS` (`vi`: `hình ảnh không khả dụng; chỉ để tham khảo`,
  `en`: `image not available; reference only`).

## Teaching/editorial quality (prompt-linked)

The runtime prompt (`PROMPT_VERSION = "9"`, `CLAUDE.md` universal rules,
`profiles/coding.md`, `schema.SCHEMA_TEXT` and the deterministic editorial
guidance layer) keeps lab-style lessons nearly complete and teaches clearly
with no redundant repetition and no unnecessary syntax narration. It preserves
source structure, facts, commands, outputs, code verbatim, tables, warnings,
exercises, references, complete heading hierarchy and provenance; it has no
hard prose-ratio budget and no rigid step template. Each top-level `##` chapter
starts with exactly one `role: "summary"` note (`ai-generated`, 3–5 bullet lines
restating only source facts; bullets state knowledge only and never mention the
lesson/document, figures/images or attached/missing assets) rendered as a
compact non-breaking teal `Tóm tắt nhanh`/`Quick summary` box with one
localized marker; the summary's own title is never a heading. The validator
keeps summaries only when the chapter has at least
`[flow].summary_min_source_words` source words or two subsections, drops meta
bullets and bullets near-copying a source sentence at
`[flow].summary_copy_overlap`, and drops summaries with fewer than three
remaining bullets. Lists stay one item per line and render as real list
environments (collapsed sequences are recovered, with trailing non-item
sentences rendered as paragraphs after the list); Markdown links preserve relative paths as plain text, external URLs
as clickable links with visible monospace URLs in tables/references, and every
source URL must appear in output (a missing set warns and appends a deterministic
source reference table); a theory/note sentence ending in `:` or `ví dụ` must be
directly followed by its introduced code/terminal/table/list block (validation
warns, audit checks, renderer never rewrites prose). Terminal output states are
distinguished in the contract: if the source states the command is silent on success
(mkdir, cp, gcc -E/-S/-c, ld, objcopy) and the surrounding context expects
success (not an expected-failure negative test), use empty output with
`output_state: "known_empty"` and provenance `source`; if the source omitted
output or the command is a negative test expecting an error/warning, use empty
output with `output_state: "unknown"` and provenance `source` (or keep source
error text if given; rendered neutrally, never as no output). Never emit placeholder-only
illustrative output or `<...>` template lines. Follow the mixed-OS tie-break:
keep only the Linux variant when both Linux and Windows/MSYS/PowerShell/cmd
variants exist and keep surrounding prose consistent; a non-Linux-only variant
stays verbatim and marked needs verification. Prompt assembly stays deterministic
and token-efficient (each layer once). Prose ratio remains an informational
metric in the PDF audit (never a failure). These are runtime teaching
instructions; development/review workflow rules stay in `docs/rules/` and must
not be mixed into the runtime prompt. Prompt changes are not verified teaching
quality until a separately authorized live generation is reviewed.

## Mandatory visual review and self-correction

Before implementation, verify the installed OpenCode model metadata reports image
input (`modalities.input` includes `image`/`attachment`) and the CLI documents
local file attachment (`opencode run --file/-f`). Do not run a live provider
request for this check.

After every meaningful visual implementation or persistent visual defect:

1. Generate the actual PDF from captured lesson data (no live provider).
2. Render every PDF page to PNG images at readable resolution.
3. Capture relevant Qt/QML screenshots (including resized panels and real
   splitter drags) when desktop code changes.
4. Directly inspect the images using the current model's native vision (the
   model must actually receive and analyze the images; tool output or passing
   tests alone is not inspection). Verify the vision path, not just metadata.
5. Identify concrete defects in typography, colours, contrast, hierarchy,
   spacing, tables, code, terminal presentation, diagrams, pagination, cover,
   outline and headers.
6. Fix the implementation.
7. Re-render and visually verify the corrections.

Use contact sheets for overall consistency across all pages and full-resolution
images for detailed page review. Keep before/after images outside ignored `out/`.
Limit the review to three focused correction rounds; report remaining defects
honestly. Unit tests, successful LaTeX builds and zero compiler warnings are not
visual-quality evidence. No delegated reviewer, nested AI session, model fallback
or live lesson generation is allowed; preserve evidence and commit only after
verification.

## Desktop reader rules

- Keep the PDF primary. Provide a collapsible outline panel driven by PDF
  bookmarks, clicking navigates QtPdf, highlight the current outline entry,
  improve dark-mode outline contrast and show the explicit no-bookmark state.
- Panels are natively resizable with `SplitView` handles (sidebar/workspace,
  outline/PDF reader, History/Model & usage, reading/Master Prompt), with visible
  handles, resize cursors, sensible minimums, collapse/reopen and reading-position
  preservation across resizes. Persist dimensions in `QSettings` and provide a
  reset action.
- Model & usage labels/values must not overlap; show neutral `—` for unavailable
  metrics, distinguish pipeline vs auxiliary requests and expose the complete
  model identifier via tooltip/accessibility/click-to-copy.
- Allow opening a user-selected local PDF without invoking generation; reject
  non-local/non-PDF selections. Preserve light/dark theme, keyboard/focus,
  accessibility and worker-thread rules.
