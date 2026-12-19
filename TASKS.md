# Tasks

| Task | Status |
|---|---|
| Scene layout and visual-language redesign: intro-order layered flow, crossing-free tile-avoiding routes, collision-free current-step labels, fitted padded plane, per-core-kind relation styles and rounded entity shapes, step highlight/dim, single AI marker, refreshed measurements/screenshots with before/after report; accepted Tauri decision and memory backlog note | DONE — independent review PASS at `3d32c48` (round 1 FAIL fixed in `3d32c48`, round 2 PASS) |
| Scene provenance simplification: v2 scene contract with entity-only provenance, legacy v1 projection, prompt v17, recorded 06 rerun fixture/test and backlog observations | DONE — independent review PASS at `fa34e66` |
| Eval-run fixes: profile command-word caption detection, path-bearing safe scene schema errors, heading restoration before chapter summaries, recorded 03/04/06 fixtures and tests | DONE — independent review PASS at `26bc1ad` |
| Generality fixes: profile-owned command rules, toolchain-free subject-agnostic prompt v16, profile-driven silent-on-success rule replacing prose regexes, generality test and six-lesson evaluation set | DONE — independent review PASS at `512ded7` |
| Scene validator alignment with explanation rules: entity facts and technical tokens strict, optional relation labels and captions explanatory, all drop errors logged, recorded GPIO scene fixture and prompt v15 clarification | DONE — independent review PASS at `14d103f` |
| Prompt v14 fixes from live runs: positive scene trigger and worked example, scene-over-reference precedence, config-derived summary guidance, caption provenance and cost-unknown regression test | DONE — independent review PASS at `326cb83` |
| Explicit subject profile selection, recorded-profile revalidation, coding parent remapping and prompt v13 | DONE — independent review PASS at `27794e7` |
| Contracts: block and scene JSON Schemas in `contracts/`, prompt update, and implementation of the required visual failure policy: drop an invalid diagram or scene with a warning and a captioned placeholder instead of failing the run; preserve input/process security failures and mandatory checks on the remaining block list | DONE — independent review PASS at `de107dd` |
| WebKitGTK/Tauri scene spike: three recorded scenes in SVG/CSS transforms, Tauri v2 + system WebKitGTK/WebKitWebDriver + Playwright Chromium measurements (3 runs each), 20 screenshots, report and proposed decision | DONE — independent review PASS at `2fc0d5d` |
| CLI adapter interface and detection (OpenCode first) | TODO |
| Local API around the pipeline | TODO |
| React viewer in a Tauri shell | TODO |

## Done

- Scene layout/visual-language redesign (`2e4b6c7`, `5fe3a64`, `3d32c48`): accepted Tauri + SVG 2.5D decision in `docs/decisions.md` citing `spikes/webkitgtk/REPORT.md`, recorded ~430 MiB viewer memory watch in `docs/BACKLOG.md`; reworked `spikes/webkitgtk/` layout to introduction-step layers, obstacle-aware A* routing with zero edge crossings/tile intersections in all three recorded scenes, collision-free labels only for current-step new relations, fitted padded plane, token-defined per-core-relation direction/line/arrowhead styles, six rounded core-kind shapes, step highlight/dim and one AI marker per scene; maintainer-approved scene-level AI-marker wording applied to `docs/rules/security.md`; fresh 3-run measurements/screenshots and before/after report preserved in `results/before/` (Tauri median 17 ms/p95 18 ms, dropped 1–3, ~455 MiB median RSS). Review round 1 FAIL on edge crossings/tile grazing, label collisions and detached arrows fixed in `3d32c48` with actual-scene tests; independent review PASS on `3d32c48`, 6 spike unit tests, `tsc --noEmit`, backend `compileall` and 140 backend tests.
- WebKitGTK/Tauri scene spike (`2fc0d5d`): throwaway `spikes/webkitgtk/` app rendered the GPIO, maths 04 and lab 06 recorded scenes isometrically with SVG/CSS transforms (no WebGL/canvas; transform/opacity only), with captions, buttons, arrow-key stepping and localized AI markers; measured 3 fresh runs each for Tauri v2 + system WebKitGTK, system WebKitGTK via WebKitWebDriver and Playwright Chromium on the reference machine, saved 20 small screenshots and `REPORT.md` (verdict: Tauri is good enough); Playwright bundled WebKit was replaced by system WebKitGTK with maintainer approval because Fedora 45 lacks its Ubuntu sonames; independent review PASS on `2fc0d5d`, 4 spike unit tests, `tsc`, backend compileall and 140 backend tests passed.
- Scene provenance simplification: v2 scene contract with entity-only provenance, legacy v1 projection ignoring scene/relation/step provenance, prompt v17 (master 26,141 chars; scene section 3,206), recorded 06 rerun fixture/test and three backlog observations — `85bccea`, strict-version fix `fa34e66`; independent review PASS on `fa34e66`, 140 offline tests.
- Eval-run fixes: command-like caption profile rules, safe all-error scene schema paths, restored heading before chapter summary, recorded eval fixtures and prompt contract check (PROMPT_VERSION kept 16) — `613de5b`, `26bc1ad`; independent review PASS on `26bc1ad`, 139 offline tests.
- Generality fixes and evaluation set: profile rules JSON/threading, toolchain-free subject-agnostic layers and prompt v16, profile-driven silent-on-success rule, expected-error risk in BACKLOG, six eval lessons with notes/leak tests — `6ca8f9d` through `512ded7`; independent review PASS on `512ded7`, 132 offline tests.
- Live prompt-v15 GPIO check: scene kept, raw response recorded as `tests/fixtures/vi_gpio_v15_live/attempt0.raw.txt` with validation regression test — 127 offline tests.
- Scene explanation/fact validator split, all-error drop logging, recorded GPIO v14 scene fixture and prompt v15 — `ca2cc8b`, review fixes `14d103f`; independent review PASS on `14d103f`, 126 offline tests.
- Prompt v14 scene trigger, worked example, reference precedence, config-derived summary thresholds, caption provenance and cost-unknown test — `326cb83`; independent review PASS on `326cb83`, 121 offline tests.
- Explicit profile selection for Markdown and scene vocabulary, recorded-profile revalidation with legacy coding fallback warning, coding parent remapping and prompt v13 — `27794e7`; independent review PASS on `27794e7`, 117 offline tests.
- Core plus profile scene vocabulary split and prompt v12 — `8aced05`, boundary/gate fixes `20ec23d`; independent review PASS on `20ec23d`, 112 offline tests.
- Versioned block/scene contracts, v1 compatibility, visual degradation, source heading restoration and prompt v11 — `1e387ee` through `de107dd`; independent review PASS, 111 offline tests.
- Add MIT license (2026, BUITANHUNG0411) and README license link — T0.
- Rules for the desktop direction (Tauri, scenes, CLI adapters, tiered workflow) — `d8e775d`
- Align docs on failure policy, headings, config and splitting — `2306637`
- Final documentation and asset cleanup (Part A) — `7b7e61d`
- Legacy diagram compatibility and prompt v10 (Part B) — `5ad0f1b`
- Align architecture rules and remove unused settings — `d4c860d`
- Remove remaining UI resources from headless repository — `a2eb433`
