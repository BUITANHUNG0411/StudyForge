# StudyForge — developer documentation

StudyForge turns a local Markdown lesson (with optional code, SVG/PNG assets and relative files) into a printable PDF rendered from LaTeX in the lesson's language. It includes a local PySide6/QML desktop application with an integrated QtPdf reader and a Python command-line pipeline.

The desktop application is a document-focused learning workspace: import a lesson, run one generation request, inspect the checked master prompt, read the generated PDF with outline navigation, and reopen past documents from history. Everything is local; there is no web server.

Repository: <https://github.com/BUITANHUNG0411/StudyForge>

## Screenshots

| Desktop reading workspace | Generated PDF handbook |
|---|---|
| ![StudyForge desktop reader](docs/screenshots/desktop/03-light-reading.png) | ![V4 PDF cover](docs/screenshots/v4/round3/pdf/page-01-cover.png) |

More visual evidence lives in [docs/screenshots/desktop](docs/screenshots/desktop) and [docs/screenshots](docs/screenshots) (V2–V4 PDF iterations and the V4 hotfix before/after pages). Current Home/Read review evidence is `docs/screenshots/main-view/` (`*-v3.png` and `contact-sheet-v3.png`; v1/v2 preserved); Phase B run-state and Read-status evidence is `docs/screenshots/run-view/` (`*-v2.png` and `contact-sheet-v2.png`; v1 preserved).

## Features

- Native file/folder pickers, typed local paths and single-file drag-and-drop.
- One AI generation request per Run by default (no automatic retries or model fallback). The OpenCode adapter passes a deterministic session title and pins its title utility (`small_model`) to the configured model so no automatic title request can drift to another model. A failure shows a plain Vietnamese message mapped from its kind (format, validation, render, OpenCode login, cancellation) with the retry reminder that a retry costs one AI request; concrete errors, first cause and log path stay in **Chi tiết** and the event log, with a user-initiated **Retry (new request)**.
- Preflight **doctor** check before generation; required failures stop the run clearly.
- Honest lifecycle stages (`Doctor`, `Stage 1`, `Stage 2`, `Render`, `Done`, `Failed`, `Cancelled`) with cancellation and safe close-while-busy (cancel, wait for cleanup, then exit). Structured pipeline step events (`read`, `prompt`, `generate`, `validate`, `diagrams`, `render`) carry start/end timestamps, observed durations and only measured facts; failed/cancelled runs mark the active step and persist the finalized event list in `summary.json`.
- Checked master prompt inspector (collapsible, vertically resizable, read-only, selectable, Unicode clipboard copy).
- All desktop UI/status copy is Vietnamese, centralized in `desktop/strings.py` and read through `Controller.tr` for easy later i18n.
- Three-state centre view: **Home** ("Rèn bài học thành giáo trình", actions, dashed primary-tinted drop zone with upload icon and hover highlight, three step cards, **Gần đây** cards with crop-top cached off-thread QtPdf previews, page count and per-PDF reading progress; top bar shows only brand + theme + settings until a lesson is selected), **Run** (five-step vertical timeline Đọc bài → Lắp master prompt → AI viết → Kiểm tra → Dàn trang with done/running/pending/failed/cancelled icons, up to two event-derived detail lines with full-text tooltip, observed duration, Cancel/Retry only in the run header, state-dependent title `Đang rèn tài liệu` / `Rèn chưa thành công` / `Đã huỷ` / `Đã xong`, no internal stage chip, plain failure copy vs technical **Chi tiết**/event log, collapsible short event log and read-only **Prompt gốc** section on the right; no percentages or time estimates; failure/cancellation keep the failed/cancelled step visible until Trang chủ), and **Read** (single-line lesson title elided with tooltip, outline first in the left column, compact Workshop strip, no Model & usage, right collapsible **Lần chạy** / **Prompt gốc** pane, no second Bit, bottom page/progress/zoom bar with fit-width default, restored last page per PDF, bottom status `Đang đọc trang x/y`).
- Left column navigation (Trang chủ / Thư viện / Đang đọc) with Workshop (Bit, padded card or compact Read strip); Bít's `validating` and `diagram` sprites follow the validate and diagram pipeline steps (`imagegen` remains reserved), the generated-document list lives under the **Thư viện** tab in the centre, and compact **Model & usage** appears only while a run is active, shows request count, tokens and elapsed time as soon as reported, and sizes to its content (no placeholder rows).
- QtPdf reading workspace: page navigation, zoom, fit-width, resize refit preserving the current page, outline in the left column, **Open PDF** and **Open output folder** (only validated local outputs).
- Native draggable `SplitView` panels (left column/centre, centre/Master Prompt) with visible handles, resize cursors, collapse/reopen, persisted dimensions in `QSettings` and reset-layout action.
- Document history scanned from the output root in a background thread (no separate database), cached first-page thumbnails under `$XDG_CACHE_HOME/StudyForge/thumbnails`, and minimal persistent settings (`QSettings`: theme, output root, layout, mascot options and reading progress).
- Light and dark themes with shared semantic design tokens, accessible labels, visible focus rings and keyboard shortcuts.
- Balanced Engineering Handbook PDF output (V4, rules in `docs/rules/pdf-design.md`, tokens in `config.toml` `[render.colors]`): balanced cover from actual metadata, deterministic Markdown heading tree driving body headings/TOC/PDF bookmarks (duplicate headings preserved, omitted parent headings restored), running headers/page numbers, localized chrome and provenance markers, blue-gray syntax-highlighted code containers, dark terminal containers with readable command/output contrast, adaptive strongly bordered tables kept together when short, captioned diagrams, wrapped clickable references with visible monospace URLs, calm concept/note boxes, non-breaking chapter summary boxes and real list environments.
- Desktop reader refinements: collapsible PDF outline panel driven by PDF bookmarks, compact non-overlapping Model & usage panel with complete model identifier access, and “Open PDF…” for reading a chosen local PDF without invoking the generation backend.
- Packaging: local user installer, desktop launcher, scalable icon and Fedora `noarch` RPM spec/build script.

