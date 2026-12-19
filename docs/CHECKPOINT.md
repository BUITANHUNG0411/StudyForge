# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable.
- Versioned block/scene schemas and the core scene vocabulary schema live in `contracts/`; the coding parent map lives in `profiles/coding.scenes.v1.json` (`writes`→`flows_to`, `invokes`→`uses`, `maps_to`→`flows_to`).
- Prompt v14 requires a scene for clearly described ordered processes/structures with at least three steps and named participants, includes a short core-only worked example and scene-over-reference precedence, derives summary thresholds from `config.toml`, and enforces caption provenance (exact source sentence is `source`; restatement/combination is `ai-inferred`).
- Explicit `stages.select_profile` selection (coding is the only shipped profile) loads both the Markdown profile and scene vocabulary; stages reject missing profiles, and revalidation reads the recorded `scene_vocabulary` layer, warning only when an older run lacks it.
- Invalid visuals become captioned placeholders; missing source ancestors are restored with stable IDs and warnings, in generation and saved-response revalidation.
- No API, viewer, drawing/layout or shell implementation in this task.

## Last verified implementation

- `326cb83` — Strengthen scene triggers, summary guidance and caption provenance.
- Compilation, 102 focused tests and all 121 offline tests passed (117 before).
- Fresh independent review: PASS on `326cb83`, reproducing scene trigger/example/leak checks, config-derived summary thresholds, caption provenance validation, cost-unknown regression, and the full suite.
- Details, prompt sizes and review evidence: `docs/contracts-verification.md`.

## Next task / open blockers

- No remaining prompt-v14 implementation blocker.
- Live prompt-v14 teaching quality remains unverified. One live run on `samples/vi-gpio/lesson.md` is proposed for explicit user approval to check that a scene is now produced; none has been run.
- WebKitGTK spike, API and viewer work remain separate tasks.
