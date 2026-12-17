# StudyForge checkpoint — 18 December 2026

## PDF Design System V3 — Minimal Engineering Handbook (base 3c4c412)

### Root causes fixed

- V2 inferred heading levels from numbered-title regexes; 9 parent source headings
  were absent from the captured block list and hierarchy/grouping was wrong
  (e.g. top-level TOC entries started at `1.1`). Blocks now support optional
  exact source `title` + `level` (1–6) and a `heading` block for parent headings
  with no directly owned body; the pipeline derives a deterministic source
  outline and the renderer uses it for level lookup without inventing omitted
  headings. Prompt version bumped to **4**.
- V2's dark navy/amber filled `tcolorbox` title bars, repeated heavy amber
  generated-output boxes, separate input/output boxes, duplicate table headers
  from `needspace` before `longtable`, and orphaned/wrapped labels were replaced
  in V3: Slate/Blue/Teal palette from `config.toml`, minimal typographic cover,
  thin borders/off-white surfaces, one coherent terminal component per block
  with internal command/output labels and compact amber unverified marker,
  accepting-ready `.txt` artifacts preserved byte-identically.
- `pipeline.doctor` now checks the actual LaTeX renderer package set via
  `kpsewhich` plus the expanded trial compile; packaging/README prerequisites
  were updated and the unused `needspace` dependency removed.
- Short code/terminal boxes are non-breaking; long boxes continue with localized
  titles. Tables use adaptive light-header `longtable`s with repeated headers,
  alternating rows and wrapped long URLs; all 45 pages were rendered and
  visually inspected (contact sheet + full-resolution pages).

### Prompt and rules updates

- `pipeline/stages.py`: `TEACHING_PREAMBLE` now frames a technical teacher
  (progression, concept-before-complex-steps, grouped command/output/explanation,
  observation guidance, concise paragraphs, adaptive comparisons/tables/diagrams,
  preserve facts/code/heading hierarchy, no arbitrary expansion, keep source vs
  supplementary channels distinct, never fabricate terminal results). Added
  deterministic `source_outline()` used by `pipeline/run.py` and replay.
- `pipeline/schema.py`: added `heading` block type and optional any-block
  `title`/`level` validation (`PROMPT_VERSION = "4"`), strict literal JSON
  contract retained. Updated `CLAUDE.md`, `profiles/coding.md`, `docs/schema.md`,
  `docs/flow.md` (contract/source outline), `docs/render.md` and
  `docs/rules/pdf-design.md` (V3 Minimal Engineering Handbook rules, mandatory
  native-vision review workflow; model metadata confirms image input and
  `opencode run --file`).

### Offline replay evidence (no live provider)

- Source: preserved recovered C-to-ELF response (`tests/fixtures/c_to_elf/attempt0.recovered.raw.txt`);
  176 blocks, 0 validator errors, 0 heading-order errors, 35 non-source blocks all
  badged, 0 renderer warnings.
- Output: `out/replay-c-to-elf-v3/lesson.pdf` — 45 pages, 406,631 bytes, 176
  manifest entries, 60 unique PDF bookmarks, 60 internal links, 9 unique external
  links, 35 `AI-generated, unverified` markers, 4 localized continuation labels,
  `→` glyphs preserved, 0 LaTeX errors/overfull/missing characters. Earlier
  `out/replay-c-to-elf/lesson.pdf` and `out/replay-c-to-elf-v2/lesson.pdf`
  preserved unchanged.
- Screenshots: `docs/screenshots/pdf-v3/` — V2 before images (`before-*-v2.png`),
  V3 after images (`after-01-cover.png`, `after-02-toc.png`,
  `after-04-body.png`, `after-10-code-continuation.png`, `after-27-table.png`,
  `after-29-diagram.png`, `after-45-references.png`) and `contact-all.png` for
  all 45 pages.

