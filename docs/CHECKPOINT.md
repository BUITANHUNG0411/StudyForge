# StudyForge checkpoint

## Current state

- Headless Python backend produces validated `blocks.json`; OpenCode is the only adapter.
- Prompt v10 supports embedded/reference diagrams and legacy-diagram conversion.
- Saved-response revalidation preserves the source-change guard and makes no AI requests.
- Contracts, scenes, local API and React/Tauri viewer remain planned.
- T0 documentation housekeeping complete; runtime behavior and universal rules unchanged.
- MIT license added for 2026, BUITANHUNG0411; README links to it. T0 local consistency check only; runtime files unchanged.

## Last verified commit

- `2306637` — Align docs on failure policy, headings, config and splitting.
- Compilation passed; full offline suite: 88 passed, zero failures/errors/skips.

## Open blockers

- No blocker to starting Contracts; general visual-failure degradation is still unimplemented.
- Live prompt quality and provider billing acceptance remain unverified; live requests require explicit approval.

## Next task

- Contracts: block/scene JSON Schemas, prompt update and required visual-failure policy (see `TASKS.md`).
- T2 plan approved with fixture vocabulary mapping, prompt size reporting and stable IDs.
- Baseline at `54fed65`: compilation and 88 offline tests passed.
- Commit A complete: schemas, derived validation and v1 compatibility; compilation, 42 focused tests and 93 full offline tests passed.
- A committed as `1e387ee`; post-commit full suite: 93 passed.
- B complete: visual degradation and stable placeholder IDs; compilation, 46 focused and 97 full offline tests passed.
- B committed as `7b8c749`; post-commit full suite: 97 passed.
- C: heading restoration implemented; compilation, 58 focused and 101 full offline tests passed. Golden changes limited to v2 envelope and missing lesson title.
- Next: D scene semantics/prompt v11, independent review.
