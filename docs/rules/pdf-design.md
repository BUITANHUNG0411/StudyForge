# PDF design rules — Modern Technical Textbook V2

Enforceable visual and structural rules for StudyForge's XeLaTeX output and its
in-app reader. Rendering mechanics live in [docs/render.md](../render.md); the
content/provenance invariants live in `CLAUDE.md` and `schema.md`.

## Direction and tokens

- Modern technical textbook for Vietnamese embedded-systems, STM32, C/C++,
  assembly, automotive and Linux study documents: quiet hierarchy, dominant
  readable document body, purposeful colour, no decorative artwork.
- One palette and one typography source. Palette lives in `config.toml`
  `[render.colors]` (Academic Navy `#17365D`, Technical Blue `#2563EB`, Concept
  Teal `#0F766E`, Amber `#D97706`, Error Red `#DC2626`, Slate `#475569`, Light
  Background `#F1F5F9`). Font names come from `[fonts]`; no component hardcodes
  arbitrary colours or font families.
- Role mapping: navy for headings/rules/table headers; blue for links, commands
  and keywords; teal for notes, verified output and types/directives; amber for
  generated provenance and warnings; slate for body/muted metadata; light for
  code/table/note surfaces. Colour is never the only signal (labels/text also
  carry meaning).

## Cover, contents and navigation

- A minimal academic cover uses only actual lesson metadata: title, source
  filename when available, localized document-type label and restrained
  geometric decoration. Never invent authors, institutions, dates or technical
  facts. The document title must not be duplicated on the first content page.
- Generate a detailed table of contents deterministically from validated block
  titles/source headings in source order, up to three heading levels. Never
  fabricate headings or numbering. Existing numbering in source titles is used
  verbatim; headings are unnumbered LaTeX commands with `\addcontentsline`.
- Every heading produces one TOC entry, one clickable internal link and one
  PDF bookmark at the appropriate level (no duplicate bookmarks). Use multiple
  local LaTeX passes (`latexmk`) so page numbers and links resolve. Provide
  localized “Contents”/“Mục lục” chrome only; that chrome is not lesson content.

## Page layout and typography

- A4, print-friendly margins (~2.1–2.2 cm), readable 11 pt body, restrained
  1.06 leading, clear heading sizes, Noto Serif/Sans and Noto Sans Mono with
  DejaVu fallbacks, and a symbol fallback so arrows (→/←) never disappear.
- Running header: document title on the left, current heading on the right,
  separated by a subtle rule; footer carries the page number. Cover is
  unnumbered; contents uses roman numerals; body restarts at arabic 1.
- Body text keeps source language; Chrome labels localize to Vietnamese when
  `lang == "vi"` (cover label, Contents, Input/Output, Continued, Note,
  Supplementary explanation, Diagram placeholder, Needs verification, No output,
  language names). Preserve the canonical provenance marker text.
- Prevent orphan headings, labels and captions; balance page breaks without
  large whitespace gaps. Use `\raggedbottom`, widow/club penalties and
  `needspace` for short boxes/headings; allow long code, terminal and table
  content to span pages with continuation labels and repeated headers.

## Components

- **Tables:** visible cell boundaries on all sides; navy header row with white
  bold sans text repeated on every page (`longtable`); subtle alternating light
  row backgrounds; adaptive column widths based on content; wrapping of long
  identifiers/URLs; preserve every cell and technical value; never shrink below
  a readable table size to force fit; no overlap/clipping/overflow.
- **Code:** language-aware local syntax highlighting with restrained colours
  (comments slate, keywords blue, types/directives/strings teal, numbers amber)
  implemented without shell escape or external execution. Monospace typography,
  light surface/header, language + source filename labels where available,
  continuation label when a block crosses pages. Original `.txt` source artifact
  and all whitespace/code characters are preserved exactly; visual wrapping must
  not mutate source code.
- **Terminal:** distinct input (navy header) and output (teal header) boxes.
  Each label is the box title so it cannot separate from its content; long boxes
  continue with a title. Generated/placeholder output uses the restrained amber
  treatment and canonical `AI-generated, unverified` marker; never claim an
  unverified command was executed. PowerShell/cmd inputs carry the localized
  “Needs verification” label.
- **Diagrams:** preserve original embedded assets; scale for readability with a
  maximum height and centered caption kept in the same `figure[H]`; convert SVG
  through the existing native sandbox. Generated TikZ uses semantic design
  colours where it references them and remains marked. Invalid/missing diagrams
  degrade to a captioned placeholder; never fail the whole PDF.
- **Notes and supplementary explanations:** distinct teal note boxes for
  source notes; amber concept boxes for non-source supplementary theory/notes;
  restrained provenance labels in titles instead of repeated intrusive red
  warning blocks. Every non-source block must still visibly carry the canonical
  marker and pass the manifest badge check.
- **References/links:** wrap long URLs safely, make trusted `http/https` links
  clickable, and keep all text escaped; never execute model-generated LaTeX.

## Desktop reader rules

- The PDF remains the primary reading surface. Provide a collapsible outline
  panel populated from the PDF's own bookmarks; clicking an entry navigates the
  QtPdf reader. Show no-bookmark state clearly.
- Model & usage labels and values must not overlap; use a neutral dash (`—`)
  for unavailable/pre-run metrics, distinguish pipeline vs auxiliary requests,
  and expose the complete model identifier via accessible name, tooltip and
  click-to-copy.
- Users may open a chosen local PDF for reading without invoking any generation
  backend; reject non-local/non-PDF selections. Preserve existing light/dark
  theme, keyboard/focus, accessibility and worker-thread rules.
