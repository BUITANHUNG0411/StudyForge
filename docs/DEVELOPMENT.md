# Development

StudyForge is a local desktop tool. `pipeline/` produces a validated
`blocks.json`, a local HTTP/SSE API in `api/` sits over it, and the React +
TypeScript viewer in `ui/` runs in a Tauri v2 shell (`ui/src-tauri/`) with a
run screen, a lesson reader and an interactive isometric scene viewer.

## Setup

Use Python 3.11+ and the packages in `requirements.txt` (`markdown-it-py` and
`Pillow` and `jsonschema`). Use the existing `.venv`; recreate it only when needed:

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
```

Install the OpenCode CLI separately and sign in with `opencode auth login`.
The default adapter and model live in `config.toml` under
`[backend].adapter`/`[backend].model`; a run can override them explicitly with
`--adapter`/`--model` or keyword arguments to `pipeline.run.main`, with no
automatic fallback. The doctor checks Python, the configured adapter on PATH,
login, model configuration and a sample lesson:

```sh
.venv/bin/python -m pipeline.doctor
```

## Local API

The thin standard-library HTTP/SSE API lives in `api/`. It binds only
`127.0.0.1`, requires `Authorization: Bearer <token>` on every request, and
sends no wildcard CORS headers. A browser preflight `OPTIONS` from the one
configured `--allowed-origin` is accepted without the token (browsers do not
send `Authorization` on preflight); every data request still requires it. Start
it from source with `--development` for typed browser-development lesson paths:

```sh
.venv/bin/python -m api --development \
  --input-root /path/to/lessons \
  --allowed-origin http://127.0.0.1:5173
```

It prints one JSON line to stdout, `{"url": "http://127.0.0.1:<port>",
"token": "<random>"}`. `--port 0` (default) picks an ephemeral port; omit
`--token` to generate a fresh random token per launch (or pass one for a
shell); `--input-root` is repeatable (default repository root); `--output-root`
overrides `out/`; `--allowed-origin` takes one exact origin (`http(s)` or the
Tauri viewer origin `tauri://localhost`) and rejects `*`. Without
`--development` the API rejects typed local paths, and `--development` itself
is refused when not running from source.

Outside `--development`, the desktop shell hands picked or dropped lesson paths
to the API through the shell-only endpoint `POST /shell/lesson-path`. The API
requires a separate shell token from `STUDYFORGE_SHELL_TOKEN` (never given to the
viewer) and accepts only registered paths for `POST /runs`; an unregistered path
is rejected with `403 local_paths_disabled`. Request and response shapes are
`shell_path_request` and `shell_path_response` in `contracts/api.v1.schema.json`.
The source-only smoke test may set `STUDYFORGE_TEST_ADAPTER` (only accepted when
running from source) to load a recorded-response adapter instead of real CLIs.

Endpoints (all data requests, including `/health`, require the viewer bearer token; only exact-origin browser preflight `OPTIONS` is exempt; `/shell/lesson-path` requires only the shell bearer token):

