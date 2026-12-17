# PDF design rules — Minimal Engineering Handbook (V3)

Enforceable editorial, visual and verification rules for StudyForge's XeLaTeX
output and its in-app reader. Rendering mechanics live in
[docs/render.md](../render.md); content/provenance invariants live in
`CLAUDE.md` and `schema.md`.

## Direction and tokens

- **Minimal Engineering Handbook**: clean contemporary technical editorial layout
  for Vietnamese embedded-systems, STM32, C/C++, assembly, automotive and Linux
  learning documents. Quiet hierarchy, generous but efficient spacing, readable
  Vietnamese typography, restrained colour, subtle backgrounds and thin borders.
  Avoid excessive boxes, dark header fills, badges and decorative artwork.
- One semantic palette lives in `config.toml` `[render.colors]`: Slate
  `#1E293B` headings/body, Blue `#2563EB` primary accent/links/keywords, Teal
  `#0F766E` conceptual emphasis/types/notes, off-white `#F8FAFC` code
  backgrounds, light border `#E2E8F0`, Amber `#92400E` for compact restrained
  unverified-content indicators, plus light `#F1F5F9`. Fonts come from
  `[fonts]`; no component hardcodes arbitrary colours or font families.
- Role mapping: slate for headings/body, blue for links, rules, commands and
  keywords, teal for notes, conceptual emphasis, verified output and
  types/directives/strings, muted slate for metadata/comments, off-white for
  code/terminal surfaces, light border for frames. Colour is never the only
  signal (labels/text also carry meaning).

## Cover, contents and navigation

- A minimal typographic cover uses only actual lesson metadata: title, source
  filename when available, localized document-type label and restrained thin
  geometric rules. Never invent authors, institutions, dates or technical
  facts. No dark fills, large decorative artwork or duplicated document title
  on the first content page.
- Build a detailed, properly grouped table of contents deterministically from
  validated block titles in source order. Use actual source heading levels:
  blocks may carry optional source `level` (Markdown heading depth 1–6), and the
  pipeline supplies a deterministic source outline for level lookup; fall back
  to numbered-title patterns only for older blocks. Never fabricate headings or
  numbering; do not invent source headings that the model omitted.
- Every rendered heading produces one TOC entry, one clickable internal link
  and one PDF bookmark at the correct grouped level (no duplicate bookmarks).
  Use `latexmk` passes so page numbers/links resolve. Localized
  “Contents”/“Mục lục” chrome is the only non-lesson TOC text.

## Page layout and typography

- A4 print-friendly margins (~2.1–2.2 cm), readable 11 pt Noto Serif body,
  Noto Sans headings/meta, Noto Sans Mono code, DejaVu fallbacks and a symbol
  fallback for arrows (→/←). Comfortable leading and paragraph/heading spacing;
  clear heading hierarchy with blue accent rule under top-level sections and
  generous space before sections/subsections.
- Running header: muted document title left, current heading right, thin light
  border; footer page number. Cover unnumbered; contents roman; body arabic from
  1. `\raggedbottom`, widow/club penalties and non-breaking short code/terminal
  boxes avoid orphans/splits without large whitespace gaps. Long code, terminal
  and table content may span pages with localized continuation labels and
  repeated table headers; labels stay with their content.
- Localize visible chrome labels to Vietnamese when the document is Vietnamese
  (cover label, Contents, Input/Output, Continued, Note, Supplementary
  explanation, Diagram placeholder, Needs verification, No output, language
  names). Keep the canonical provenance marker text.

## Components

- **Tables:** visible thin vertical/horizontal cell boundaries; light header
  background with slate bold sans text (not dark fills), repeated on every page
  via `longtable`; subtle alternating off-white row backgrounds; adaptive column
  widths from content; wrapping long identifiers/URLs; preserve every cell and
  technical value; never shrink below a readable table size; no overlap,
  clipping or overflow.
