# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable. Prompt v18 and scene contract v2 remain in place with deterministic validation, placeholder degradation and recorded offline fixtures. Backend full suite is 174 offline tests.
- Prompt v18 consolidates layers to one rule per place: master prompt is 11,332 chars (down from v17 26,141) with teaching preamble, universal rules (config-derived summary thresholds), coding profile and schema-derived output contract/scene vocabulary; editorial layer and stale/internal coding-profile text are removed, and the language-neutral lead-in plus curated duplicate-rule test are in place.
- Local API `api/` remains in place over `pipeline/` (versioned `contracts/api.v1.schema.json`, bearer token, exact optional CORS origin, background worker/cancellation, sanitized responses). Agent instructions remain consolidated (`AGENTS.md`, `CLAUDE.md` pointer, `profiles/universal.md`). OpenCode isolation risk for global `AGENTS.md`/config remains documented with doctor warning.
- Approved live prompt-v18 evaluation was completed with exactly 14 commands (six eval lessons ×2, vi-gpio ×2; retries disabled; prompt unchanged): all runs had zero validation errors; 04/06 summary expectations kept both runs; scenes kept for 04 run1, 06 run2 and vi-gpio run2 with comparable drops to v16. No v17 live eval records exist.

## Last verified commit and result

- `51a60b0` — independent T2 review PASS: compileall `pipeline backends api`; focused generality/eval/revalidate/replay/prompt-layers 26 tests; full offline suite 174 tests; offline verification of all 14 live evidence runs and expected prompt hash/size; no live requests during review. Live request count for the approved v18 pass was exactly 14.
- Prior local API task `cf0d5ab` (with `a2da4ec`, `a060d6f`), agent-instruction task `b61ca88` (with `ca9ef65`) and adapter task `80db4fb` (with `7da63eb`) remain verified.

## Open blockers

- No implementation blockers. Residual risks: OpenCode global `AGENTS.md`/global config cannot be disabled with documented settings (doctor warns; docs/adapters.md); API typed local paths require source `--development` until packaged native picker integration; prompt-v18 live quality rests on two runs per lesson and occasional scene drops/block-type variation (logged in `docs/BACKLOG.md`). Product follow-ups: Fedora-compatible WebKit CI path, bundled Vietnamese-capable font, viewer memory budget, real-viewer layout/arrow/label polish.

## Decisions taken without the maintainer

- Kept prompt v18 after the 14-run evaluation because validation/scene/summary outcomes are comparable to recorded v16 runs (no clearly worse fidelity); no prompt text changed after the live pass. Recorded in `docs/flow.md`, `docs/BACKLOG.md` and commit message. Undo by reverting prompt layer changes to v17 if a future evaluation shows regression.

## Next task

- Build the React viewer in a Tauri shell using the accepted Tauri/SVG 2.5D direction, carrying over spike layout, routing, projection, shapes and tokens and rewriting them under product rules.
