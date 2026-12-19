# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable. Prompt v17 and scene contract v2 (entity-only provenance, legacy v1 accepted) remain in place with deterministic validation, placeholder degradation and recorded offline fixtures. Backend full suite is 154 offline tests.
- Agent instructions are consolidated: `AGENTS.md` is the single 77-line coding-agent entry (invariants, tiers, autonomous, prerequisites/commands, layout, rule map), `CLAUDE.md` is a short pointer, `opencode.json` loads neither CLAUDE.md nor `docs/rules/`, and runtime universal content rules live byte-for-byte in `profiles/universal.md` with byte-identical prompt output.
- CLI adapter interface/detection and `docs/adapters.md` remain in place. OpenCode generation isolation sets the documented CLAUDE.md disabling env vars and uses `--standalone`; unavoidable global `~/.config/opencode/AGENTS.md` and global/system config loading is recorded as a risk.
- Accepted Tauri/WebKitGTK SVG scene spike, accepted decisions and backlog notes remain in `docs/decisions.md`/`docs/BACKLOG.md`; historical verification record archived at `docs/archive/contracts-verification-2026-12.md`.

## Last verified commit and result

- `b61ca88` (with `ca9ef65`) — independent T2 review PASS (round 1 FAIL fixed in `b61ca88`, round 2 PASS): compileall, 154 offline tests including 4 agent-instruction tests, byte-for-byte universal rules and 26,214-byte/`330de2c0…` v17 master prompt identity, `AGENTS.md` 77 lines, clean diffs; no live provider requests.
- Prior adapter task `80db4fb` (with `7da63eb`) and isometric spike round `0c4c140` remain verified.

## Open blockers

- No implementation blockers. Isolation risk: OpenCode still merges global `~/.config/opencode/AGENTS.md` and global/system config because no documented setting disables them. Product follow-ups: Fedora-compatible WebKit CI path, bundled Vietnamese-capable font, viewer memory budget, and real-viewer layout/arrow/label polish.

## Decisions taken without the maintainer

- Kept the historical `universal rules (CLAUDE.md)` parenthetical in `profiles/coding.md` so the v17 master prompt stays byte-identical as required; documented as an explicit exception in `docs/DEVELOPMENT.md`. Undo only with an explicit prompt version bump and prompt update.

## Next task

- Start the local API + React/Tauri viewer build using the accepted Tauri/SVG direction, carrying over spike layout, routing, projection, shapes and tokens and rewriting them under product rules.
