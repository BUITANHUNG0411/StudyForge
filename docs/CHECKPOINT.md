# StudyForge checkpoint

## Current state

- Headless backend writes v2 `blocks.json`; prompt v18 remains on main with scene contract v2, deterministic constant-field fills, general profile and deterministic profile selection; Python offline suite is 186 tests.
- Prompt v19 is preserved on branch `prompt-v19-candidate` (`ca041c3` above main `8129b0c`): exact layered v19 prompts (coding 11,255 / general 8,698 chars) byte-match recorded run prompts, with 186 offline tests. Main stays v18; future v19 comparison needs same-session v18 vs candidate runs, at least 4 per lesson, judged by rates (BACKLOG).
- Desktop UI exists in `ui/`: Vite 6 + React 19 + TypeScript strict + Tailwind v4 + shadcn/ui + Motion run screen and lesson reader in a Tauri v2 shell (`ui/src-tauri/`). Contract types are generated from contracts by `ui/scripts/generate-types.mjs`; tokens live in `ui/src/tokens.ts`; vi/en strings follow system locale (Vietnamese default); Noto fonts are bundled.
- Shell launches the repo `.venv` Python API sidecar on a free port with random viewer/shell tokens, passes port/token only through `ui/src/platform.ts`, registers shell-picked/dropped paths via shell-only `POST /shell/lesson-path` (contracts updated; unregistered paths rejected outside `--development`), opens validated `http(s)` links via `open_external_url`, and stops the sidecar process group on close; dev mode uses `http://127.0.0.1:5173`, built apps `tauri://localhost`.
- Run screen: picker/drop, detected CLI/model with empty-state messages, start, live SSE stage/step/elapsed/profile with localized warning/reason codes, cancel, first-cause error, done counts, recent runs, open reader, light/dark themes, keyboard and reduced motion. Reader: validated `blocks.json` with heading-level TOC and active section, all block types, safe inline Markdown, local syntax highlighting, terminal states, authenticated lazy diagram assets, scene placeholders, lesson-language AI markers, keyboard access and long-lesson `content-visibility`; 12 run-screen + 6 reader screenshots. Isometric scene viewer and packaging remain future work.

## Last verified commit and result

- `f5f390d` (implementation `b5a2cdc`) — independent T2 review PASS round 2 (round 1 PASS with non-blocking findings fixed in `f5f390d`): compileall, Python 186 tests, cargo test 2, typecheck, generated contract types byte-identical, Vitest 26, Playwright Chromium 11, Tauri debug build, Tauri smoke 1 (opens reader, loads embedded diagram through real API, rejects unsafe external URL, sidecar stopped), recorded vi-gpio revalidation inspected, 18 screenshots, no leftover processes, no live provider requests.
- `77881ce` (implementation `8292100`) — independent T2 review PASS round 2: Tauri shell/run screen baseline (Python 183, Playwright 5, Tauri smoke 1, 12 screenshots); dev-mode CORS and stale verification fixed in round 2.
- `ca041c3` — Task 1 candidate branch verified PASS in independent review: exact v19 prompt hashes match recorded runs, 186 tests offline; main v18 unchanged.
- Prior verified tasks: prompt v18 `116d257` (`51a60b0`), scene/profile `e51f18b`, API `cf0d5ab`, agent instructions `b61ca88`, adapters `80db4fb`.

## Open blockers

- No implementation blockers. Follow-ups: isometric scene viewer, packaged installers and Python sidecar bundling, Fedora WebKit CI path, bundled viewer memory budget; prompt-v19 needs a new rate-based comparison with v18; general-profile lessons on v18 still receive coding-specific universal examples; OpenCode global config isolation and API typed dev paths remain documented risks. Tauri dev/tests need Node, Rust/Tauri CLI, WebKitGTK, tauri-driver/WebKitWebDriver.

## Decisions taken without the maintainer

- Task 1: kept v19 only on `prompt-v19-candidate` (main v18); recorded future same-session ≥4 runs/lesson rate comparison in BACKLOG. Undo by deleting the branch or merging after a new evaluation.
- Task 2: shell-only path handoff uses a separate shell token so the viewer cannot register arbitrary paths; browser dev fallback alone exposes typed paths; a source-only `STUDYFORGE_TEST_ADAPTER` hook (gated by `running_from_source`) loads the recorded adapter for the Tauri smoke test. Undo by removing the hook/endpoint/platform fallback.
- Reader task: added optional non-breaking API `warning_entries`/`profile_reason_code` fields (raw warning/reason strings retained) and authenticated path-checked `/runs/<id>/assets/<path>` for diagrams; undo by dropping fields/endpoint since UI falls back to raw warnings. Chose official `tauri-plugin-opener` with a validated `open_external_url` command over shelling out from Rust; undo by removing command/dependency. Chose `IntersectionObserver` lazy asset fetch (400 px margin, immediate fallback), `content-visibility` virtualization at ≥60 blocks, and the existing ≥5 Vietnamese-diacritic lesson-language heuristic; undo by eager fetching, removing the class threshold or changing the heuristic.

## Next task

- Build the isometric scene viewer in the Tauri shell, carrying over accepted SVG projection/layout/routing rules under product docs.