- `GET /health`
- `GET /adapters` — registry detection status, models per adapter (all locally known models merged with signed-in-provider models, configured `[backend]` adapter and model listed first) and `signed_in_providers` (provider ids reported by the CLI for signed-in accounts, or `null` when the adapter cannot report it); the viewer defaults to models from signed-in providers, keeps a “Show all models” toggle with search and warns before running a model from a provider the user is not signed in to. The OpenCode adapter reads the documented `opencode --standalone models` command for signed-in providers while `~/.cache/opencode/models.json` remains the full catalog
- `POST /runs` — body `{"schema_version": 1, "path": "...", "adapter": "...", "model": "...", "mode": "summary|full", "parallel_parts": 1|2}` for one Markdown lesson file (folders are rejected); `mode` defaults to `summary`, `parallel_parts` is optional; validates the explicit adapter/model selection before queuing
- `POST /shell/lesson-path` — shell-only body `{"schema_version": 1, "path": "..."}`; validates one Markdown file and registers its canonical path for later `/runs` requests
- `GET /runs`, `GET /runs/<run_id>` — recent runs in creation order, merging this session's runs with persisted run directories scanned from `--output-root` (deterministic `run-<sha256>` ids; terminal statuses only; sanitized warnings/errors; malformed or symlinked dirs skipped; each run carries its `mode`, old persisted runs default `full`)
- `POST /runs/<run_id>/cancel` — cancels a queued run or requests cancellation of the active run
- `POST /runs/<run_id>/retry-failed-parts` — queues a new run for a terminal completed-with-errors run, reusing all successful parts and regenerating only the failed parts (source hash/split plan checked; stored adapter/model/mode reused; normal shell/development path rules apply; returns `run_response`)
- `POST /runs/<run_id>/generate-other` — body `{"schema_version": 1, "mode": "summary|full"}`; queues a new run for the same source in the other mode using the stored adapter/model (requires a terminal validated result; normal path rules apply; returns `run_response`; `409 mode_unavailable` otherwise)
- `DELETE /runs/<run_id>` — permanently deletes one terminal run directory strictly inside `--output-root` (rejects active runs with `409 run_active`; path/symlink/artifact guards; returns `run_delete_response`)
- Live `/events` and `/cancel` apply only to runs in the current API process; persisted runs are readable through `/runs`, `/runs/<id>`, `/result`, assets and delete.
- `GET /runs/<run_id>/events` — SSE stream with stable kinds `queued`, `started`, `stage`, `master_prompt`, `review_round`, `step`, `progress`, `warning`, `done`, `error`, `cancelled`; each `data:` JSON has `schema_version`, `run_id`, `seq`, `kind`, `timestamp` and sanitized measured payload fields; live `progress` events during `generate` carry received output character counts and provider-reported tokens only (never estimates) plus `parts_total`/`parts_done`/`parts_running`/`parts_failed` and `parts` (`part`, `heading`, `level`, `status`, `started_at`, `elapsed_s`, `attempt`, `prompt_chars`, optional `message`); `done` carries `failed_parts` for a completed-with-errors run
- `GET /runs/<run_id>/result` — the validated `blocks.json` document, `mode`, warnings and `failed_parts` (`part`, `heading`, `cause`, `block_id`, optional `attempts`) for completed-with-errors runs
- `GET /runs/<run_id>/assets/<asset_path>` — an embedded diagram asset from the run's staged `assets/` directory (path-checked, image types only, authenticated, `nosniff` and sandboxed CSP)

Run metadata, step/warning events, results and `summary.json` carry
`warning_entries` (`{code, detail?}` classified by `pipeline/notices.py`) and
prompt steps carry `profile_reason_code`; the original `warnings` and
`profile_reason` strings stay for logs and older consumers, while the UI
localizes the stable codes from `ui/src/strings.ts`.

Requests, responses, errors and SSE events are versioned in
`contracts/api.v1.schema.json`. Runs execute in one FIFO background worker, one
at a time, with start requests queued. **Summary mode is the default**: the whole
lesson (all Markdown and referenced code sources plus the asset manifest) is one
fresh request with the v21 Summary master prompt (summary content rules + selected
profile overlay + summary output contract); the request context supplies the
source word count, exact target word range from `[summary]` (`min_word_fraction`
0.15, `max_word_fraction` 0.20), max images (`max_images` 2) and outline. The
Summary validator keeps schema, provenance, source-token, verbatim code/terminal,
language, scene/image safety and source limits, allows AI-written thematic
headings without source heading restoration, does not penalize near-copy wording
and requires at least one valid scene when the lesson describes a process or
structure (rejecting with scene drop reasons for the one retry). Summary mode
uses the synthetic single-part plan (`1 of 1 parts`, `split: false`); lessons
over the existing context budget stop before generation. Validate steps record
`summary_words`, `source_words`, `summary_fraction`, `target_words_min/max`,
`scenes_kept/dropped`, `images_used/dropped`; length outside target warns.
**Full mode** keeps byte-identical prompt/master-prompt and output behavior for
the same inputs: every lesson is split deterministically by
`pipeline/splitting.py` using the `[flow].split_min_chars`/`split_max_chars`
limits, each part is one fresh request with the same master prompt, lesson
title/outline context and only that part's source/assets; up to `parallel_parts`
(UI-selectable 1 or 2, remembered, default 2 from `[flow].max_parallel_generate`)
parts run concurrently. Generation uses one total per-part/request maximum,
`[flow].stage2_part_timeout_s`, reaping the whole process tree on timeout or
cancellation; there is no idle timer because OpenCode's JSON stream can stay
silent until a model step finishes and returns the answer at the end. The
OpenCode adapter also reaps remaining process-group children as soon as the main
`opencode` process exits so no CLI helper lingers after a part finishes. A
request that fails validation or times out is retried once as a fresh request
(validator errors as feedback); if it still fails, its section becomes a clearly
marked placeholder and the run finishes with status `succeeded_with_errors`
(`summary.json` `done_with_errors`), keeping other parts. Security/input/process
failures still stop the run. The progress step shows elapsed time, live received
output counts and `n of m parts` with each part's state and elapsed time from SSE
progress events; the run screen marks completed-with-errors runs, the reader
renders failed-part placeholders, shows the run mode and offers generating the
other mode, and history shows each run's mode. API responses and events never
include run directory, log paths, secrets or tokens. If a run is queued or
running, `/result` returns `409 run_not_ready`.

