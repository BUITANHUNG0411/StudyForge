# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable.
- Versioned block/scene schemas and fixed vocabulary live in `contracts/`.
- Prompt v11 requests optional source-grounded semantic scenes. Universal content rules are unchanged.
- Invalid visuals become captioned placeholders; missing source ancestors are restored with stable IDs and warnings, in generation and saved-response revalidation.
- No API, viewer, drawing/layout or shell implementation in this task.

## Last verified implementation

- `de107dd` — Reject visual metadata before restoring source headings.
- Compilation, 23 focused tests and all 111 offline tests passed; full suite also passed after every implementation commit.
- One independent review session: final PASS on `de107dd`, with reproduced fixes and the same checks.
- Recorded GPIO end-to-end revalidation passed schema/order/code/provenance checks with zero AI requests.
- Details, prompt sizes and review evidence: `docs/contracts-verification.md`.

## Next task / open blockers

- No remaining contract implementation blocker.
- Live prompt-v11 teaching quality and provider billing acceptance remain unverified. One startup generation run is proposed for explicit user approval; none has been run.
- WebKitGTK spike and viewer work remain separate tasks.
