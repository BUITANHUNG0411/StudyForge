# StudyForge checkpoint — 17 December 2026

Baseline recovered at `main` = `c62fd5f` (ahead of origin by 16 commits; pre-existing
unstaged `AGENTS.md` documentation change preserved). Work in this session used
OpenCode v2.5.1 with `opencode-go/deepseek-v4.1-flash` only. No live AI inference
was issued by tests, screenshots or packaging. Claude/Codex were not invoked.

## Delivered in this session

### Production frontend foundation (Phase 1)

- `desktop/controller.py`: typed Python/QML boundary registered with `@QmlElement`
  in module `StudyForge`; QML types checked with `qmllint` via a static
  `StudyForge.qmltypes` description. Explicit `Lifecycle` enum:
  `Idle, Doctor, Stage1, Stage2, Render, Done, Failed, Cancelled`.
- One `QThread` worker runs `doctor.checks()` then `pipeline.run.main` off the GUI
  thread; events reach the controller only via queued Qt signals, emit in order,
  and produce one terminal outcome. Cancellation uses `pipeline.cancellation`.
- QML components one per file under `desktop/qml/StudyForge/`: `Theme` singleton
  (semantic light/dark tokens from `docs/ui-design.md`), `AppButton`, `IconButton`,
  `StatusChip`, `Panel`, `TextField`, `SideRail`, `Main`. No raw colors/padding/
  font names in component files. The isolated `prototype/` remains untouched.
- `desktop/__main__.py` sets `PassThrough` high-DPI rounding, loads the QML module;
  `desktop/assets/studyforge.svg` is a scalable app icon.

### Generation workspace (Phase 2)

- Native `FileDialog`/`FolderDialog`, typed path field, single-URL drag-and-drop.
- Doctor preflight rows shown as diagnostics; required failure stops before AI.
- Stage strip with indeterminate busy indicator (no fake percentages), cooperative
  Cancel and close-while-busy (cancel, wait for cleanup, then close).
- Collapsible read-only master prompt inspector with real text scrolling,
  selectable text, Unicode clipboard copy, retained on later failure and cleared
  at the start of each new Run.
- Structured errors distinguish input, doctor, generation, validation, render and
  cancelled states, showing first cause, log path and user-initiated
  `Retry (new request)`; no automatic retry/fallback.
- Actual run metadata from `summary.json`: model, AI request count, context
  window, fix rounds; unavailable token/cost figures are omitted rather than faked.

### PDF reading and document management (Phase 3)

- QtPdf reading workspace with page navigation, zoom, fit-width and resize refit;
  toolbar placed below the reader to avoid overlap/clipping.
- **Open PDF** and **Open output folder** launch only validated local files inside
  the current output root.
- Document history scanned in a background thread from the output root (lesson/
  timestamp directories with `lesson.pdf`, `meta.json`, `summary.json`); clicking a
  row reopens it. Minimal persistent `QSettings` for theme and output root.
- Clear empty, loading, working, cancelled, success, PDF-load-error and failure
  states. Desktop default output root is `$XDG_DATA_HOME/StudyForge/out` (writable
  for installed use); CLI default remains `out/`.

### Visual quality and performance (Phase 4)

- Inspected actual offscreen screenshots in light/dark at 1180×760 and 820×680
  wide/narrow layouts. Fixed prompt inspector blank rendering (replaced broken
  ScrollView/TextArea nesting with Flickable + TextEdit), reader toolbar overlap,
  model elision and added focus borders.
- `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml` passes with no warnings.
  (Linting the singleton `Theme.qml` alone reports Qt's false-positive module
  singleton warning; module import through `Main.qml` is clean.)
- Keyboard shortcuts exercised in Qt tests: `Ctrl+Enter`, `Esc`, `Ctrl+D`, `Ctrl+P`,
  `Ctrl+=`/`Ctrl+-`, history delegate click, page navigation.
- No measured performance defect found; no profiler session was needed.

### Final acceptance and Fedora release (Phase 5)

- Offline test suite: 64 tests pass (`QT_QPA_PLATFORM=offscreen .venv/bin/python -m
  unittest discover -s tests -q`), including real QML engine, recorded-provider
  real renderer + QtPdf reader, corrupt PDF error, history/settings persistence,
  cancellation and close-while-busy.
- `compileall` over `pipeline backends render desktop` passed; `pipeline.doctor`
  19/19 checks OK.
- Local install verified into `/tmp/opencode/sf-install` with
  `PYTHON=.venv/bin/python packaging/install-local.sh`: desktop entry validated,
  SVG icon converted by `rsvg-convert`, launcher ran offscreen event loop with no
  errors (timeout 124 = running), uninstall removed installed files.
- RPM built: `build/rpm/RPMS/noarch/studyforge-0.1.0-1.fc45.noarch.rpm` and SRPM;
  `rpm -qpl`/extraction verified files and `desktop-file-validate` passed on the
  packaged entry.
- Screenshots: `docs/screenshots/desktop/01-light-empty.png` through
  `08-dark-failed.png` (light/dark reading, narrow dark, light prompt inspector,
  settings, progress, failure).
- Fresh review: an OpenCode v2.5.1 `opencode run --model
  opencode-go/deepseek-v4.1-flash --agent reviewer --archived` read-only review
  session was launched against an isolated copy of the changed tree. It completed
  33 read/grep tool calls but produced no final findings before the 180 s timeout,
  and a resume attempt produced no text before timeout. It was therefore not
  treated as a completed review; a separate in-session self-review was performed
  instead (findings fixed: prompt text rendering, toolbar overlap, focus border,
  model elision, docs claims). Same-model review is not independent verification.

## Acceptance limitations (unverified)

- Physical Fedora KDE Wayland desktop was not available: real OS file/folder
  dialogs, OS drag-and-drop, tray/menu launcher behavior and fractional scaling
  (125/150%) remain unverified on physical hardware. Offscreen screenshots prove
  layout only.
- RPM was built and inspected/extracted but not installed system-wide (requires
  root); system `python3` on this host lacks `markdown_it`/`Pillow`, so local
  launcher verification used the checkout `.venv` interpreter. A fresh Fedora
  install must ensure those Python packages and PySide6 are available to the
  launcher interpreter.
- No live AI provider request was made during this session (policy: recorded/
  mocked responses only). Existing adapter live-acceptance history remains as
  recorded in TASKS.md; new generation still requires authenticated OpenCode.
- Physical close-stage permutations, all converter fallbacks and exhaustive
  provider error permutations remain unverified beyond the offline tests.
- Same-model read-only review is not independent model verification.

## Run

```sh
.venv/bin/python -m pipeline.doctor
.venv/bin/python -m desktop
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python desktop/capture.py
PYTHON=.venv/bin/python packaging/install-local.sh
packaging/build_rpm.sh
```
