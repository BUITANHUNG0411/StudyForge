# StudyForge checkpoint

## Current state

- Headless backend writes v2 `blocks.json`; prompt v18 remains on main with scene contract v2, deterministic constant-field fills, general profile and deterministic profile selection; Python offline suite is 187 tests. Prompt v19 is preserved on branch `prompt-v19-candidate` (`ca041c3` above main `8129b0c`); future v19 comparison needs same-session v18 vs candidate runs, at least 4 per lesson, judged by rates (BACKLOG).
- Desktop UI exists in `ui/`: Vite 6 + React 19 + TypeScript strict + Tailwind v4 + shadcn/ui + Motion run screen, lesson reader and interactive isometric scene viewer in a Tauri v2 shell (`ui/src-tauri/`). Contract types and profile scene-vocabulary parents are generated from `contracts/` and `profiles/*.scenes.v1.json` by `ui/scripts/generate-types.mjs`; tokens live in `ui/src/tokens.ts`; vi/en strings follow system locale (Vietnamese default); Noto fonts are bundled. `docs/profiles.md` is the guide for adding subject profiles.
- Debug/development builds launch repo `.venv` Python `-m api`; release packaged builds launch the bundled PyInstaller `studyforge-api` next to the main binary with user-data output root and `STUDYFORGE_PACKAGED=1`, needing no repo checkout or Python. Shell uses random viewer/shell tokens, shell-only `POST /shell/lesson-path`, validated `open_external_url`, sidecar process-group shutdown and local-only Tauri smoke.
- Run screen, reader and isometric scene viewer complete (TOC, all block types, safe inline Markdown/inline-code wrapping, syntax highlighting, terminal states, lazy authenticated diagram assets, scene steps with one AI marker/labels/arrow clipping/keyboard/text alternative/reduced motion, responsive SVG). Screenshots: 12 run-screen + 6 reader + 20 scene-step (`docs/screenshots/scenes/`) + 6 installed AppImage (`docs/screenshots/installed/`).
- Packaging/CI: `ui/scripts/build-sidecar.mjs` + `requirements-build.txt` freeze `api/`, `pipeline/`, `backends/`, `config.toml`, `contracts/`, `profiles/` into `studyforge-api` (~35.2 MiB); Tauri `externalBin` bundles it in rpm + AppImage with version 0.1.0 only in `ui/src-tauri/Cargo.toml`; README documents Fedora rpm/AppImage, required signed-in OpenCode CLI and MIT license; `.github/workflows/ci.yml` runs Python 3.11/latest stable tests, UI typecheck/Vitest/Playwright Chromium, and Linux installer build/artifact upload; WebKitGTK/Tauri smoke stay local-only. `requirements-build.txt` adds PyInstaller (build-only); `packaging/smoke_sidecar.py` and `verify_installed.py` verify frozen sidecar and installed AppImage.

## Last verified commit and result

- `8dffdb2` (implementation `a15ab5a`; profiles/docs guide included) — independent T2 review PASS round 2 (round 1 FAIL: CI `STUDYFORGE_PYTHON=python` treated as path, fixed in `8dffdb2`): compileall, Python 187 tests, generated types/vocabulary byte-identical, UI typecheck/build, Vitest 38, Playwright Chromium 12, cargo test 2, Tauri debug build + smoke 1, frozen sidecar smoke (15 blocks/1 scene, SVG asset, rejects source-only hooks), rpm 42,048,787 bytes/installed 54,053,742, AppImage 144,226,808 bytes/unpacked 346,147,300; installed AppImage native-picker+fake-opencode recorded flow 15 blocks/1 scene, reader+scene stepped, sidecar stopped, 6 installed screenshots, cold-start median 1441.4 ms (3 runs), peak RSS 627.7 MiB; no live provider requests.
- `3e07f3a` (implementation `85454c4`) — independent T2 review PASS round 2: scene viewer, silhouette-union arrow clipping, 38 Vitest, 12 Playwright, Tauri smoke + frame pacing 16 ms median/18 ms p95/0 frames >25.5 ms.
- `f5f390d` (implementation `b5a2cdc`) — independent T2 review PASS round 2: reader screen, diagram assets, API notice fields.
- `77881ce` (implementation `8292100`) — independent T2 review PASS round 2: Tauri shell/run screen baseline.
- Prior: `ca041c3` v19 candidate branch (main v18), prompt v18 `116d257`, scene/profile `e51f18b`, API `cf0d5ab`, agent instructions `b61ca88`, adapters `80db4fb`.

## Open blockers

- No implementation blockers. Follow-ups: first hosted GitHub Actions run (Ubuntu build deps/AppImage helper download unexecuted locally), Fedora WebKit CI path, viewer memory/first-render budgets and scene polish items in BACKLOG; prompt-v19 rate comparison; general-profile v18 coding-example gap; OpenCode global config isolation/API typed dev paths. Tauri dev/tests need Node, Rust/Tauri CLI, WebKitGTK, tauri-driver/WebKitWebDriver; local rpm install needs sudo (`sudo dnf install ./StudyForge-0.1.0-1.x86_64.rpm`).

## Decisions taken without the maintainer

- Packaging: chose PyInstaller build-only dependency (smallest reliable self-contained Linux executable, Python 3.15/Pillow/jsonschema compatible), Tauri `externalBin` sidecar next to the executable, release builds use bundled sidecar while debug/dev use repo `.venv`, version source `ui/src-tauri/Cargo.toml`, user-data output root, generated app icons, CI artifacts without release/publish. Frozen sidecar fallback output path (`$XDG_DATA_HOME/studyforge/out`) differs from shell-passed app path (`local.studyforge.app/out`) but shell always passes `--output-root`; undo by reverting `requirements-build.txt`, `packaging/`, `build-sidecar.mjs`, config/Rust changes.
- Scene viewer: local arrow-key stepping; generated profile parents; silhouette-union clipping; inline-code atomic limit 28 chars; frame comparison uses 25.5 ms threshold (idle rAF 10 ms). Reader: optional API notice fields/authenticated asset endpoint; `tauri-plugin-opener`; lazy assets; `content-visibility` ≥60 blocks; Vietnamese-diacritic language heuristic. Task 1: v19 only on `prompt-v19-candidate`. Task 2: shell token + source-only recorded adapter hook.

## Next task

- Confirm the first hosted CI run and fix any Ubuntu runner dependency drift; then consider the BACKLOG scene polish items and set viewer memory/first-render budgets.