## Desktop viewer (`ui/`)

Stack: Vite 6, React 19, TypeScript strict, Tailwind CSS v4, shadcn/ui
components (Radix + CVA), Motion, Tauri v2. Tooling versions follow the
approved WebKitGTK spike; no dependency is imported from `spikes/`.

Prerequisites on Fedora: Node 22/npm, Rust/Cargo with `~/.cargo/bin` on `PATH`,
WebKitGTK 4.1, `/usr/bin/WebKitWebDriver` and `~/.local/bin/tauri-driver` for
the Tauri smoke test, plus the repo `.venv`. Playwright's Chromium is reused
from the user cache for the browser tests.

```sh
cd ui
npm ci
npm run generate:types      # contracts/api.v1, blocks.v2, scene.v2 -> src/generated/contracts.ts
npm run typecheck
npm test                    # Vitest unit tests + Playwright Chromium e2e vs Vite dev + fake API
npm run screenshots         # refresh run-screen, reader, scene-step and history screenshots (light/dark)
npx tauri build --debug --no-bundle
npm run test:tauri          # Tauri debug app via tauri-driver/WebKitWebDriver, real API, fake adapter
npm run measure:tauri -- /tmp/scene-tauri.json   # frame pacing while stepping a scene in the debug app
.venv/bin/python -m pip install -r requirements-build.txt   # PyInstaller for installers
cd ui && npm run build:sidecar                     # frozen sidecar -> src-tauri/binaries/
.venv/bin/python packaging/smoke_sidecar.py ui/src-tauri/binaries/studyforge-api-x86_64-unknown-linux-gnu
cd ui && npx tauri build                          # rpm + AppImage in src-tauri/target/release/bundle/
.venv/bin/python packaging/verify_installed.py    # run AppImage via WebDriver + native picker + fake CLI
.venv/bin/python packaging/verify_live.py --only c-to-elf --lesson samples/eval/embedded-c-to-elf/BAI_02_C_TO_ELF.md  # live AppImage/native-picker run (approval needed; per lesson)
.venv/bin/python packaging/measure_long_lesson.py --response tests/fixtures/startup_live_v18/attempt0.raw.txt  # installed long-lesson first render/RSS
```

- **Layout:** `ui/src/tokens.ts` holds the single design-token source (light and
  dark palettes, spacing, radii, motion, fonts) and feeds Tailwind through CSS
  variables; `ui/src/strings.ts` holds Vietnamese and English strings (system
  locale, Vietnamese by default); `ui/src/platform.ts` is the only module that
  knows Tauri IPC or the API connection and loads/saves the per-user interface
  language preference (`system`/`vi`/`en`, `localStorage` key
  `studyforge.locale.v1`); `ui/src/api/` holds the typed API
  client and SSE event reducer; `ui/src/features/run-screen/` is the run screen
  (including recent runs, part progress `n of m parts` with per-part states and
  completed-with-errors done state); `ui/src/reader/` is the lesson reader (TOC
  and active heading tracking, escaped inline Markdown with short inline code
  kept whole and long spans wrapped only at safe points, local syntax
  highlighting, block views, authenticated diagram assets, captioned
  placeholders for rejected scenes and failed-part placeholders with a banner
  action to re-run only failed parts); `ui/src/scene/` holds the isometric scene viewer (pure flat-grid
  layout/routing/projection/silhouette-aware clipping in `layout.ts`/`shapes.ts`,
  token shapes in `EntityShape.tsx`, interactive `SceneViewer.tsx`, generated
  profile-kind parent maps in `src/generated/vocabulary.ts`);
  `ui/src/components/ui/` holds the shadcn/ui primitives. Bundled Noto Sans and
  Noto Sans Mono fonts (SIL OFL, license beside them) render Vietnamese.
- **Types:** `scripts/generate-types.mjs` generates
  `ui/src/generated/contracts.ts` from the versioned contracts; do not hand-edit
  contract types. Re-run `npm run generate:types` after contract changes.