## Prerequisites

Required local installs:

- Python 3.11+.
- TeX distribution with `xelatex`, `latexmk` and local packages `fontspec`, `polyglossia` (Vietnamese), `geometry`, `preview`, `tabularx`, `graphicx`, `xcolor`/`colortbl`, `longtable`, `array`, `ragged2e`, `fvextra`, `tcolorbox`, `float`, `caption`, `titletoc`, `titlesec`, `hyperref`, `xurl`, `needspace`, `tikz`/PGF. `pipeline.doctor` checks these packages with `kpsewhich` and the trial compile.
- Fonts: static Noto Serif, Noto Sans and Noto Sans Mono, or the configured DejaVu fallbacks. `doctor` checks a Vietnamese-capable text font and a mono font.
- `rsvg-convert` (librsvg) or Inkscape for SVG assets.
- `bubblewrap` (`bwrap`) and util-linux `prlimit` for the mandatory Linux render sandbox.
- PySide6 6.8+ with QtQuick, QtQml and QtPdf.
- Python packages from `requirements.txt`: `markdown-it-py`, `Pillow`.
- OpenCode CLI (`opencode`), authenticated with `opencode auth login`, running the paid model configured in `config.toml` (`[backend].model`, default `opencode-go/deepseek-v4.1-flash`). This is the single AI runtime: no planner, no hidden call, no automatic fallback to another provider.

On Fedora, install the TeX/font/sandbox/rsvg packages from the distribution and install the Python requirements into a virtual environment with `--system-site-packages` if PySide6 is provided by the system.

