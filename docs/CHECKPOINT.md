# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable.
- Versioned block/scene schemas and the core scene vocabulary schema live in `contracts/`; the coding parent map lives in `profiles/coding.scenes.v1.json` (`writes`→`flows_to`, `invokes`→`uses`, `maps_to`→`flows_to`).
- Prompt v17 requires a scene for clearly described ordered processes/structures with at least three steps and named participants, includes a short core-only worked example and scene-over-reference precedence, derives summary thresholds from `config.toml`, and keeps explanatory captions/relation labels; scene contract v2 carries provenance on entities only, with scenes/relations/steps treated as `ai-inferred` and legacy v1 scenes projected to v2 ignoring scene/relation/step provenance. Scene drop warnings log every validation error.
- Command semantics live in `profiles/coding.rules.v1.json` (command words, silent-on-success commands and gcc-family flags), loaded through `stages.load_profile_rules` by the selected profile; subject-agnostic prompt layers contain no toolchain examples or hardcoded silent command lists.
- Explicit `stages.select_profile` selection (coding is the only shipped profile) loads the Markdown profile, scene vocabulary and profile rules; stages reject missing artifacts. Revalidation reads the recorded `scene_vocabulary` layer, warning only when an older run lacks it. Terminal validation no longer guesses expected-error prose: missing empty-output state defaults to `unknown`, and `known_empty` is gated by selected-profile silent rules (accepted limitation in `docs/BACKLOG.md`).
- Evaluation samples under `samples/eval/` (six lessons with one-line expected-outcome notes) passed a live prompt-v16 pass as six separate commands (six requests total).
- Invalid visuals become captioned placeholders; missing source ancestors are restored with stable IDs and warnings, in generation and saved-response revalidation.
- No API, viewer, drawing/layout or shell implementation in this task.
- Throwaway WebKitGTK/Tauri spike lives under `spikes/webkitgtk/` (not product UI): Tauri v2 draws the three recorded scenes with SVG/CSS transforms; the final round projects the flat-grid layout/routing/plane/tiles through one isometric transform with tile/plane depth, friendly shapes and near-edge labels; `REPORT.md` verdict is **Tauri is good enough**. The maintainer accepted the Tauri + SVG 2.5D decision in `docs/decisions.md` (citing `REPORT.md`) and approved/applied the scene-level one-marker rule in `docs/rules/security.md`; `docs/BACKLOG.md` records watching viewer memory (~430 MiB RSS).

## Final isometric spike round (`0c4c140`)

- Commits: `d207d21` applied the approved scene-level AI-marker wording to `docs/rules/security.md` and updated stale references separately; `0c4c140` added the final isometric-projection/depth round, refreshed measurements/screenshots, added the three-round before/after section to `spikes/webkitgtk/REPORT.md`, and synced decision evidence.
- Final round: flat-grid layered layout and obstacle-aware A* routing project through one isometric transform (`projectFlatPoint`, token coefficients `isoX 0.8660`, `isoY 0.5`) into ±30° isometric diagonals; plane is a projected slab with depth 14 px, tiles show elevated top faces plus visible side faces (height 12 px); `event` is a friendly rounded capsule, `data` hexagon dashes removed, selection ellipse replaced by slight lift + accent outline; labels remain upright and only current-step new labels show, placed collision-free 17.85–37.28 px from their own edges (55 px cap). Projected-geometry tests assert zero crossings, zero non-endpoint tile intersections, collision-free labels, attached arrow tips on endpoints, and diagonal route slopes. Product code never imports from `spikes/`.
- Final measurements (`results/measurements.json`, 3 runs each, measuredAt `2026-12-19T20:54:50.733Z`; `results/before/` and `results/round2/` preserved byte-identical): Tauri first render 101/106/104 ms (median 104), launch→render 294.685/294.777/293.215 ms (median 294.685), median 17 ms, p95 17/17/18 ms, dropped 3/4/2 of 240/241/240 frames (max 45/35/44 ms), RSS 460.57/453.41/452.41 MiB (median 453.41). System WebKitGTK first render 104/101/101 ms, median 17 ms, p95 17 ms, dropped 1/5/6 of 241/239/239 (max 42/46/45 ms), RSS 505.15/498.11/511.3 MiB. Chromium headless first render 49/40.8/45.6 ms, median 16.7 ms, p95 16.7/16.8/16.7 ms, 0 drops, RSS 439.72/424.6/426.51 MiB. Verdict remains Tauri good enough.
- Independent review: PASS on `0c4c140` (Part A `d207d21`, Part B `0c4c140`), reproducing flat→projection consistency, diagonal route slopes, zero crossings/tile intersections, 7/7 GPIO labels collision-free at 17.85–37.28 px, zero arrow detachment, 27-run raw math, before/round2 byte preservation, screenshot content, CSP/security checks, 6 spike tests, `tsc --noEmit`, backend `compileall` and 140 backend tests. Non-blocking notes: Tauri frame-count range wording corrected in docs, two unused token constants, synthetic layer-order assertion (reviewer independently verified all three scenes).
- Carry-over vs redesign list for the real viewer is in `spikes/webkitgtk/REPORT.md` under "Carryover into the real viewer vs redesign next".