- **Shell:** `ui/src-tauri/` launches the API sidecar in its own process group
  with a random `STUDYFORGE_SHELL_TOKEN` and the exact viewer origin for the
  mode: `http://127.0.0.1:5173` under `tauri dev` (matching `devUrl`) and
  `tauri://localhost` in built apps. Debug/development builds launch
  `.venv/bin/python -m api --port 0` from the source checkout; release packaged
  builds launch the bundled `studyforge-api` executable next to the main
  binary (the Tauri `externalBin` sidecar) with
  `--output-root ~/.local/share/local.studyforge.app/out` (or
  `$XDG_DATA_HOME/local.studyforge.app/out`) and `STUDYFORGE_PACKAGED=1`; they
  do not need a repo checkout or Python. Only the platform module receives the
  API port and viewer token through the `api_context` command. The picker and
  drag-and-drop register the selected Markdown path with `/shell/lesson-path`
  before the viewer can use it; the viewer never exposes typed local paths in
  Tauri mode. The shell saves the last picked/dropped path in
  `recent-lesson.json` under the app data directory and revalidates and
  re-registers only that shell-saved path for the zero-argument
  `recent_lesson` command used by "Open recent lesson" (browser development
  keeps the fallback last typed path in `localStorage`). The sidecar and its process group are stopped on exit and via a
  Linux parent-death signal. External `http(s)` links open through the
  `open_external_url` command (`tauri-plugin-opener`); the strict CSP allows
  `blob:` images for authenticated diagram assets.
- **Everyday use:** the run-history screen reads `GET /runs` (merged live and
  persisted runs), opens validated results in the reader and deletes a terminal
  run only after inline confirmation via `DELETE /runs/<id>` (guards in
  `api/runs.py`); the run screen remembers the chosen CLI/model in
  `localStorage` (`studyforge.selection.v1`) with validation against the
  detected adapters/models, remembers Summary/Full mode (`studyforge.mode.v1`,
  Summary default) and parallel parts 1/2 (`studyforge.parallel.v1`), offers
  "Open recent lesson" through the shell command or browser development
  fallback, and has an explicit "Re-run this lesson" action that keeps the
  registered lesson/adapter/model/mode. The reader shows the run's mode badge and
  offers "Generate full version"/"Generate summary" for the same lesson through
  `POST /runs/<id>/generate-other`; non-source summary headings carry the
  localized AI marker inside their heading. The header
  language setting (system default, Vietnamese, English) is remembered per user;
  internal run ids are hidden from the history and recent-run lists; a model
  from a provider the user is not signed in to shows a warning and requires
  confirmation before the run starts. The reader virtualizes long block lists,
  unloads off-screen scene viewers back to lazy placeholders and releases
  off-screen embedded diagram blobs/images (revoking object URLs; they reload
  when scrolled back), while Tauri sets WebKitGTK's cache model to
  `DocumentViewer` and disables the page cache; measurements and PSS budgets
  live in `tokens.ui.budgets` and are recorded below.
- **Screenshots:** `docs/screenshots/run-screen/` holds every run-screen state
  (`idle`, `no-adapters`, `running`, `done`, `error`, `cancelled`),
  `docs/screenshots/reader/` holds the recorded/ synthetic sample lessons
  (`vi-gpio`, `04-maths-formulas`, `06-long-lab`, `summary`),
  `docs/screenshots/scenes/` holds every step of their three scenes
  (`light|dark-<lesson>-step-N.png`, 20 images), `docs/screenshots/history/`
  holds the history screen and delete confirmation in both themes, all
  captured from the Vite dev server with the fake recorded API;
  `docs/screenshots/installed/` holds six screenshots captured from the built
  AppImage (no-CLI first run, picked lesson, completed run, reader and scene
  steps); `docs/screenshots/live-0.4.0/` holds the approved live Summary
  verification evidence (including BAI_04 reader in both themes);
  `docs/screenshots/live-0.4.0-c-to-elf/` holds the 2026-12-22 c-to-elf
  acceptance run under the new 2-request budget (completed with errors).

### Packaging and installers

The Python sidecar is built with **PyInstaller** (`requirements-build.txt`:
`pyinstaller>=6.22,<7`, build-only; installed in the repo `.venv`). PyInstaller
is the smallest reliable option here: it ships a self-contained one-file
executable from the existing Python environment, handles the bundled
`jsonschema`/`markdown-it-py`/`Pillow` stack and Python 3.15 without a C
compiler on the build host, and adds no runtime dependency. The build script
`ui/scripts/build-sidecar.mjs` bundles `api/`, `pipeline/`, `backends/`,
`config.toml`, `contracts/` and `profiles/` into
`ui/src-tauri/binaries/studyforge-api-<host-triple>` (~35.2 MiB). Set
`STUDYFORGE_PYTHON` to a non-`.venv` interpreter path or command name on
PATH (CI sets it to its setup-python interpreter).
`packaging/sidecar_entry.py` is the frozen entry point. In a frozen sidecar the
resource root is the PyInstaller bundle; the default run output goes to the
user data directory unless `--output-root` or `STUDYFORGE_OUTPUT_ROOT` is set;
`running_from_source()` stays false and `STUDYFORGE_TEST_ADAPTER` is rejected.