## Run from a checkout

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pipeline.doctor
.venv/bin/python -m desktop
# CLI alternative (one lesson or a folder):
.venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md
```

Run artifacts go to `<output-root>/<lesson-dir>/<timestamp>/` containing `master_prompt.txt`, `blocks.json`, `summary.json`, `manifest.latex.json`, `logs/run.log` and `lesson.pdf`. The CLI default output root is `out/` in the repository; the desktop application defaults to `$XDG_DATA_HOME/StudyForge/out` (`~/.local/share/StudyForge/out`) and can be changed in Settings.

Folder inputs process Markdown lessons in deterministic filename order with a separate output directory per lesson. UTF-8 and BOM-marked Unicode inputs are supported. Symlinks, escapes and URL fetches are rejected at the input boundary.

## Project layout

| Path | Role |
|---|---|
| `pipeline/` | Input boundary, deterministic Stage 1 prompt assembly, validation, orchestration, events and `doctor` (must not import Qt). |
| `backends/opencode.py` | The single AI adapter: fresh tool-free OpenCode CLI sessions, NDJSON parsing, usage reporting and cleanup. |
| `render/` | LaTeX/XeLaTeX rendering with `latexmk`, syntax highlighting, SVG conversion and the mandatory Linux bubblewrap sandbox. |
| `desktop/` | PySide6/QML shell, `Controller`, one `QThread` worker and the integrated QtPdf reader. |
| `profiles/`, `samples/` | Subject rules (`coding.md`) and local sample lessons. |
| `tests/` | Offline/mocked-provider unit, replay, renderer and desktop tests; fixtures under `tests/fixtures/`. |
| `docs/` | Contracts, engineering rules, design docs, checkpoint, task graph and committed visual evidence. |
| `packaging/` | Local user installer and Fedora RPM spec/build scripts. |
| `prototype/` | Isolated QML UX mock reference; not imported by production code. |

Local run outputs (`out/`), virtual environments, caches, build products and LaTeX intermediates are ignored by `.gitignore` and are not committed. Use the CLI or desktop application to regenerate PDFs locally.

## Desktop usage

1. Choose a `.md` file or a lesson folder with **File…**, **Folder…**, drag-and-drop, or type a local path.
2. Press **Run** (or `Ctrl+Enter`). `doctor` runs first; required failures stop before any AI request.
3. Watch the five-step Run timeline with status icons, two-line event detail/duration (full text in tooltip) and the collapsible event log; **Cancel**/`Esc` and **Retry** live only in the run header (the top bar keeps the lesson path), while a plain failure message explains the outcome and that retrying costs one AI request. **Cancel** stops generation or rendering cooperatively and marks the current step. Closing while busy cancels and exits after cleanup. The current failed/cancelled step stays visible on the timeline until **Trang chủ**.
4. On Run the checked **Prompt gốc** section sits on the right and is copyable as soon as Stage 1 is ready. On Home failure/cancellation, expand the bottom **Master prompt (read-only)** inspector (or `Ctrl+P`), drag its splitter handle to resize, and collapse/reopen without losing the height.
5. On success the centre switches to Read: the PDF fills the workspace, the outline sits in the left column, the right context pane shows collapsible **Lần chạy** (only existing fields) and **Xưởng** sections, and the bottom bar shows page x / y, reading progress and zoom/fit. Use the bar or `Alt+Left`/`Alt+Right` for pages and `Ctrl+=`/`Ctrl+-` for zoom; drag the left-column or prompt splitters; **Open PDF** and **Open output folder** launch local paths only. The last page per PDF is saved and restored.
6. **Home** shows **Gần đây** cards with cached first-page thumbnails, page count and reading progress; click one to reopen it. **Trang chủ** / **Thư viện** / **Đang đọc** navigate the three main states; on narrow windows (<900 px) the rail moves into a drawer.
7. Settings holds the theme (`Ctrl+D` also toggles), configured model, output folder and **Reset workspace layout** (`Ctrl+Shift+R`). Idle **Model & usage** shows only the model and, if a doctor result is already available, environment status. During a run it adds request count, tokens and elapsed time as soon as reported and fits its content; full run details (requested/actual model, pipeline and auxiliary request counts, tokens, context window, elapsed time, correction rounds and reported cost) appear in the Read context pane only when present; partial `summary.json` metadata is written for failed and cancelled runs too.

Keyboard shortcuts: `Ctrl+O` open a lesson, `Ctrl+Enter` run/retry, `Esc` cancel, `Ctrl+D` theme, `Ctrl+P` prompt inspector, `Ctrl+Shift+O` outline, `Ctrl+Shift+R` reset layout, `Ctrl+=`/`Ctrl+-` zoom, `Alt+Left`/`Alt+Right` page navigation. Home shows the `Ctrl+O` and `Ctrl+Enter` hints.

## Install and package (Fedora)

### Local user install (no root)

```sh
PYTHON=.venv/bin/python packaging/install-local.sh
# or install with the default python3:
packaging/install-local.sh
# custom prefix:
PYTHON=.venv/bin/python packaging/install-local.sh "$HOME/.local"
```

This installs the application under `<prefix>/share/studyforge`, a launcher at `<prefix>/bin/studyforge`, the desktop entry at `<prefix>/share/applications/studyforge.desktop`, and the icon at `<prefix>/share/icons/hicolor/scalable/apps/studyforge.svg`. Launch with `studyforge` or from the application menu.

Uninstall:

```sh
packaging/uninstall-local.sh
```

The launcher uses `STUDYFORGE_PYTHON` if set, otherwise the interpreter chosen at install time (or `python3`). The interpreter must be able to import PySide6, `markdown_it` and `PIL`.

### RPM

```sh
packaging/build_rpm.sh
# Output: build/rpm/RPMS/noarch/studyforge-0.1.0-1.<dist>.noarch.rpm
```

The spec installs the application under `/usr/share/studyforge`, `/usr/bin/studyforge`, the desktop entry and the icon. It is `noarch` and declares its Fedora runtime `Requires`: Python 3 plus `python3-pyside6` (with `qt6-qtdeclarative`/`qt6-qtpdf`), `python3-markdown-it-py`, `python3-pillow`, `texlive-xetex`, `latexmk`, the `tex(_*.sty)` virtual provides checked by `pipeline.doctor`, Noto/DejaVu fonts, `librsvg2-tools`, `bubblewrap` and `util-linux`. Install the built RPM with `sudo dnf install ./build/rpm/RPMS/noarch/studyforge-0.1.0-1.fc45.noarch.rpm`. The OpenCode CLI is not in Fedora repositories, so the RPM does not require it; install/sign in separately and `pipeline.doctor` reports it clearly when absent or signed out. A fresh Fedora 45 container install needs about 1 GiB download and 3 GiB disk space. If rendering inside a rootless podman fedora:45 container, nested bubblewrap needs the narrow podman options `--security-opt label=disable --security-opt unmask=all --cap-add=SYS_ADMIN`; the application sandbox itself is unchanged. Clean uninstall: `sudo dnf remove studyforge`.

## Verification

```sh
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m compileall -q pipeline backends render desktop
qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml
.venv/bin/python -m pipeline.doctor
.venv/bin/python desktop/capture.py   # screenshots -> docs/screenshots/desktop/
.venv/bin/python desktop/capture.py --run-view   # Run/Read evidence -> docs/screenshots/run-view/
.venv/bin/python desktop/capture.py --quality    # offline fixture replays + Read quality evidence -> docs/screenshots/quality/
.venv/bin/python desktop/capture.py --batch      # multi-lesson jobs/checklist/summary/failed/Home evidence -> docs/screenshots/batch/
.venv/bin/python .opencode/skills/studyforge-pdf-quality/scripts/pdf_audit.py <lesson.pdf> \
  --blocks <blocks.json> --source <lesson.md>   # JSON report, non-zero on failure
