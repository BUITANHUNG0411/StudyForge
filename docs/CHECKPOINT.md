# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable.
- Versioned block/scene schemas and the core scene vocabulary schema live in `contracts/`; the coding parent map lives in `profiles/coding.scenes.v1.json` (`writes`→`flows_to`, `invokes`→`uses`, `maps_to`→`flows_to`).
- Prompt v15 requires a scene for clearly described ordered processes/structures with at least three steps and named participants, includes a short core-only worked example and scene-over-reference precedence, derives summary thresholds from `config.toml`, and enforces caption provenance; entity labels/values and technical tokens keep strict source matching while optional relation labels and captions may use ordinary lesson-language words with AI provenance. Scene drop warnings log every validation error.
- Explicit `stages.select_profile` selection (coding is the only shipped profile) loads both the Markdown profile and scene vocabulary; stages reject missing profiles, and revalidation reads the recorded `scene_vocabulary` layer, warning only when an older run lacks it.
- Invalid visuals become captioned placeholders; missing source ancestors are restored with stable IDs and warnings, in generation and saved-response revalidation.
- No API, viewer, drawing/layout or shell implementation in this task.

## Last verified implementation

- `326cb83` — Strengthen scene triggers, summary guidance and caption provenance.
- Compilation, 102 focused tests and all 121 offline tests passed (117 before).
- Fresh independent review: PASS on `326cb83`, reproducing scene trigger/example/leak checks, config-derived summary thresholds, caption provenance validation, cost-unknown regression, and the full suite.
- Details, prompt sizes and review evidence: `docs/contracts-verification.md`.

## Latest live prompt-v14 check

- One approved live run on `samples/vi-gpio/lesson.md` completed in `out/vi-gpio/20261219-222436-heb85m7f/` with 1 request, 0 fix rounds, no validation errors, 15 blocks and 1 scene placeholder; reported tokens input 18,199 / output 2,903 / reasoning 7,139 / cache read 256, cost 0.0.
- The model attempted a 4-step sequence scene with core and coding kinds, but it was dropped (`label absent from source or contains markup`; relation labels and first step caption also had non-source wording) and replaced by a placeholder. The embedded SVG diagram remained intact; no usable-image diagram was degraded for caption provenance.

## Next task / open blockers

- No remaining prompt-v14 implementation blocker. The live scene attempt showed the positive trigger works, but source-faithful relation labels and caption vocabulary still need verification in any future prompt/model run.
- WebKitGTK spike, API and viewer work remain separate tasks.