Tauri bundles the sidecar through `bundle.externalBin`
(`binaries/studyforge-api`) as `/usr/bin/studyforge-api` in the RPM and
`usr/bin/studyforge-api` inside the AppImage, next to the main executable. The
app version lives once in `ui/src-tauri/Cargo.toml` (`0.4.0`); `tauri.conf.json`
and `ui/package.json` carry no duplicate app version. `bundle.targets` is
`["rpm", "appimage"]`, with icons in `ui/src-tauri/icons/`. `npx tauri build`
runs `npm run build:sidecar && npm run build` first. Build prerequisites on
Fedora include Rust/Tauri CLI, Node 22, `rpmbuild`, `patchelf`, FUSE and the
repo `.venv`; the Tauri AppImage bundler downloads its official `linuxdeploy`
helper tools into the user cache on first build (network needed once).

Measured on the reference ThinkPad X13 Gen 6 (Fedora 45, x86_64, 2026-12-20) for the historical 0.1.0 build (current app version is 0.4.0):

- RPM `StudyForge-0.1.0-1.x86_64.rpm`: 42,058,854 bytes (40.11 MiB) installer;
  installed size 54,053,742 bytes (51.55 MiB); requires system GTK 3 and
  WebKitGTK 4.1 and installs `/usr/bin/studyforge`,
  `/usr/bin/studyforge-api`, desktop entry and icons.
- AppImage `StudyForge_0.1.0_amd64.AppImage`: 144,251,384 bytes (137.57 MiB)
  installer, self-contained (bundles WebKitGTK/GTK libraries); unpacked AppDir
  346,171,011 bytes (330.1 MiB).
- Cold start of the AppImage to a ready run screen, measured from the WebDriver
  session request to the first-run message being rendered over 3 fresh launches:
  1421.5, 1420.1, 1293.1 ms (median 1420.1 ms; earlier passes measured
  1269–1443 ms). This includes WebDriver launch overhead and the AppImage
  runtime mount/extract.
- Peak RSS during the installed flow (sampling starts after the native picker
  closes, covering the fake CLI run → reader → scene steps), sampled every
  100 ms over the app process tree plus sidecar: **625.5 MiB** (main `studyforge` 229.2, AppImage runtime 19.0, WebKit web
  process 268.2, network process 57.5, frozen sidecar parent+worker 2.4+45.0,
  bwrap sandbox helpers 2.6+1.6). The sidecar is ~47 MiB; most memory is WebKitGTK.
- AppImage verification (`packaging/verify_installed.py`): the built AppImage
  was launched with isolated `HOME`/`XDG_DATA_HOME` and a fake `opencode`
  executable returning the recorded vi-gpio response. The native GTK file
  picker chose `samples/vi-gpio/lesson.md`; the app showed `opencode · 9.9.9`,
  the models cache entry and finished with 15 blocks / 1 scene written under the
  isolated user data directory; the shell saved the recent lesson, the app
  showed and reopened it via the shell `recent_lesson` command, the reader
  opened, the embedded diagram loaded, the scene stepped 0→1→2→3 and back with
  buttons/ArrowLeft, one localized AI marker appeared, and after closing the
  session no app or sidecar process remained. A separate no-CLI launch showed the clear first-run message
  “No installed and logged-in AI CLI was found…”. RPM local installation was not
  performed because it requires sudo; the equivalent command on Fedora is
  `sudo dnf install ./StudyForge-<version>-1.x86_64.rpm`.

### Reader memory and first render

Measured on the reference ThinkPad X13 Gen 6 (Fedora 45, historical 0.1.0
`StudyForge_0.1.0_amd64.AppImage`; current version 0.4.0) with the long `BAI_04_STARTUP` fixture
output (`tests/fixtures/startup_live_v18/attempt0.raw.txt`, 188 blocks and 7
scene slots: 2 valid scenes + 5 placeholders under the embedded profile) and a
fake CLI returning that recorded response, using
`packaging/measure_long_lesson.py` (no live provider request). Three fresh
isolated runs per build; first lesson view is the time from clicking **Open
lesson** to the reader's first rendered block plus two animation frames; peak
RSS samples the whole app/WebKit/sidecar process tree every 100 ms while
opening the reader and scrolling through all blocks.

| Build | First lesson view (runs, median) | Initial mounted blocks / scene viewers | Height hint total | Peak RSS (runs, median) |
|---|---|---|---|---|
| before Task 4 (Task 3 main AppImage) | 121, 132, 117 ms — **121 ms** | 188 / 2 | 26,318 px | 686.3, 683.9, 707.6 MiB — **686.3 MiB** |
| after Task 4 | 70, 66, 78 ms — **70 ms** | 12 / 0 (lazy) | 30,521 px | 665.6, 667.5, 666.8 MiB — **666.8 MiB** |

