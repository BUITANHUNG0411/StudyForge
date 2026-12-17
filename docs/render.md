# Rendering

Visual/design rules: [pdf-design](rules/pdf-design.md). Colour tokens live in `config.toml` `[render.colors]`; font families in `[fonts]`.


The ordered blocks define the lesson content. The renderer uses validated referenced assets and document metadata on the canonical source heading outline to produce the primary reading PDF. Retain the block list, manifest and diagnostic logs alongside it.

## Completeness check (finding 27)

The renderer emits a manifest of block ids it rendered (and whether each non-source block carries its localized marker). A test compares it to `blocks.json`; any dropped or reordered block, or any unmarked non-source block, fails.

## Output layout (finding 28)

`out/<lesson-slug>/<timestamp>/` containing `blocks.json`, `master_prompt.txt`, `lesson.pdf`, `logs/`. Runs never overwrite earlier runs.

## Canonical heading outline

- `pipeline.stages.source_outline(md_text)` parses the original Markdown with `markdown-it-py`: headings inside fenced code blocks are excluded; every heading gets a unique `index`/`key` (duplicate titles remain distinct), Markdown depth `1–6`, and `parent` index. Source order and hierarchy are deterministic.
- `Renderer` reconciles validated blocks with this outline. Blocks may carry exact source `title`/`level`, may lack `level` (older recorded outputs), and may omit parent headings that had no directly owned body. Missing source headings are restored deterministically before the next matched section (no AI request, no invented headings). Each canonical heading emits body heading, TOC entry and PDF bookmark from the same plan, so parent-child structure and clickable destinations match the Markdown tree. Levels map to chapter/section/subsection/subsubsection/paragraph/subparagraph with `tocdepth=5`, `bookmarksdepth=5`.
- `heading` blocks carry no body; supplementary non-source titles are still allowed but never replace or duplicate source headings.

## LaTeX path

- Engine: `xelatex` via `latexmk -interaction=nonstopmode` with `latex_build_timeout_s` (`config.toml`); keep logs and show the first error in the app's progress panel (finding 34).
- Fonts (finding 29): `fontspec` with Noto Serif/Sans for text and Noto Sans Mono (or DejaVu Sans Mono) for code; DejaVu is the fallback. Font names live in `config.toml` (`[fonts]`). Use `polyglossia` or `babel` for language. The `doctor` check must verify that a Vietnamese-capable text font and a mono font are installed, and fail with a clear message naming the missing font if not.
- Code (finding 30): `fvextra` (fancyvrb) under `xelatex` with the document's UTF-8 mono font, via `\VerbatimInput` from the preserved `.txt` source file. Language-aware syntax highlighting is implemented locally in Python by writing a separate `.hl` escape file with colour macros (`\SFtok{role}{literal-token}`) while leaving the original `.txt` byte-identical; whitespace runs and all source characters are preserved inside `fvextra`. No Pygments, `listings`, shell escape or external highlighter is used (reason: `listings` corrupts Vietnamese combining diacritics). Long/multipage code uses breakable `tcolorbox` boxes with localized continuation titles. `minted` remains unnecessary and would require shell escape.
- Design system V4 — Balanced Engineering Handbook (`docs/rules/pdf-design.md`): semantic palette from `config.toml` (paper/white, slate body, blue accent, blue-gray code containers `#E8EEF6`/`#D5DFEC`, dark navy terminals `#17212E`/`#253244` with light command/output text, teal concept surface `#E7F2F0`/`#0F766E`, table borders `#94A3B8`). Cover uses actual metadata only with restrained blue side accent and source card. TOC/bookmarks/body headings come from the single canonical outline. Running headers carry the document title and current top-level section; east Asian/Vietnamese chrome labels are localized, including the provenance marker (`Do AI tạo, chưa kiểm chứng` for Vietnamese, `AI-generated, unverified` for English) checked by the manifest. Code headers show language/source file compactly without redundant shell labels; one dark terminal component groups command/output inside one frame. Coloured verbatim files prefix every line with the foreground colour so continuation text keeps its readable terminal colours across page breaks, while the original `.txt` code artifacts stay byte-identical; `vspace=0pt` and compact terminal box padding avoid unnecessary terminal whitespace. Embedded SVG render copies normalize generic diagram colours to the semantic palette tokens without modifying source assets or technical content. Short tables (≤10 rows) use non-breaking `minipage`+`tabular`; long tables use `longtable` with repeated headers. `\Needspace` reserves room for the full parent→first-subsection heading chain plus its following block so parent headings never sit alone at a page foot; break opportunities are added only inside long technical tokens/URLs to avoid awkward identifier wrapping. Long content uses tcolorbox/table continuation/header mechanisms; no `needspace`-before-longtable duplication. TeX packages `fontspec`, `polyglossia`, `geometry`, `preview`, `tabularx`, `graphicx`, `xcolor`/`colortbl`, `longtable`, `array`, `ragged2e`, `fvextra`, `tcolorbox`, `float`, `caption`, `titletoc`, `titlesec`, `hyperref`, `xurl`, `needspace`, `tikz`/PGF are checked by `pipeline.doctor` via `kpsewhich` plus expanded trial compile; the renderer still invokes only `latexmk` through the existing sandbox with no shell escape.
- Smoke test: the Vietnamese sample lesson is the first smoke test; Vietnamese in code comments must render correctly.
- Escaping (finding 31): inline Markdown is a defined subset (emphasis, inline code, links, lists) converted through ONE function. Escape `$ _ % & # ^ ~ \ { }` everywhere; fuzz-test this. Vietnamese text passes through as UTF-8.
- SVG (finding 33): reject SVGs containing scripts or external references before conversion. Convert accepted SVG->PDF with `rsvg-convert` or Inkscape before including it.
- Diagram failure (finding 14): compile each TikZ block on its own at the gate. On failure, retry once, then degrade to a captioned placeholder; the PDF build must never fail because of one diagram.

## Offline replay

Replay captured response data through the real parse → validate → heading-outline → LaTeX renderer path without a live provider (e.g. `tests/fixtures/c_to_elf/attempt0.recovered.raw.txt` into `out/replay-c-to-elf-v4/lesson.pdf`). Verify manifest/block parity, code artifact byte identity, localized provenance markers, absence of LaTeX errors/overfull boxes/missing characters, heading hierarchy and clickable destinations, then render all pages for mandatory native-vision review.

## Display

The desktop app displays the produced `lesson.pdf` in-app (see `ui.md`). There is no HTML/web renderer.