### Verification commands/results

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q`
  → **80 tests passed** (includes new heading schema/outline/prompt tests,
  missing-render-package doctor test, replay heading-aware real render checks).
- `.venv/bin/python -m compileall -q pipeline backends render desktop`: passed.
- `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml`: clean.
- `.venv/bin/python -m pipeline.doctor`: 20/20 checks OK (includes
  `LaTeX renderer packages`).

### Remaining limitations

- Deterministic prompt/rules changes are not proof of improved live teaching
  quality; that requires a separately authorized live generation and review.
- Visual verification used offscreen/local PDF rendering; physical-desktop
  dialog/drop/scaling checks remain unverified.
- Captured V2 blocks predate `heading`/`level`, so omitted parent headings remain
  omitted (never fabricated); newly generated lessons should emit them.
- No live provider request, automatic retry, fallback model or delegated AI
  reviewer ran during this phase.

## PDF Design System V2 — 18 December 2026 (base 4d19335)

### Rules and visual system

- Added `docs/rules/pdf-design.md` (Modern Technical Textbook V2): central palette
  in `config.toml` `[render.colors]` (Academic Navy, Technical Blue, Concept
  Teal, Amber, Error Red, Slate, Light Background), typography from `[fonts]`,
  role mapping, cover/TOC/bookmark rules, tables/code/terminal/diagram/notes,
  pagination, localization and desktop reader rules. Updated `docs/render.md`
  (design-system section; safe local highlighting instead of “no highlighting”),
  `docs/ui.md` and `README.md`.
- LaTeX output now includes: academic cover from actual lesson metadata with no
  duplicated body title; detailed clickable two/three-level TOC with 60 unique
  PDF bookmarks and 60 internal links; navy running headers with current heading
  and page numbers; symbol fallback for arrows; anchored raggedbottom layout,
  orphan/widow control and `needspace`.
- Adaptive `longtable` tables with navy repeating headers, white header text,
  alternating light rows and full cell boundaries; long identifiers/URLs wrap
  without overflow. Code blocks use local Python token highlighting through
  fvextra `.hl` escape files inside breakable `tcolorbox` headers (language +
  source file, continuation `(tiếp theo)` labels), preserving byte-identical
  `.txt` source artifacts and whitespace; no shell escape, Pygments or eval.
  Terminal input/output are distinct navy/teal boxes with labels as titles and
  amber generated-output provenance; diagrams are `figure[H]` with captions,
  `0.92\linewidth`/`40%` height scaling and placeholders that never fail the
  build; notes/supplementary blocks use restrained teal/amber concept boxes.
- Additional defects found and fixed during review: missing `→` glyph in Noto
  Serif (font fallback added), duplicated cover/body title, TOC/bookmark
  duplicates (removed redundant `\pdfbookmark`), header duplicate/omission on
  first body page, 24 repeated overfull hbox warnings from tables/inline code
  (reduced to 0), fixed-size table headers crowded on page 39, and raw URL
  overflow on the reference table.

### Desktop reader refinements

- `SideRail.qml`: compact non-overlapping Model & usage rows; unavailable
  metrics show neutral `—`; pipeline vs auxiliary request rows distinguished;
  complete identifier accessible via tooltip, accessible text and click-to-copy
  (`Controller.copyText`).
- `Main.qml` + `QtPdf PdfBookmarkModel`: collapsible outline panel (`Ctrl+Shift+O`
  or Outline button) populated from PDF bookmarks with indentation and click
  navigation; “Open PDF…” picker calls `Controller.openLocalPdf` (local PDF only,
  no backend invocation, remote/non-PDF rejected); `Open PDF`/`Open output
  folder` allowed for explicitly chosen local PDF and validated run outputs.
- `StudyForge.qmltypes` updated; `qmllint -I desktop/qml
  desktop/qml/StudyForge/Main.qml` clean.

### Offline verification

- Offline replay used the preserved recovered C-to-ELF response and fixture
  under `tests/fixtures/c_to_elf/` with real validators and renderer; zero live
  provider requests. Output: `out/replay-c-to-elf-v2/lesson.pdf` (41 pages,
  409,718 bytes, 176 manifest entries, 35 badged non-source blocks, no renderer
  warnings, 0 LaTeX errors, 0 overfull hboxes, 0 missing characters; 60 unique
  bookmarks, 60 internal links, 9 unique external links). Original
  `out/replay-c-to-elf/lesson.pdf` preserved unchanged.
- Visual review: all 41 pages rendered to PNG/contact sheets and inspected;
  representative pages reviewed at readable resolution. Before/after evidence
  stored in `docs/screenshots/pdf-v2/` (cover, TOC, body, code continuation,
  table/diagram, references vs original title/table/URL defects).
- Focused offline tests cover prompt/replay validation, original malformed
  response rejection (exact parse error), recovered artifact validation and real
  render (bookmarks, internal/external URLs, cover/TOC, continuation labels,
  provenance markers, byte-identical code artifacts, no warnings), renderer
  highlighting/escaping/containment, desktop local-PDF open without backend and
  QML outline loading. Full suite result recorded below after the final run.

### Verification commands/results (this phase)

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q`
  → **76 tests passed** (includes focused replay validation + real C-to-ELF
  render checks, desktop recorded-provider render/outline test, local-PDF open
  without backend, highlighting/escaping/containment, and all prior regression
  tests).