Long reader blocks are now mounted only near the viewport (initial estimate
window, measured heights kept for placeholders, heading/TOC anchors preserved)
and the scene viewer loads when its block approaches the viewport with the
caption, one AI marker and sr-only step captions available immediately. The
initial DOM drops from 188 block subtrees to 12 mounted blocks + 176 pinned
placeholders; first lesson view is 51 ms faster (about −42%) and peak RSS is
19.5 MiB lower. UI budgets live in `tokens.ui.budgets` (`sceneFrameMs: 25.5`,
`firstLessonViewMs: 250`, `readerPeakRssMiB: 800`, and the 0.4.0 PSS budgets
`appIdlePssMiB: 360`, `appRunPssMiB: 440`, `readerPeakPssMiB: 460`,
`opencodePartPssMiB: 600` — measured with the fake CLI at 313.1 idle / 374.3
peak-run / 388.3 reader MiB and the real CLI peaking at 304–324 MiB; see
`docs/screenshots/live-0.4.0/README.md`). Runtime ephemeral processes
(fake CLI, native dialog, cold app launch) still add their own overhead outside
these reader numbers.

## Commands and verification

```sh
.venv/bin/python -m compileall -q pipeline backends api
.venv/bin/python -m unittest tests.test_validation -v
.venv/bin/python -m unittest discover -s tests -v
```

The Python test modules cover backend isolation and usage, pipeline events,
input loading and safety, integration, saved-response revalidation,
recorded-response replay, validation, agent instructions, notices, the local
API, Summary mode (golden reference, validator, one-request pipeline/retry/placeholder/revalidation and API mode switching/retry), packaged default output/source gate and the source-fidelity property tests over every sample lesson; the full suite contains 255 tests
and is hermetic: tests that run the pipeline point OpenCode's models cache at
`tests/fixtures/opencode_models.json` (or patch the adapter) and the doctor
test controls executable detection, so no installed CLI or developer cache is
used. CI runs the suite with empty `HOME`/`XDG_CACHE_HOME`/`XDG_CONFIG_HOME`
directories and no `opencode` on `PATH`; reproduce locally with empty temporary
`HOME`/`XDG_CACHE_HOME`/`XDG_CONFIG_HOME` directories and a `PATH` containing
only the Python interpreter directory plus `/usr/bin:/bin`.
They are offline/mocked-provider and never send live AI requests. UI
verification: 58 Vitest tests (including scene
layout/routing/projection/clipping and polish regressions on the recorded
scenes, long-label fitting and relation-label changes, viewer
state/keyboard stepping, one-marker/no-internal-ID rendering, inline-code line
breaking, reader virtualization estimates, signed-in-provider model filtering,
the “Show all models” toggle and warning state, live progress reduction and
remembered selection/language/mode/parallel storage, AI summary-heading markers,
part progress/completed-with-errors/retry-from-reader), 22 Playwright Chromium e2e tests
against the Vite dev server and fake recorded-response API (run screen live
progress and signed-in model picker, Summary default/mode/parallel persistence
and completed-run mode badge, language setting persistence, reader/scene viewer
over the recorded vi-gpio, 04-maths-formulas and 06-long-lab lessons, summary
reader mode/generate-other, history mode badges, synthetic long-lesson
virtualization, off-screen scene/image unloading/reload and in-flight fetch
abort without blob-URL leaks, run history/open/guarded delete without internal
run IDs, remembered selection and re-run), three cargo unit tests and
one Tauri smoke test
(`npm run test:tauri`) that launches
the debug app through `tauri-driver`/`WebKitWebDriver`, runs a
recorded-response lesson through the real API with the source-only fake
adapter, opens the lesson reader, steps through the GPIO scene with buttons and
arrow keys, and checks the sidecar stops on close. Packaging checks:
`packaging/smoke_sidecar.py` drives the frozen sidecar through the real API
with a fake opencode executable and recorded response (adapters, shell path
registration, run, result, SVG asset, output file, source-only hook rejected);
`packaging/verify_installed.py` runs the built AppImage end to end through the
native picker as recorded above.

### CI and local-only checks

`.github/workflows/ci.yml` (read-only token, no secrets, no publishing or
releases, no live provider requests) runs three jobs: Python tests on 3.11 and
the latest stable Python (`3.x`); UI generated-types freshness, typecheck,
production build, 58 Vitest tests and 22 Playwright Chromium tests; and a Linux
installer build (Ubuntu 22.04, Rust, Python 3.12, PyInstaller, WebKitGTK dev
packages, rpm/patchelf/FUSE) that smoke-tests the frozen sidecar and uploads the
`.rpm` and `.AppImage` as workflow artifacts. **WebKitGTK and Tauri smoke tests
run locally only** on the Fedora reference machine (together with
`docs/screenshots/installed/` verification and frame-pacing measurement); CI
does not run `npm run test:tauri`, `npm run measure:tauri` or
`packaging/verify_installed.py`.

