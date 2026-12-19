# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable. Prompt v17 and scene contract v2 (entity-only provenance, legacy v1 accepted) are in place with deterministic validation, placeholder degradation and recorded offline fixtures; backend full suite is 140 tests.
- Throwaway Tauri/WebKitGTK SVG scene spike in `spikes/webkitgtk/` is finished and its proposed decision is accepted in `docs/decisions.md`; `docs/BACKLOG.md` records watching viewer memory (~430 MiB RSS). Product code never imports from `spikes/`.
- Rules updated: `docs/rules/workflow.md` defines autonomous mode, prompt/content-rule evaluation, spikes and commit-message verification records; `docs/rules/frontend.md` carries the flat-grid-to-isometric projection visual language and Fedora WebKit testing path. Historical verification record archived at `docs/archive/contracts-verification-2026-12.md`.

## Last verified commit and result

- `0c4c140` (with `d207d21`, `a57975b`) — final isometric spike round: independent review PASS, projected geometry zero edge crossings/tile intersections, collision-free labels within 55 px of own edges, attached arrows, 6 spike tests, `tsc --noEmit`, backend compileall and 140 tests; Tauri median 17 ms / p95 17–18 ms, 2–4 dropped of 240–241 frames, ~453 MiB median RSS.
- Rules update changes only rules/docs (`docs/rules/workflow.md`, `docs/rules/frontend.md`, `AGENTS.md`, `docs/CHECKPOINT.md`, archived record); compileall and the 140-test backend suite pass; no code, contracts, prompts or `CLAUDE.md` universal rules changed.

## Open blockers

- No implementation blockers. Product follow-ups: choose a Fedora-compatible WebKit CI path (system WebKitGTK/WebDriver or a supported container), bundle a Vietnamese-capable font, set a viewer memory budget, and generalize spike spacing/plane fitting and label/arrow polish in the real viewer.

## Decisions taken without the maintainer

- None recorded in this session.

## Next task

- Start the local API + React/Tauri viewer build using the accepted Tauri/SVG direction, carrying over spike layout, routing, projection, shapes and tokens and rewriting them under product rules.