## Scene layout/visual-language redesign (`3d32c48`)

- Commits: `2e4b6c7` accepted the Tauri/SVG decision and added the memory watch backlog note; `5fe3a64` redesigned `spikes/webkitgtk/` layout/visual language and refreshed results/screenshots; `3d32c48` fixed review round-1 findings (edge crossings/tile grazing, label collisions, detached arrows, report accuracy) and refreshed measurements again.
- Final redesign: entities layered by introduction-step order left-to-right on the plane; deterministic A* obstacles/routing (all three recorded scenes have zero perpendicular edge crossings and no edge/non-endpoint-tile intersections), boundary-trimmed routes with arrows on path endpoints; collision-free single-line labels only for current-step new relations; plane fitted with 56 px padding plus 20 px viewBox; 7 distinct core-relation token styles (`depends_on` reverse); 6 rounded core entity shapes inherited via core parent; current-step additions highlighted with earlier elements dimmed; exactly one AI marker per scene. The maintainer approved and applied the scene-level one-marker wording in `docs/rules/security.md`.
- Final measurements (`results/measurements.json`, 3 runs each; before preserved in `results/before/`): Tauri first render 104/106/105 ms, launch→render 304.37/295.355/292.037 ms, frame median 17 ms, p95 18/18/18 ms, dropped 1/3/2 of 241/241/239 frames (max 40/42/45 ms), peak RSS 458.54/454.07/454.69 MiB. System WebKitGTK first render 107/103/101 ms, median 17 ms, p95 17/18/19 ms, dropped 1/7/7 (max 47/43/41 ms), RSS 504.89/498.58/498.64 MiB. Chromium headless first render 47.8/37/48.9 ms, median 16.7 ms, p95 16.8/16.8/16.7 ms, 0 drops, RSS 444.87/430.24/434.87 MiB. Tauri frame pacing stays inside the original spike ranges; first render (+13 ms) and RSS (+25 MiB) rose modestly; verdict remains Tauri is good enough.
- Review: round 1 FAIL on `5fe3a64` (perpendicular edge crossings/tile grazing, label collisions with tiles/edges, detached arrowheads, report claim mismatches) fixed in `3d32c48` with actual-scene regression tests; round 2 **PASS** on exact commit `3d32c48` reproducing zero crossings/tile intersections, collision-free labels, zero arrow detachment, raw median/p95/dropped/max/RSS math, before artifacts byte-identical, 6 spike tests, `tsc --noEmit`, backend `compileall` and 140 backend tests. Non-blocking notes: shape-aware arrow trimming could tighten corner gaps; tight-channel label fallback can sit ~67–93 px from its edge (disclosed); layer-order test assertion is synthetic (reviewer checked all three scenes); hidden label reservations are conservative.

## WebKitGTK/Tauri scene spike (`2fc0d5d`)

