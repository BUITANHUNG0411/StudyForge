# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable.
- Versioned block/scene schemas and the core scene vocabulary schema live in `contracts/`; the coding parent map lives in `profiles/coding.scenes.v1.json` (`writes`→`flows_to`, `invokes`→`uses`, `maps_to`→`flows_to`).
- Prompt v13 requests optional source-grounded semantic scenes using core kinds plus the selected profile's extensions. Universal content rules are unchanged.
- Explicit `stages.select_profile` selection (coding is the only shipped profile) loads both the Markdown profile and scene vocabulary; stages reject missing profiles, and revalidation reads the recorded `scene_vocabulary` layer, warning only when an older run lacks it.
- Invalid visuals become captioned placeholders; missing source ancestors are restored with stable IDs and warnings, in generation and saved-response revalidation.
- No API, viewer, drawing/layout or shell implementation in this task.

## Last verified implementation

- `27794e7` — Select subject profile explicitly and preserve it for revalidation.
- Compilation, 87 focused tests and all 117 offline tests passed (112 before).
- Fresh independent review: PASS on `27794e7`, reproducing selection, missing-profile, mapping, prompt-v13, fake-second-profile and recorded-profile checks.
- Recorded GPIO sample revalidation passed schema/order/verbatim-code/provenance checks with zero AI requests and the legacy coding-profile fallback warning.
- Details and review evidence: `docs/contracts-verification.md`.

## Next task / open blockers

- No remaining profile-selection implementation blocker.
- Live prompt-v13 teaching quality and provider billing acceptance remain unverified. One startup generation run is proposed for explicit user approval; none has been run.
- WebKitGTK spike, API and viewer work remain separate tasks.