```

Tests are offline/mocked-provider; renderer and desktop tests use the real TeX, fonts, `bwrap`, `prlimit` and Qt packages. The recorded-provider test drives the real pipeline and renderer through the desktop worker without a live AI request. Production screenshots are captured offscreen in light/dark themes at wide and narrow sizes with a recorded block list; Home and Read main-view evidence lives in [docs/screenshots/main-view](docs/screenshots/main-view), Phase B run-state and Read-status evidence lives in [docs/screenshots/run-view](docs/screenshots/run-view) (`*-v2.png` and `contact-sheet-v2.png`, v1 kept), multi-lesson batch evidence lives under [docs/screenshots/batch](docs/screenshots/batch), and older desktop/mascot/PDF evidence is preserved under [docs/screenshots](docs/screenshots). PDF v4 review evidence lives under [docs/screenshots/v4](docs/screenshots/v4).

## Current pipeline behavior

- Stage 1 is deterministic prompt assembly in Python (`PROMPT_VERSION = "9"`), with leak check and no AI call. The prompt keeps lab-style lessons nearly complete (teach clearly, no redundant repetition, no syntax narration), preserves source facts/commands/outputs/code/tables/warnings/exercises/references/headings/provenance, and drops the hard prose-ratio budget and rigid step template. It requires one 3–5-bullet `ai-generated` `role: "summary"` note at the start of each top-level `##` chapter (knowledge-only bullets, no meta statements about the lesson/figures/images or missing/attached assets; rendered as a compact non-breaking `Tóm tắt nhanh` box whose own title is never a heading), one-item-per-line real Markdown lists, Markdown link/source-URL preservation, and lead-in adjacency between `:`/`ví dụ` sentences and their introduced blocks. It keeps explicit terminal output states (`known_empty` only for silent-on-success commands in success context vs `unknown` when source omitted output or a negative test expects an error; neutral run-for-output line, never false "no output"), a ban on placeholder-only illustrative terminal output/template lines, and the Linux-only mixed-OS tie-break with consistent prose. The output contract requires strict literal JSON, forbids JavaScript expressions/`.map()`/functions/comments/trailing commas and includes a valid table block example. Validation sanitizes placeholder template lines out of AI terminal outputs (keeping real values; empty remainder becomes `unknown`), normalizes empty output states (negative-test context downgrades `known_empty` to `unknown`), drops non-Linux OS variants when a Linux variant exists, drops invalid/duplicate/low-content summaries with warnings (chapter needs `[flow].summary_min_source_words` words or two subsections; meta and near-copy bullets are dropped at `[flow].summary_copy_overlap`, and fewer than three remaining bullets drops the summary), warns and appends a deterministic source reference table for missing source URLs, and logs dangling lead-in warnings; raw validation rejects leftovers. The renderer reconciles blocks with the deterministic Markdown heading tree (excluding fenced code, duplicate titles distinct), restoring omitted parent headings and driving body headings/TOC/bookmarks from the same outline; it renders real lists/links/visible reference URLs/summary boxes (never summary titles as headings) and grouped short output labels deterministically, localizes missing-image placeholder labels through `LABELS`, and renders a trailing non-item sentence after a recovered list as its own paragraph.
- Pipeline step events: `pipeline.run` emits `step` events for `read` (lesson title, heading/image/code counts, missing-asset warnings), `prompt` (prompt version/chars/layers), `generate` (request sent, receiving; provider-reported tokens when available), `validate` (block count, warnings, summaries kept/dropped, terminal output states), `diagrams` (embedded/TikZ/degraded counts) and `render` (page count, LaTeX errors, PDF path); failure/cancellation marks the active step with a short message. Finalized events are persisted in `summary.json` `events`.
- Stage 2 sends the lesson and master prompt to a fresh, tool-free OpenCode session. Output is parsed into the ordered block schema (`theory`, `code`, `terminal`, `diagram`, `table`, `note`) with required provenance. The adapter extracts actual model/provider and token/cost usage from OpenCode JSON events when present; deterministic `--title` and sandbox `small_model` pinning avoid auxiliary title drift. The deterministic post-response work lives in one shared `stages.validate_response`; `run.revalidate(run_dir, output_root, on_event, source_path=None)` re-checks a saved `attempt*.raw.txt` into a new run directory with zero AI requests after verifying `meta.json` `source_path`/`source_sha256`, marking the generate step reused/skipped and writing `revalidated_from`/0-request summary fields. Whitespace-only code-block drift is repaired from the exact source fenced block with an info warning; other code changes still fail.
- Validation checks schema, types, provenance, source heading order, source-span-aware language fidelity (technical tokens excluded; low natural-word count warns) and verbatim source code/terminal input. One generation request by default; optional correction rounds exist only when `review_rounds > 0` is explicitly set in `config.toml`.
- Rendering reads the validated block list plus the deterministic source heading outline and builds XeLaTeX via `latexmk` inside the bubblewrap sandbox. Non-source blocks must show the localized unverified marker (`AI-generated, unverified` / `Do AI tạo, chưa kiểm chứng`); terminal markers appear on the generated output part only while input stays source-verified; `known_empty` output shows "(no output)" while `unknown` output shows a neutral run-for-output line with no output label; tables use one font family with reserved widths; `--`/quote ligatures are escaped and identifier breaks at `_`, `.` or `/` occur only inside narrow table cells (never in prose, between underscores, or before file extensions); input/output labels reserve two following lines; top-level headings are orphan-protected; redundant lesson-file source labels are omitted; unusable diagrams degrade to captioned placeholders. Project-scoped verification lives in `.opencode/skills/studyforge-pdf-quality/` (audit script plus checklist and defect catalogue; see `docs/skills-audit.md`).
- `out/` and `build/` are local artifacts; no generated content is committed. The captured failed C-to-ELF response, error logs, and separate offline-recovered replay artifact live under `tests/fixtures/c_to_elf/`; the captured prompt-v7 live response and inputs live under `tests/fixtures/c_to_elf_v7_live/`; `tests/test_replay.py` validates both fixtures and renders them through the real renderer.

