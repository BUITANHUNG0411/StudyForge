# Rendering

Visual/design rules: [pdf-design](rules/pdf-design.md). Colour tokens live in `config.toml` `[render.colors]`; font families in `[fonts]`.


The ordered blocks define the lesson content. The renderer uses validated referenced assets and document metadata to produce the primary reading PDF. Retain the block list, manifest and diagnostic logs alongside it.

## Completeness check (finding 27)

The renderer emits a manifest of block ids it rendered (and whether each non-source block carries its marker). A test compares it to `blocks.json`; any dropped or reordered block, or any unmarked non-source block, fails.

## Output layout (finding 28)

`out/<lesson-slug>/<timestamp>/` containing `blocks.json`, `master_prompt.txt`, `lesson.pdf`, `logs/`. Runs never overwrite earlier runs.

## LaTeX path

- Engine: `xelatex` via `latexmk -interaction=nonstopmode` with `latex_build_timeout_s` (`config.toml`); keep logs and show the first error in the app's progress panel (finding 34).
- Fonts (finding 29): `fontspec` with Noto Serif/Sans for text and Noto Sans Mono (or DejaVu Sans Mono) for code; DejaVu is the fallback. Font names live in `config.toml` (`[fonts]`). Use `polyglossia` or `babel` for language. The `doctor` check must verify that a Vietnamese-capable text font and a mono font are installed, and fail with a clear message naming the missing font if not.
- Code (finding 30): `fvextra` (fancyvrb) under `xelatex` with the document's UTF-8 mono font, via `\VerbatimInput` from the preserved `.txt` source file. Language-aware syntax highlighting is implemented locally in Python by writing a separate `.hl` escape file with colour macros (`\SFtok{role}{literal-token}`) while leaving the original `.txt` byte-identical; whitespace runs and all source characters are preserved inside `fvextra`. No Pygments, `listings`, shell escape or external highlighter is used (reason: `listings` corrupts Vietnamese combining diacritics). Long/multipage code uses breakable `tcolorbox` boxes with localized continuation titles. `minted` remains unnecessary and would require shell escape.
- Design system V3 — Minimal Engineering Handbook (`docs/rules/pdf-design.md`): minimal typographic slate/blue/teal cover from actual metadata (no invented author/date), detailed grouped TOC built from validated block titles using optional block `level` and the pipeline's deterministic source outline for level lookup (clickable entries, single PDF bookmarks up to three heading levels; never invents omitted headings), running headers/page numbers, light-header adaptive longtable tables with repeated headers/cell boundaries/alternating rows, subtle filename/language code labels on off-white surfaces, one coherent terminal component combining command/output labels with compact provenance styling, captioned figures kept with diagrams, localized Vietnamese chrome labels, wrapped clickable reference URLs and restrained note/concept boxes. Short code/terminal boxes are non-breaking; long ones use tcolorbox continuation titles without `needspace` (which duplicated longtable headers). TeX packages `fontspec`, `polyglossia`, `geometry`, `preview`, `tabularx`, `graphicx`, `xcolor`/`colortbl`, `longtable`, `array`, `ragged2e`, `fvextra`, `tcolorbox`, `float`, `caption`, `titletoc`, `titlesec`, `hyperref`, `xurl`, `tikz`/PGF are checked by `pipeline.doctor` via `kpsewhich` plus expanded trial compile; the renderer still invokes only `latexmk` through the existing sandbox with no shell escape.
- Smoke test: the Vietnamese sample lesson is the first smoke test; Vietnamese in code comments must render correctly.
- Escaping (finding 31): inline Markdown is a defined subset (emphasis, inline code, links, lists) converted through ONE function. Escape `$ _ % & # ^ ~ \ { }` everywhere; fuzz-test this. Vietnamese text passes through as UTF-8.
- SVG (finding 33): reject SVGs containing scripts or external references before conversion. Convert accepted SVG->PDF with `rsvg-convert` or Inkscape before including it.
- Diagram failure (finding 14): compile each TikZ block on its own at the gate. On failure, retry once, then degrade to a captioned placeholder; the PDF build must never fail because of one diagram.

## Display

The desktop app displays the produced `lesson.pdf` in-app (see `ui.md`). There is no HTML/web renderer.