- **Code:** language-aware local syntax highlighting with restrained colours
  (comments muted, keywords/preprocessor blue, types/directives/strings teal)
  implemented without shell escape or external execution. Off-white background,
  thin border and a subtle filename/language label instead of heavy dark
  headers; continuation label when crossing pages. Original `.txt` artifact and
  all whitespace/code characters remain byte-identical; visual wrapping must not
  mutate source code.
- **Terminal:** combine each terminal block's command and corresponding output
  into one coherent visual component (one framed box) with clear internal
  command vs output labels, not two disconnected heavy boxes. Keep labels with
  their content; long boxes continue with a title. Verified output uses teal
  emphasis; generated/placeholder output uses compact amber `AI-generated,
  unverified` styling; never claim an unverified command executed. Non-Linux
  PowerShell/cmd inputs carry localized “Needs verification”.
- **Diagrams:** preserve original embedded assets; scale for readability with
  centered captions kept in the same `figure[H]`; SVG conversion stays in the
  existing native sandbox. Generated TikZ uses design colour definitions where
  referenced and remains marked. Invalid/missing diagrams degrade to a
  captioned placeholder; never fail the whole PDF.
- **Notes and supplementary explanations:** restrained teal-accented note
  surface for source notes; light slate/amber-accented concept surface for
  non-source supplementary theory/notes; compact provenance label in the header
  instead of coloured fills or repeated intrusive warning blocks. Every
  non-source block must visibly carry the canonical marker and pass the manifest
  badge check.
- **References/links:** wrap long URLs safely, make trusted `http/https` links
  clickable, and keep all text escaped; never execute model-generated LaTeX.

## Teaching/editorial quality (prompt-linked)

The prompt must instruct a technical teacher, not a Markdown-to-JSON
transcriber: coherent progression, concept before complex steps where the
source supports it, grouped command/output/explanation, clear expected
observations, concise paragraphs without losing facts, adaptive use of
comparisons/tables/diagrams/examples, no arbitrary expansion, and preservation
of source code, facts and heading hierarchy. Prompt changes are not considered
verified teaching quality until separately authorized live generation is
reviewed.

## Mandatory visual review and self-correction

Before implementation, verify the selected OpenCode model metadata reports image
input (`modalities.input` includes `image`/`attachment`) and the CLI documents
local file attachment (`opencode run --file/-f`). Do not run a live provider
request just to perform this check.

After every meaningful visual implementation:

1. Generate the actual PDF from captured lesson data (no live provider).
2. Render PDF pages to PNG images at readable resolution.
3. Capture relevant Qt/QML screenshots when desktop code changes.
4. Directly inspect the images using the current model's native vision (receive
   and analyze the images; tool output alone is not inspection).
5. Identify defects in typography, colours, hierarchy, spacing, tables, code,
   terminal presentation, diagrams and pagination.
6. Fix the implementation.
7. Re-render and visually verify the corrections.

Use contact sheets for consistency across all pages and full-resolution images
for detailed page inspection. Limit the review to three focused correction
rounds; report remaining defects honestly. Unit tests, successful LaTeX builds
and zero compiler warnings are not visual-quality evidence. Do not claim visual
inspection unless images were actually received and analyzed. No delegated
reviewer, nested AI session, model fallback or live lesson generation is allowed;
preserve before/after screenshots as evidence and commit only after verification.

## Desktop reader rules

- Keep the PDF primary. Provide a collapsible outline panel driven by PDF
  bookmarks, clicking navigates QtPdf, and show the explicit no-bookmark state.
- Model & usage labels/values must not overlap; show neutral `—` for unavailable
  metrics, distinguish pipeline vs auxiliary requests and expose the complete
  model identifier via tooltip/accessibility/click-to-copy.
- Allow opening a user-selected local PDF without invoking generation; reject
  non-local/non-PDF selections. Preserve light/dark theme, keyboard/focus,
  accessibility and worker-thread rules.
