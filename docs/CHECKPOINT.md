# StudyForge checkpoint

## Current state

- Headless backend writes v2 `blocks.json`; prompt v18 remains on main with scene contract v2, deterministic constant-field fills, general profile and deterministic profile selection; Python offline suite is 183 tests.
- Prompt v19 is preserved on branch `prompt-v19-candidate` (`ca041c3` above main `8129b0c`): exact layered v19 prompts (coding 11,255 / general 8,698 chars) byte-match recorded run prompts, with 186 offline tests. Main stays v18; future v19 comparison needs same-session v18 vs candidate runs, at least 4 per lesson, judged by rates (BACKLOG).
- Desktop UI exists in `ui/`: Vite 6 + React 19 + TypeScript strict + Tailwind v4 + shadcn/ui + Motion run screen in a Tauri v2 shell (`ui/src-tauri/`). Contract types are generated from contracts by `ui/scripts/generate-types.mjs`; tokens live in `ui/src/tokens.ts`; vi/en strings follow system locale (Vietnamese default); Noto fonts are bundled.
- Shell launches the repo `.venv` Python API sidecar on a free port with random viewer/shell tokens, passes port/token only through `ui/src/platform.ts`, registers shell-picked/dropped paths via shell-only `POST /shell/lesson-path` (contracts updated; unregistered paths rejected outside `--development`), and stops the sidecar process group on close; dev mode uses `http://127.0.0.1:5173`, built apps `tauri://localhost`.
- Run screen: picker/drop, detected CLI/model with empty-state messages, start, live SSE stage/step/elapsed/profile, cancel, first-cause error, done block/scene counts, light/dark themes, keyboard and reduced motion. 12 screenshots are in `docs/screenshots/run-screen/`. Lesson reader/scene viewer and packaging remain future work.

## Last verified commit and result

- `77881ce` (implementation `8292100`) — independent T2 review PASS round 2 (round 1 FAIL on dev-mode CORS and stale verification fixed): compileall, Python 183 tests, cargo test 1, typecheck, Vitest 14, Playwright Chromium 5, Tauri debug build, Tauri smoke 1 via tauri-driver/WebKitWebDriver, dev/built origin runtime reproduction, sidecar stopped, no leftover processes, 12 screenshots; no live requests.
- `ca041c3` — Task 1 candidate branch verified PASS in independent review: exact v19 prompt hashes match recorded runs, 186 tests offline; main v18 unchanged.
- Prior verified tasks: prompt v18 `116d257` (`51a60b0`), scene/profile `e51f18b`, API `cf0d5ab`, agent instructions `b61ca88`, adapters `80db4fb`.

## Open blockers

- No implementation blockers. Follow-ups: lesson reader/scene viewer, packaged installers and Python sidecar bundling, Fedora WebKit CI path, bundled viewer memory budget; prompt-v19 needs a new rate-based comparison with v18; general-profile lessons on v18 still receive coding-specific universal examples; OpenCode global config isolation and API typed dev paths remain documented risks. Tauri dev/tests need Node, Rust/Tauri CLI, WebKitGTK, tauri-driver/WebKitWebDriver.

## Decisions taken without the maintainer

- Task 1: kept v19 only on `prompt-v19-candidate` (main v18); recorded future same-session ≥4 runs/lesson rate comparison in BACKLOG. Undo by deleting the branch or merging after a new evaluation.
- Task 2: shell-only path handoff uses a separate shell token so the viewer cannot register arbitrary paths; browser dev fallback alone exposes typed paths; a source-only `STUDYFORGE_TEST_ADAPTER` hook (gated by `running_from_source`) loads the recorded adapter for the Tauri smoke test. Undo by removing the hook/endpoint/platform fallback.

## Next task

- Build the lesson reader screen and isometric scene viewer in the Tauri shell, carrying over accepted SVG projection/layout/routing rules under product docs.
