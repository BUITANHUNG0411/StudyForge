# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable. Scene contract v2 and prompt v18 remain in place; backend full suite is 182 offline tests.
- Scene validation now fills only missing constant discriminators (`kind: "scene"`, unambiguous `schema_version: 2`) with one info warning per fill before schema validation; nothing else is repaired and any other error still drops the scene (`docs/rules/scene.md`). Recorded v16/v18 03 scenes lacking kind keep that fill warning and still drop for their other errors.
- Deterministic profile selection (`stages.select_profile`, no AI): `coding` for fenced code lines, inline shell commands matching coding `command_words`/`$ ` lines, or non-`.md` source files beside the lesson; otherwise `general` (`profiles/general.md`, core-only `general.scenes.v1.json`, no-command/no-silent `general.rules.v1.json`). `profile`/`profile_reason` are recorded in prompt step events and `summary.json`; expected profiles are in `samples/eval/NOTES.txt` and tested. Recorded v18 06 validates under general with its scene kept.
- Prompt-v19 rebuild was implemented and live-evaluated with exactly 14 separate commands (six eval lessons ×2, vi-gpio ×2; retries disabled; prompt unchanged) but failed the keep criterion: 06 run1 malformed closing delimiter gave one validation error (`parse error: Extra data: line 2 column 1 (char 6771)`), 06 summaries kept 1/2 vs v18 2/2, scenes kept 3/14 equal. Part B prompt text was reverted to v18; coding master prompt is 11,332 chars byte-identical to recorded v18 (general layers 8,843 chars), `PROMPT_VERSION` 18; v19 failure evidence remains under `out/`.
- Local API `api/` remains in place over `pipeline/`; agent instructions remain consolidated. OpenCode isolation risk for global `AGENTS.md`/config remains documented with doctor warning.

## Last verified commit and result

- `e51f18b` — independent T2 review PASS: compileall `pipeline backends api`; focused 41 tests; full offline suite 182 tests; coding prompt 11,332 chars byte-identical to recorded v18; general master 8,843 chars; 14 v19 live evidence runs verified offline; no live requests during review. Approved live request count for the v19 trial was exactly 14.
- Prior prompt-v18 verification at `116d257` (implementation `51a60b0`), local API `cf0d5ab`, agent-instruction `b61ca88` and adapter `80db4fb` tasks remain verified.

## Open blockers

- No implementation blockers. Residual risks: prompt v19 live quality failed its keep criterion and was reverted (v18 live quality still rests on two runs per lesson; occasional scene drops/block-type variation and one malformed-delimiter observation logged in `docs/BACKLOG.md`); OpenCode global `AGENTS.md`/global config cannot be disabled with documented settings (doctor warns; `docs/adapters.md`); API typed local paths require source `--development` until packaged native picker integration. Product follow-ups: Fedora-compatible WebKit CI path, bundled Vietnamese-capable font, viewer memory budget, real-viewer layout/arrow/label polish.

## Decisions taken without the maintainer

- Reverted the prompt-v19 rebuild to v18 per the task's explicit keep condition because validation errors did not stay at zero and 06 summary expectations held less often than v18; Part A (constant fills, general profile, deterministic selection) and its tests were kept. Undo by re-applying the v19 prompt rebuild only after a new approved repeated live evaluation.

## Next task

- Build the React viewer in a Tauri shell using the accepted Tauri/SVG 2.5D direction, carrying over spike layout, routing, projection, shapes and tokens and rewriting them under product rules.
