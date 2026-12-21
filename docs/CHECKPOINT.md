# StudyForge checkpoint

## Current state

- **0.4.0 complete: Summary mode is the default** (one fresh whole-lesson tool-free request, prompt v21, 15–20% word target, required visuals, max 2 images), Full mode kept with v20 master-prompt bytes identical; mode/parallel choice, UI Summary/Full and 1|2 parts, reader badge/generate-other, history mode, PSS budgets in `tokens.ui.budgets`.
- **Source-fidelity bug hunt (T2, offline) done on top:** all 53 recorded real responses replay cleanly, 10 false Summary token errors removed without true-positive regressions; `parallel_parts` persisted/reused; budget-stop test added.
- **Scene plain-text dunder false positive fixed (T2, offline):** commits `348415a`, `2b43e8f`; `visuals.plain_text` accepts source-grounded `__...__` identifiers (inner separator/digit or literal non-Markdown/fenced/inline/indented code context) while rejecting Markdown emphasis even in raw source; all callers pass source context; 5 regression tests; compileall + **255 Python tests OK**; both saved c-to-elf prompt-v21 attempts replay with 0 errors, 32 blocks, 2,271 words (18.5%), 2 source images, 2 scenes kept / 1 command-like placeholder and offline E2E `done` without part placeholder; 53 recorded responses replay only 2 expected false-positive recoveries (true `OPT`/parse/schema errors preserved); vi-gpio revalidation 0 requests; independent T2 review PASS on `348415a`, follow-up PASS on `2b43e8f`; zero live provider requests.
- **BAI_02_C_TO_ELF live acceptance (2026-12-22, 2/2 approved requests): FAIL at the time** — both attempts had 32 valid summary blocks but all 3 scenes dropped by the now-fixed `__...__` false positive, leaving a 1-block placeholder; evidence `docs/screenshots/live-0.4.0-c-to-elf/README.md`; no new live re-run (zero-request budget for the fix task).

## Last verified commit and result

- `2b43e8f72017bf349fb55520122350ad52b122cc` — validator fix verified (compileall, 255 tests, replays/E2E); `packaging/install-local.sh` installed **StudyForge 0.4.0** at this commit (rollback AppImage `a6fab7c1de68` kept); installed-app UI verification not rerun in this validator-only task.

## Live Summary verification (approved budgets)

- Old approved ≤10 requests (9 used, 1 unspent): startup/vi-gpio/maths done, c-to-elf done_with_errors then provider 503/exit 1 failed; evidence `docs/screenshots/live-0.4.0/README.md`.
- 2026-12-22 approved ≤2 requests (2 used, 1 validation retry): c-to-elf FAIL at the time due the now-fixed `__...__` false positive; offline replay of both saved attempts passes after the fix; no further live requests.

## Open blockers

- None for the validator fix; command-like caption strictness and missing per-scene drop warnings remain low-severity BACKLOG observations.

## Decisions taken without the maintainer

- Fix accepts source-grounded dunder identifiers via inner separator/digit or literal code context; residual prose heuristic tradeoff recorded in BACKLOG; no prompt/contracts/UI/required-scene/command-like policy changes.

## Next task

- Address remaining low BACKLOG observations or run a fresh approved live c-to-elf Summary acceptance (needs new approval; zero budget here).