Generating a new lesson sends a live AI request, so run this command only when
a live generation is authorized:

```sh
.venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md
```

The same entry point accepts a folder and processes its lessons serially in
input order. `[flow].max_parallel_generate` is reserved for a future job queue.

Revalidate a saved response without an AI request:

```python
from pathlib import Path
from pipeline.run import revalidate

fixture = Path("tests/fixtures/vi_gpio_v8_live").resolve()
blocks_path = revalidate(
    fixture, Path("out/rechecked"),
    source_path=fixture / "lesson" / "lesson.md",
)
print(blocks_path)
```

This writes a new timestamped run and leaves the original evidence untouched.
Runs with source hashes must match the source; older runs need an existing
source path and receive an unverified-source warning. See `tests/test_revalidate.py`
for fixtures and source-change refusal checks.

## Layout

- `pipeline/`: input loading, deterministic prompt assembly and heading-based lesson splitting (`splitting.py`), validation, parallel part orchestration/merge, cancellation, events and doctor. Keep UI code out.
- `api/`: thin local HTTP/SSE layer (`server.py`), background run queue
  (`runs.py`) and contract validation helpers (`contracts.py`). No UI code.
- `backends/base.py`: shared adapter protocol and context floor.
- `backends/__init__.py`: adapter registry, `detect_adapters()` and explicit
  `select_adapter()` validation for `[backend].adapter`/`.model`.
- `backends/opencode.py`: the OpenCode adapter (the only shipping adapter);
  `detect()`, local-cache `list_models()`, `context_window()` and fresh
  tool-free `run()` sessions with NDJSON events/raw output and no hidden
  provider fallback. Claude Code and Codex CLI feasibility findings are in
  `docs/adapters.md`.
- `profiles/`: subject profiles (`embedded.md`, `coding.md`, `general.md`), scene vocabulary maps (`*.scenes.v1.json`) and rule data (`*.rules.v1.json`); `stages.select_profile` picks embedded on embedded toolchain commands or two low-level signal categories, then coding on code fences, shell commands or source files, otherwise general.
- `contracts/api.v1.schema.json`: versioned local API requests, responses and events.
- `ui/`: Vite + React + TypeScript (strict) + Tailwind + shadcn/ui + Motion run
  screen and lesson reader, generated contract types, bundled Vietnamese-capable
  fonts, unit/e2e tests, fake recorded-response API, and screenshot/Tauri smoke
  scripts.
- `ui/src-tauri/`: Tauri v2 shell, CSP, capabilities, API sidecar lifecycle,
  rpm/AppImage bundle configuration and icons, plus shell-mediated
  picker/drag-drop path registration and external-link opening.
- `requirements-build.txt`: build-only Python tooling (PyInstaller).
- `docs/screenshots/run-screen/`: committed run-screen state screenshots (both
  themes); `docs/screenshots/reader/`: lesson reader screenshots for the three
  recorded samples (both themes); `docs/screenshots/installed/`: AppImage
  verification screenshots.
- `packaging/`: frozen sidecar entry point, offline sidecar smoke test and
  local installed-AppImage verification script.
- `samples/`: sample lesson and golden block list.
- `tests/fixtures/`: committed recorded responses and lesson inputs.
- `docs/`: contracts, engineering rules, decisions and current status.

## Runtime and artifacts

Stage 1 assembles the versioned master prompt deterministically from fixed
layers, including the universal content rules in `profiles/universal.md`.
The leak check prevents lesson content from entering that prompt. Stage 2
uses the configured model in a fresh, tool-free OpenCode session. The default
is one generation request with no automatic retries or model fallback.
Correction rounds require an explicit request through `[flow].review_rounds`.

The shared `stages.validate_response` gate enforces schema, provenance, source
heading order, language fidelity, verbatim code and terminal-input integrity.
It preserves terminal output states, filters invalid summaries, restores
whitespace-only code drift from the source, appends missing source references
and records advisory warnings. Contracts in `contracts/` derive structural validation;
scene checks enforce source-exact values, references, entity provenance and lifecycle; plain-text checks accept source-grounded double-underscore technical identifiers (with inner separators/digits or literal fenced/inline/indented/non-Markdown code context) while rejecting Markdown/HTML markup including emphasis present in raw lesson prose. Input loading retains unsafe-SVG rejection.
Prompt v20 keeps the v18 four-layer consolidation and v17 scene contract semantics (scene v2 carries provenance on entities only; legacy v1 scenes are accepted with other provenance fields ignored) and fixes the scene vocabulary contract to list profile kinds as bare `kind` values with separate viewer-only `kind -> parent` metadata, so models write only the kind name instead of copying a `kind:parent` pair.
Saved legacy diagrams normalize to reference placeholders with warnings through
the shared validation gate; raw schema validation accepts only current kinds.

