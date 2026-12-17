# StudyForge checkpoint — 17 December 2026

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