- `compileall pipeline backends render desktop`, `qmllint -I desktop/qml
  desktop/qml/StudyForge/Main.qml`, LaTeX log checks: passed; zero
  errors/overfull/missing. Production QSettings hash unchanged by the suite.

### Remaining limitations

- Physical Fedora KDE Wayland desktop checks (native file dialog interaction,
  fractional scaling, physical drop) remain unverified.
- Outline panel relies on PDFs containing bookmarks; PDFs without bookmarks show
  the explicit “No bookmarks in this PDF.” empty state.
- No live AI provider request was made for this phase.


Base for the production hotfix was `095a474` on `main` (previous delivery
`afc6eb9`/`095a474`, baseline `c62fd5f`). The pre-existing unstaged `AGENTS.md`
documentation change was preserved. No live StudyForge inference, automatic
retries, external providers or review sessions ran during this hotfix; all
verification was offline/recorded with the real TeX/font/bwrap/Qt stack.

## Production hotfix (base 095a474)

### 1. Auxiliary AI request elimination

- `backends/opencode.py` now invokes OpenCode with a deterministic
  `--title "StudyForge lesson"` (verified against OpenCode v2.5.1 `run --help`)
  and writes `small_model = <configured model>` into the per-run sandbox
  `opencode.json`, pinning the OpenCode title utility to the exact configured
  DeepSeek model. The tool-free `studyforge` agent and deny permissions are
  unchanged. No global OpenCode development config was touched.
- v2.5.1 config transformation was verified offline with `opencode debug config`:
  `small_model` merges into `agents.title.model`; no unsupported keys were added.
- The adapter reports `requested_model`, event-reported `actual_model`/provider,
  `models_seen`, token/cost usage, `usage_reported`, `cost_reported`,
  `auxiliary_requests = None` (unknown), session id and elapsed time. Unreported
  values stay `None`/unknown.
- Live proof that exactly one billable provider request occurs remains pending an
  authorized live run; no such claim is made.

### 2. Strict structured output and offline recovery

- `pipeline/schema.py` `SCHEMA_TEXT` now requires strict literal JSON, explicitly
  forbids JavaScript expressions, `.map()`, functions, comments, executable code
  and trailing commas, and includes a concise valid table block example.
  `pipeline/stages.py` `PROMPT_VERSION = "3"`.
- `parse_blocks` remains strict `json.loads`; no eval/JavaScript execution or
  malformed-output acceptance was added. All existing provenance, verbatim code,
  terminal, language, asset and heading validators remain in force.
- Preserved captured response and error logs under `tests/fixtures/c_to_elf/`:
  `attempt0.raw.txt` (SHA-256
  `48d75edbf020a949e540387ffa955853017f33ef322d5f3408b6e603a06cba74`),
  `last_errors.txt` (`2e9036c563ddf1ad013f3bd918f445933c45482ed218090c31c3e4b260732c60`),
  `logs/run.log` (`3447f5c77a5be4b9a43cb707b130539dfc019cb8e49fc84c9c4f56c3e1313826`,
  unchanged from `/tmp/tmppa9xxdlr/...`), plus lesson source/assets for replay.
