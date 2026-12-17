# Rendering

The ordered blocks define the lesson content. The renderer uses validated referenced assets and document metadata to produce the primary reading PDF. Retain the block list, manifest and diagnostic logs alongside it.

## Completeness check (finding 27)

The renderer emits a manifest of block ids it rendered (and whether each non-source block carries its marker). A test compares it to `blocks.json`; any dropped or reordered block, or any unmarked non-source block, fails.

## Output layout (finding 28)

`out/<lesson-slug>/<timestamp>/` containing `blocks.json`, `master_prompt.txt`, `lesson.pdf`, `logs/`. Runs never overwrite earlier runs.

## LaTeX path

- Engine: `xelatex` via `latexmk -interaction=nonstopmode` with `latex_build_timeout_s` (`config.toml`); keep logs and show the first error in the app's progress panel (finding 34).
- Fonts (finding 29): `fontspec` with Noto Serif/Sans for text and Noto Sans Mono (or DejaVu Sans Mono) for code; DejaVu is the fallback. Font names live in `config.toml` (`[fonts]`). Use `polyglossia` or `babel` for language. The `doctor` check must verify that a Vietnamese-capable text font and a mono font are installed, and fail with a clear message naming the missing font if not.
- Code (finding 30): `fvextra` (fancyvrb) under `xelatex` with the document's UTF-8 mono font, via `\VerbatimInput` from a file so code stays byte-identical. No syntax highlighting. Reason: `listings` corrupts Vietnamese combining diacritics. `fvextra` needs no Pygments or `--shell-escape`. `minted` is an optional upgrade ONLY if syntax highlighting is wanted later (needs Python, Pygments, `--shell-escape`).
- Smoke test: the Vietnamese sample lesson is the first smoke test; Vietnamese in code comments must render correctly.
- Escaping (finding 31): inline Markdown is a defined subset (emphasis, inline code, links, lists) converted through ONE function. Escape `$ _ % & # ^ ~ \ { }` everywhere; fuzz-test this. Vietnamese text passes through as UTF-8.
- SVG (finding 33): reject SVGs containing scripts or external references before conversion. Convert accepted SVG->PDF with `rsvg-convert` or Inkscape before including it.
- Diagram failure (finding 14): compile each TikZ block on its own at the gate. On failure, retry once, then degrade to a captioned placeholder; the PDF build must never fail because of one diagram.

## Display

The desktop app displays the produced `lesson.pdf` in-app (see `ui.md`). There is no HTML/web renderer.
