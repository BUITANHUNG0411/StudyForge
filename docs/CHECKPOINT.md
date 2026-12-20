# StudyForge checkpoint

## Current state

- Headless backend writes v2 `blocks.json`; prompt v18 remains on main with scene contract v2, deterministic constant-field fills, general profile and deterministic profile selection; Python offline suite is 186 tests. Prompt v19 is preserved on branch `prompt-v19-candidate` (`ca041c3` above main `8129b0c`); future v19 comparison needs same-session v18 vs candidate runs, at least 4 per lesson, judged by rates (BACKLOG).
- Desktop UI exists in `ui/`: Vite 6 + React 19 + TypeScript strict + Tailwind v4 + shadcn/ui + Motion run screen, lesson reader and interactive isometric scene viewer in a Tauri v2 shell (`ui/src-tauri/`). Contract types and profile scene-vocabulary parents are generated from `contracts/` and `profiles/*.scenes.v1.json` by `ui/scripts/generate-types.mjs`; tokens live in `ui/src/tokens.ts`; vi/en strings follow system locale (Vietnamese default); Noto fonts are bundled.
- Shell launches the repo `.venv` Python API sidecar on a free port with random viewer/shell tokens, passes port/token only through `ui/src/platform.ts`, registers shell-picked/dropped paths via shell-only `POST /shell/lesson-path`, opens validated `http(s)` links via `open_external_url`, and stops the sidecar process group on close; dev mode uses `http://127.0.0.1:5173`, built apps `tauri://localhost`.
- Run screen: picker/drop, detected CLI/model with empty-state messages, start, live SSE stage/step/elapsed/profile with localized warning/reason codes, cancel, first-cause error, done counts, recent runs, open reader, light/dark themes, keyboard and reduced motion. Reader: validated `blocks.json` with heading-level TOC and active section, all block types, safe inline Markdown with atomic short/long-wrapped inline code, local syntax highlighting, terminal states, authenticated lazy diagram assets, lesson-language AI markers, keyboard access and long-lesson `content-visibility`.
- Scene viewer: flat-grid layered layout by step introduction, crossing-free obstacle-aware routing, one isometric projection, silhouette-union arrow clipping, token entity shapes/relation styles with profile parents, highlight/dim, collision-free edge labels, one localized AI marker per scene, step captions, Previous/Next + arrow-key stepping, ordered-caption text alternative, reduced motion, responsive SVG; rejected scenes stay captioned placeholders. Screenshots: 12 run-screen + 6 reader + 20 scene-step (`docs/screenshots/scenes/`). Packaging remains future work.

## Last verified commit and result

- `3e07f3a` (implementation `85454c4`) — independent T2 review PASS round 2 (round 1 FAIL: tile-covered arrowheads/short relations fixed in `3e07f3a` with silhouette clipping, spacing, regression tests, refreshed screenshots): compileall, Python 186 tests, generated types byte-identical, typecheck, Vitest 38, Playwright Chromium 12, Tauri debug build, Tauri smoke 1 (steps GPIO scene 0→1→2→3→2, sidecar stopped), 20 scene screenshots inspected both themes, Tauri debug frame pacing 3 fresh runs median 16 ms/p95 18 ms/max 19–22 ms/0 frames >25.5 ms across 291–302 frames vs spike REPORT.md median 17/p95 17–18/2–4 drops/max 35–45; no live provider requests.
- `f5f390d` (implementation `b5a2cdc`) — independent T2 review PASS round 2: reader screen, authenticated diagram assets, API warning/profile fields, 186 Python tests, Vitest 26, Playwright 11, Tauri smoke 1, 18 screenshots.
- `77881ce` (implementation `8292100`) — independent T2 review PASS round 2: Tauri shell/run screen baseline (Python 183, Playwright 5, Tauri smoke 1, 12 screenshots); dev-mode CORS and stale verification fixed in round 2.
- `ca041c3` — Task 1 candidate branch verified PASS in independent review: exact v19 prompt hashes match recorded runs, 186 tests offline; main v18 unchanged.
- Prior verified tasks: prompt v18 `116d257` (`51a60b0`), scene/profile `e51f18b`, API `cf0d5ab`, agent instructions `b61ca88`, adapters `80db4fb`.

## Open blockers

- No implementation blockers. Follow-ups: packaged installers and Python sidecar bundling, Fedora WebKit CI path, bundled viewer memory budget and first-render measurement before release; prompt-v19 needs a new rate-based comparison with v18; general-profile lessons on v18 still receive coding-specific universal examples; OpenCode global config isolation and API typed dev paths remain documented risks. Tauri dev/tests need Node, Rust/Tauri CLI, WebKitGTK, tauri-driver/WebKitWebDriver.

## Decisions taken without the maintainer

- Scene viewer: scene-local arrow-key stepping (focus on scene or its controls); generated profile-kind parent maps; silhouette-union clipping + hidden-arrowhead regression assertions; inline-code atomic threshold 28 chars with balanced wrapping; frame comparison uses spike 25.5 ms threshold because idle rAF sampled 10 ms (100 Hz) while stepping frames stayed 16–18 ms. Undo by restoring reader placeholders/old layout or changing tokens/tests.
- Reader task: optional non-breaking API `warning_entries`/`profile_reason_code` fields and authenticated path-checked `/runs/<id>/assets/<path>`; `tauri-plugin-opener` + validated `open_external_url`; lazy asset fetch, `content-visibility` virtualization at ≥60 blocks, existing ≥5 Vietnamese-diacritic lesson-language heuristic.
- Task 1: kept v19 only on `prompt-v19-candidate` (main v18); recorded future same-session ≥4 runs/lesson rate comparison in BACKLOG. Undo by deleting the branch or merging after a new evaluation.
- Task 2: shell-only path handoff uses a separate shell token; source-only `STUDYFORGE_TEST_ADAPTER` hook loads the recorded adapter for the Tauri smoke test. Undo by removing the hook/endpoint/platform fallback.

## Next task

- Prepare packaged installers and Python sidecar bundling, then check viewer memory/first-render budgets and Fedora WebKit CI on the reference machine.