- Separate offline recovery artifact `attempt0.recovered.raw.txt` converts only
  block `b058`'s unambiguous literal pipe-delimited table rows into a JSON array
  of arrays using `json.JSONDecoder.raw_decode` (no eval). Replay results:
  176 blocks, 0 validator errors, 0 heading-order errors, 42-page PDF with 176
  manifest entries, 35 badged non-source blocks, no renderer warnings:
  `out/replay-c-to-elf/lesson.pdf`.

### 3. Production settings contamination

- Root cause: `QSettings("StudyForge","StudyForge")` resolves NativeFormat under
  `$XDG_CONFIG_HOME/StudyForge/StudyForge.conf`; the previous
  `setDefaultFormat`/`setPath(IniFormat)` did not isolate it, so QML-created test
  and screenshot controllers wrote temporary `/tmp/.../out` paths into production
  config (`outputRoot=/tmp/tmppa9xxdlr/out`).
- `tests/test_desktop.py` and `desktop/capture.py` now set temporary
  `XDG_CONFIG_HOME`, `XDG_DATA_HOME` and `XDG_CACHE_HOME` before Qt/QSettings
  initialization. New regression test proves default QSettings resolves inside
  the test XDG tree and that theme/output-root writes leave production config
  byte-for-byte unchanged.
- Production `~/.config/StudyForge/StudyForge.conf` backed up to
  `StudyForge.conf.bak-20261217` and repaired to the documented default
  `outputRoot=/home/thinkpadx13gen6/.local/share/StudyForge/out`; directory
  created without touching existing PDFs or the failed-run artifacts. New test
  verifies history discovery within the configured persistent output root;
  production config hash was unchanged by the full test suite.

### 4. Usage and error reporting

- `pipeline/run.py` writes partial `summary.json` for failed and cancelled runs
  with status/stage, requested/actual model, pipeline requests (`pipeline_requests`
  and legacy `ai_requests`), auxiliary requests unknown distinction, context
  window, correction/fix rounds, tokens (input/output/reasoning/cache), reported
  cost, elapsed time, warnings, validation errors and manifest; error events carry
  concrete `validation_errors` and partial `summary`.
- `desktop/controller.py` and QML SideRail display requested/actual model,
  pipeline vs auxiliary request counts, input/output/reasoning tokens, elapsed
  time, correction rounds and reported cost for success, failure and reopened
  history; concrete validation errors are shown in the failure overlay.
- Unreported usage fields are explicitly shown as `unknown`/missing, never
  simulated or defaulted to a fake zero.

### Verification this hotfix

- Focused: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest tests.test_backend
  tests.test_validation tests.test_replay tests.test_integration tests.test_desktop -q`
  — 58 tests passed.
- Full offline suite (run once before commit):
  `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q`
  — **74 tests passed** (includes real Qt engine/worker, recorded-provider real
  renderer/QtPdf, replay fixture real renderer).
- `compileall` over `pipeline backends render desktop`: passed.
- `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml`: clean.
- `pipeline.doctor`: 19/19 checks OK.
- Production config hash before/after full suite:
  `5cdced8a57fb27703c1ae614a0c3006820372c40b1b224226311800ae4109c02`.

## Remaining acceptance / limitations

- Physical Fedora KDE Wayland desktop interactions (native dialogs, OS drag/drop,
  launcher, fractional scaling) remain unverified on physical hardware.
- Authorized live OpenCode run is still required to confirm deterministic
  `--title` + sandbox title-model pinning produces exactly one billable request
  and to observe actual event-reported usage fields in production.
- RPM/local packaging artifacts from the previous delivery remain in
  `build/rpm/` and `packaging/`; the hotfix did not rebuild the RPM. System-wide
  RPM installation remains unverified (no root).
- Same-model review is not independent model verification; no review session was
  run in this hotfix per instructions.

## Run

```sh
.venv/bin/python -m pipeline.doctor
.venv/bin/python -m desktop
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md
PYTHON=.venv/bin/python packaging/install-local.sh
```