- Throwaway spike in `spikes/webkitgtk/` measured the three recorded scenes in Tauri v2 on system WebKitGTK 2.54.3, system WebKitGTK MiniBrowser via WebKitWebDriver, and Playwright Chromium, 3 fresh runs each on this machine (ThinkPad X13 Gen 6, Fedora 45, KDE Plasma Wayland).
- Tauri: first render 88/92/92 ms (launch→first render 282.811/277.754/272.343 ms); frame median 17/17/17 ms, p95 18/17/17 ms, dropped 1/3/1 of 241 frames (max 31/35/35 ms); peak RSS 430.89/429.29/426.5 MiB. System WebKitGTK: first render 98/92/90 ms; median 17 ms, p95 17 ms, dropped 2/1/1, RSS 473.94/471.5/472.79 MiB. Chromium headless: first render 42.5/34.4/40.5 ms, median 16.7 ms, p95 16.8/16.8/16.7 ms, dropped 0, RSS 427.29/409.36/418.93 MiB.
- Verdict: **Tauri is good enough** for the SVG/CSS-transform scene approach; Electron not needed. Playwright bundled WebKit could not launch on Fedora 45 (missing Ubuntu sonames) and was replaced by system WebKitGTK via WebKitWebDriver with maintainer approval; the deviation is recorded in `REPORT.md`. Raw data and 20 small PNG screenshots are under `spikes/webkitgtk/results/`.
- Independent review: PASS on exact commit `2fc0d5d90b5781e89f32848b172cefe8792d0ef7`, reproducing scope, raw median/p95/dropped/max/memory numbers, frontend/security rules, verdict and tests; 4 spike unit tests, `tsc --noEmit`, backend `compileall` and all 140 backend tests passed. Non-blocking review notes: REPORT run-1 memory breakdown uses independent main/child peaks with 0.03/0.06 MiB rounding difference; `tokens.ts` shadow alpha `30` clamps opaque.

## Last verified implementation

- `fa34e66` — Reject boolean scene `schema_version` during v1 upgrade (final of commits `85bccea` and `fa34e66`); verified with prompt v17.
- Compilation and all 140 offline tests passed (139 before); no live generation.
- Fresh independent review: PASS on `85bccea`, then PASS on `fa34e66` after the boolean-version fix; prompt v17 measured at 26,141 chars (scene section 3,206) versus v16 26,431 (3,496).
- Recorded-response revalidation of the vi-gpio prompt-v15 run kept its v2 scene with 0 AI requests and only the existing missing-photo warning.
- Details, prompt sizes and review evidence: `docs/contracts-verification.md`.

## Latest live prompt-v15 check

- The approved live run on `samples/vi-gpio/lesson.md` completed in `out/vi-gpio/20261219-231753-_hnsdqp8/` with 1 request, 0 fix rounds, no validation errors, 15 blocks, 1 warning (`assets/board-photo.png` missing), and 1 kept scene (`scene_gpio_sequence`, 4 steps, `ai-inferred`; 8 entities, 7 relations).
- Reported tokens: input 17,677 / output 2,483 / reasoning 8,398 / cache read 768; reported cost 0.0. Raw response recorded as `tests/fixtures/vi_gpio_v15_live/attempt0.raw.txt` with a regression test that validates and keeps the scene.

## Earlier live prompt-v14 check

- One approved live run on `samples/vi-gpio/lesson.md` completed in `out/vi-gpio/20261219-222436-heb85m7f/` with 1 request, 0 fix rounds, no validation errors, 15 blocks and 1 scene placeholder; reported tokens input 18,199 / output 2,903 / reasoning 7,139 / cache read 256, cost 0.0.
- The model attempted a 4-step sequence scene with core and coding kinds, but it was dropped (`label absent from source or contains markup`; relation labels and first step caption also had non-source wording) and replaced by a placeholder. The embedded SVG diagram remained intact; no usable-image diagram was degraded for caption provenance.
- The recorded scene from this run is now kept offline by the aligned prompt-v15 validator (`tests/fixtures/vi_gpio_v14_live/attempt0.raw.txt`); no live prompt-v15 run has been performed.

## Latest live evaluation pass (prompt v16, 6 separate commands)

