# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable.
- Contracts and fixed scene vocabulary are in `contracts/`; prompt v11 requests optional semantic scenes.
- Invalid visuals degrade to captioned placeholders; missing source ancestors are restored with stable IDs and warnings.
- New runs and saved-response revalidation share the gate. Universal content rules unchanged.
- No API, viewer, layout or shell implementation in this task.

## Last verified commits

- A `1e387ee`: schemas and v1 compatibility; post-commit full suite 93 passed.
- B `7b8c749`: visual degradation; post-commit full suite 97 passed.
- C `d889aeb`: heading restoration; post-commit full suite 101 passed.
- D `323b607`: compilation, 21 focused and 109 full tests passed before/after commit.
- Independent review passed boundary fixes at `e3d1dbd`: compilation, 22 focused and 110 full tests.
- Final ordering regression fixed: reject visuals before restoring headings; compilation, 23 focused and 111 full tests passed.
- Recorded GPIO revalidation: version 2, 16 blocks, schema/order/code/provenance checks passed, zero AI requests.

## Next task / blockers

- Commit normalization-order fix; same independent review session re-checks it.
- Live prompt-v11 quality and billing acceptance remain unverified; propose one startup run for separate approval, never run it automatically.