## Documentation

- [CLAUDE.md](CLAUDE.md): product invariants and universal content rules.
- [AGENTS.md](AGENTS.md): development workflow and boundaries.
- [docs/ui.md](docs/ui.md), [docs/ui-design.md](docs/ui-design.md): desktop contract and design system.
- [docs/flow.md](docs/flow.md), [docs/input.md](docs/input.md), [docs/schema.md](docs/schema.md), [docs/render.md](docs/render.md): pipeline contracts.
- [TASKS.md](TASKS.md), [docs/CHECKPOINT.md](docs/CHECKPOINT.md): status and verified evidence.
- [docs/BACKLOG.md](docs/BACKLOG.md): open gaps and deferred work.
- [docs/skills-audit.md](docs/skills-audit.md): installed OpenCode skills audit; project skill at `.opencode/skills/studyforge-pdf-quality/`.

## Limitations and troubleshooting

- Platform target is Fedora KDE Wayland/Linux. Offscreen Qt screenshots and tests verify layout and behavior; physical-desktop native dialogs, OS drag-and-drop and KDE fractional-scaling (125/150%) acceptance must still be checked on a real desktop session. Other platforms are unsupported.
- Live provider access, `opencode auth login` and the configured paid model are required to generate new lessons. Automated tests never call the live provider; no quota timers or automatic retries exist.
- Token/cost statistics and actual model IDs come from OpenCode events when reported; missing fields are shown as `unknown` and never simulated. Live confirmation that deterministic `--title` plus sandbox pinning yields exactly one billable request is still pending an authorized live run.
- Large lessons that exceed the estimated context budget stop before Stage 2 (lesson splitting is not implemented).
- The native sandbox requires Linux; the PDF renderer uses the real XeLaTeX/font/bwrap stack, so missing prerequisites show up in `doctor` or as a clear render failure with the log path.
- `README.md` and status docs are authoritative for this checkout; the historical `prototype/` directory remains an isolated reference and is not imported by production code.
