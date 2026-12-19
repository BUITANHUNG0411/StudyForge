# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable.
- Versioned block/scene schemas and the core scene vocabulary schema live in `contracts/`; the coding parent map lives in `profiles/coding.scenes.v1.json`.
- Prompt v12 requests optional source-grounded semantic scenes using core kinds plus the selected profile's extensions. Universal content rules are unchanged.
- Invalid visuals become captioned placeholders; missing source ancestors are restored with stable IDs and warnings, in generation and saved-response revalidation.
- No API, viewer, drawing/layout or shell implementation in this task.

## Last verified implementation

- `20ec23d` — Enforce profile vocabulary boundaries and thread scene profile.
- Compilation, 60 focused tests and all 112 offline tests passed; fixes followed an independent review FAIL on `8aced05`.
- Fresh independent review: PASS on `20ec23d`, with reproduced boundary and gate checks.
- Recorded GPIO end-to-end revalidation passed schema/order/code/provenance checks with zero AI requests.
- Details, prompt sizes and review evidence: `docs/contracts-verification.md`.

## Next task / open blockers

- No remaining contract implementation blocker.
- Live prompt-v12 teaching quality and provider billing acceptance remain unverified. One startup generation run is proposed for explicit user approval; none has been run.
- WebKitGTK spike and viewer work remain separate tasks.
