# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable.
- Versioned block/scene schemas and the core scene vocabulary schema live in `contracts/`; the coding parent map lives in `profiles/coding.scenes.v1.json` (`writes`→`flows_to`, `invokes`→`uses`, `maps_to`→`flows_to`).
- Prompt v15 requires a scene for clearly described ordered processes/structures with at least three steps and named participants, includes a short core-only worked example and scene-over-reference precedence, derives summary thresholds from `config.toml`, and enforces caption provenance; entity labels/values and technical tokens keep strict source matching while optional relation labels and captions may use ordinary lesson-language words with AI provenance. Scene drop warnings log every validation error.
- Explicit `stages.select_profile` selection (coding is the only shipped profile) loads both the Markdown profile and scene vocabulary; stages reject missing profiles, and revalidation reads the recorded `scene_vocabulary` layer, warning only when an older run lacks it.
- Invalid visuals become captioned placeholders; missing source ancestors are restored with stable IDs and warnings, in generation and saved-response revalidation.
- No API, viewer, drawing/layout or shell implementation in this task.

## Last verified implementation

- `14d103f` — Fix Python 3.11 warning syntax and relation label changes (follows `ca2cc8b`); verified with prompt v15.
- Compilation, 107 focused tests and all 126 offline tests passed (121 before).
- Fresh independent review: PASS on `14d103f` after FAIL findings on `ca2cc8b` were fixed; reproduced full suite, both fixes, recorded-scene validation and all-error drop logging.
- Details, prompt sizes and review evidence: `docs/contracts-verification.md`.

## Latest live prompt-v15 check

- The approved live run on `samples/vi-gpio/lesson.md` completed in `out/vi-gpio/20261219-231753-_hnsdqp8/` with 1 request, 0 fix rounds, no validation errors, 15 blocks, 1 warning (`assets/board-photo.png` missing), and 1 kept scene (`scene_gpio_sequence`, 4 steps, `ai-inferred`; 8 entities, 7 relations).
- Reported tokens: input 17,677 / output 2,483 / reasoning 8,398 / cache read 768; reported cost 0.0. Raw response recorded as `tests/fixtures/vi_gpio_v15_live/attempt0.raw.txt` with a regression test that validates and keeps the scene.

## Earlier live prompt-v14 check

- One approved live run on `samples/vi-gpio/lesson.md` completed in `out/vi-gpio/20261219-222436-heb85m7f/` with 1 request, 0 fix rounds, no validation errors, 15 blocks and 1 scene placeholder; reported tokens input 18,199 / output 2,903 / reasoning 7,139 / cache read 256, cost 0.0.
- The model attempted a 4-step sequence scene with core and coding kinds, but it was dropped (`label absent from source or contains markup`; relation labels and first step caption also had non-source wording) and replaced by a placeholder. The embedded SVG diagram remained intact; no usable-image diagram was degraded for caption provenance.
- The recorded scene from this run is now kept offline by the aligned prompt-v15 validator (`tests/fixtures/vi_gpio_v14_live/attempt0.raw.txt`); no live prompt-v15 run has been performed.

## Next task / open blockers

- No remaining scene-rule alignment implementation blocker; the live prompt-v15 GPIO check kept its scene.
- Broader multi-subject live quality and provider billing acceptance remain unverified; no further live runs are proposed without approval.
- WebKitGTK spike, API and viewer work remain separate tasks.
