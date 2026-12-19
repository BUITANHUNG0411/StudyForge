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
- This is T2: obtain approval of a short plan before implementation.