- All six runs completed with 1 request, 0 fix rounds, no validation errors and reported cost 0.0/actual model unreported:
  - `01-pure-theory.md`: 3 source blocks, tokens 17,296/250/234/768, no scenes/summaries/warnings — matches no-scene/no-summary expectation.
  - `02-python-web.md`: 10 source blocks (3 code), tokens 17,960/530/209/256, no scenes/summaries/warnings — matches.
  - `03-git-linux.md`: 12 source blocks, tokens 17,435/1,516/6,610/768, summaries 0/0, no kept scenes; 1 dropped scene (`scene schema rejected`: raw scene missing required `kind`) replaced by placeholder; warning logged. Expected-error `cp` kept its source error text (`cp: cannot stat ...`) with no `known_empty` label. Final no-scene outcome matches; no summaries match.
  - `04-maths-formulas.md`: 13 blocks (12 source + 1 summary), tokens 18,104/1,431/2,543/256, summaries kept 1/dropped 0; scene dropped (`command-like caption must be verbatim from source`, triggered by a minus sign in the formula caption) and placeholder used. Summary/no-extra-summary matches; scene expectation fails due validator false positive.
  - `05-very-short-note.md`: 2 source blocks, tokens 17,216/139/306/768, no scenes/summaries/warnings — matches.
  - `06-long-lab.md`: 9 blocks (8 source + 1 summary) plus kept 6-step `scene-procedure`, tokens 18,384/1,494/5,953/0, summaries kept 1/dropped 0; warning restored missing parent heading `Procedure` (`sf-heading-2`) after the chapter summary note, so summary precedes its heading. Scene/summary outcomes match; heading restoration ordering needs attention.

## Fixes after the eval pass

- `613de5b` and `26bc1ad` fixed the three observed validator issues: profile command-word-only caption detection (maths minus isn't a flag), path-bearing safe schema errors logging every error without payload/property-key echo, and restored chapter headings inserted before matching summary notes. Prompt contract/example already show every required scene field including `kind`; `PROMPT_VERSION` stays 16. Recorded 03/04/06 fixtures and 7 eval-regression tests added; `samples/eval/NOTES.txt` marks 03 scene optional.
- Compilation and all 139 offline tests pass (132 before); independent review PASS on `26bc1ad` after payload-echo fix.

## Latest live eval reruns (prompt v16, 3 separate commands)

- All three completed with 1 request, 0 fix rounds, no validation errors, reported cost 0.0 and unreported actual model:
  - `03-git-linux.md`: 16 source blocks (4 heading, 6 theory, 6 terminal), tokens 17,435/627/2,144/768, no scenes kept/dropped, summaries 0/0, no warnings — matches NOTES (scene optional; no scene emitted). Expected-error `cp missing.txt backup.txt` kept its source error output and had no `output_state`, not `known_empty`.
  - `04-maths-formulas.md`: 13 blocks (7 heading, 5 theory, 1 summary note; 12 source + 1 AI), tokens 8,731/793/1,446/9,600, no scenes kept/dropped (model emitted no scene), summaries 1/0, no warnings — summary expectation met, but expected scene is not kept because none was produced.
  - `06-long-lab.md`: 15 blocks (8 heading, 5 theory, 1 note, 1 table; 14 source + 1 AI), tokens 17,641/2,556/11,335/768, summaries 1/0 (one near-copy bullet trimmed), no scene kept and 1 dropped: `scene_procedure` was schema-valid but dropped for `restructured relation requires AI provenance; restructured step requires AI provenance` (eight relations and one step labelled `source`); placeholder inserted. Explicit `h2_procedure` heading sits before summary `b_summary_procedure`; no heading restoration occurred live.

## Next task / open blockers

- No remaining implementation blocker. Observations recorded in `docs/BACKLOG.md`: scene emission varies between runs (judge via repeated runs per lesson, not one run); 03 split one source command fence into separate terminal blocks; summary near-copy trimming still occurs occasionally. The 06 rerun scene with legacy `source` relation/step provenance is now kept by prompt v17 legacy projection; no live prompt-v17 generation has been run.
- Accepted limitation: expected-error terminal prose is no longer inferred (`docs/BACKLOG.md`).
- Broader multi-subject live quality and provider billing acceptance remain unverified.
- WebKitGTK spike, API and viewer work remain separate tasks.