A successful run writes `out/<lesson-dir>/<timestamp>/blocks.json` using
`{"schema_version": 2, "blocks": [...], "scenes": [...]}` (scenes omitted when absent), preserving content and order while restoring missing source ancestor headings. Runs also keep
`meta.json`, `summary.json`, `assets/` and `logs/run.log`; generation keeps the
master prompt, raw response and provider evidence. Failed validation retains
diagnostics without writing a successful block list.

`pipeline.run.main` returns the block-list path (or ordered paths for a folder).
Callbacks receive synchronous `stage`, `master_prompt`, `review_round`, `step`,
`progress`, `warning`, `error` and `done` events; `done` carries `blocks_path`.
`progress` carries only live measured generate counts (received output
characters and provider-reported tokens when reported). The four steps are
`read`, `prompt`, `generate` and `validate`. Finalized step events and
reported usage are persisted in `summary.json`, including partial summaries
for failed or cancelled runs. Unreported usage remains unknown.

## Limits and documentation

The local loader uses Linux no-follow file access. Public-repository fetching,
large-lesson splitting, caching and further subject profiles beyond
`embedded`/`coding`/`general` remain future work; local RPM installation was not run here
because it needs sudo, and the AppImage was run instead. Scene viewer keyboard
stepping applies while the scene or one of its controls has focus; the viewer
scales with the reader column. Lessons exceeding the estimated context budget
stop before generation. Development/debug builds use the repo `.venv` Python;
release packaged builds use the bundled sidecar; browser development without
Tauri requires `--development` on the API for typed paths.

### Scene viewer performance (reference machine)

Measured on this ThinkPad X13 Gen 6 (Fedora 45, KDE Plasma Wayland, WebKitGTK
2.54.3) with the debug Tauri build (`npx tauri build --debug --no-bundle`) via
`npm run measure:tauri`. Three fresh app launches opened the recorded vi-gpio
lesson and stepped its 4-step scene forward/back over ~4.15 s per run (10 step
transitions, 293–294 recorded rAF frames/run in the final pass). Results:
**median frame interval 16 ms, p95 18 ms, max 19–20 ms, and 0 frames over
25.5 ms in every run** (earlier passes varied 291–302 frames and max 19–22 ms).
The spike's Tauri measurement in `spikes/webkitgtk/REPORT.md` (release-style
build, three scenes stepped end to end) reported median 17 ms, p95 17–18 ms,
2–4 frames over 25.5 ms per 240–241 frames and max 35–45 ms, so the product
viewer's frame pacing is at least as smooth on the same machine. In the
product measurement the idle 30-frame rAF median sampled 10 ms (100 Hz), so a
1.5×idle threshold misclassified steady 16–18 ms frames; comparison therefore
uses the 25.5 ms (1.5×17 ms) threshold. Reader memory and first-render time
were re-measured on the installed AppImage in Task 4 (see "Reader memory and
first render" above): before/after numbers and budgets live there and in
`tokens.ui.budgets`; the spike's ~453 MiB peak RSS and 104 ms first render are
historical reference figures.

- [AGENTS.md](../AGENTS.md): single coding-agent entry point (product invariants, commands, layout, rule map).
- [profiles/universal.md](../profiles/universal.md): runtime universal content rules parsed into the master prompt.
- [profiles.md](profiles.md): guide for adding a subject type under `profiles/`.
- [CLAUDE.md](../CLAUDE.md): short pointer to `AGENTS.md` for Claude Code users.
- [flow.md](flow.md), [input.md](input.md), [schema.md](schema.md): pipeline contracts.
- [decisions.md](decisions.md): product decisions.
- [TASKS.md](../TASKS.md), [CHECKPOINT.md](CHECKPOINT.md): current status.
- [BACKLOG.md](BACKLOG.md): deferred work and historical notes.

## Contract dependency

`jsonschema>=4.18,<5` executes the versioned draft-2020-12 contracts instead of
a second handwritten structural validator. On this Fedora host,
`dnf repoquery --latest-limit 1 --qf '%{name} %{version}-%{release}' python3-jsonschema`
reported `4.26.0-10.fc45`; `rpm -q python3-jsonschema` found no installed package.
The existing system-site-packages venv initially could not import it. Installed
4.26.0 in that venv; the requirement range also accepts Fedora's offered version.
Reproduce with `.venv/bin/python -m pip install -r requirements.txt`, then
`.venv/bin/python -m unittest tests.test_contracts -v`. That checks the bundled
schemas, version handling and local-only resolution.
