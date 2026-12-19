# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable. Prompt v17 and scene contract v2 (entity-only provenance, legacy v1 accepted) remain in place with deterministic validation, placeholder degradation and recorded offline fixtures.
- CLI adapter interface and detection are in place (`backends/base.py`, `backends/__init__.py`, `backends/opencode.py`): registry detection, validated explicit adapter/model selection with no fallback, doctor integration and `docs/adapters.md` feasibility findings (Claude Code supported with limits; Codex CLI not supported). Backend full suite is 150 offline tests.
- Accepted Tauri/WebKitGTK SVG scene spike and recorded viewer memory (~430 MiB RSS) remain in `docs/decisions.md`/`docs/BACKLOG.md`; historical verification record archived at `docs/archive/contracts-verification-2026-12.md`.

## Last verified commit and result

- `80db4fb` (with `7da63eb`) — independent T2 review PASS (round 1 FAIL fixed in `80db4fb`, round 2 PASS): compileall, 150 offline tests (`tests.test_adapters` adds 10 tests for interface conformance, fake-executable detection found/missing/version failure, unknown adapter/model and no fallback), `pipeline.doctor`, and clean staged diffs; no live provider requests.
- Prior final isometric spike round `0c4c140` (with `d207d21`, `a57975b`) and rules update `3c4f2c3` remain verified.

## Open blockers

- No implementation blockers. Product follow-ups: choose a Fedora-compatible WebKit CI path, bundle a Vietnamese-capable font, set a viewer memory budget, and generalize spike spacing/plane fitting and label/arrow polish in the real viewer.

## Decisions taken without the maintainer

- Renamed the default config key from `[backend].provider` to `[backend].adapter` to match the adapter terminology; legacy `provider` is still read as a fallback. Undo by restoring the old key in `config.toml` and the readers.

## Next task

- Move `## Universal content rules (all subjects)` byte-for-byte from `CLAUDE.md` to `profiles/universal.md`, read it from there with a byte-identical master-prompt test (PROMPT_VERSION stays 17), make `AGENTS.md` the single coding-agent entry file (<=~80 lines), shorten `CLAUDE.md` to a pointer, stop loading it in `opencode.json`, and audit generation isolation for global instructions/config per the queued T2 task.
