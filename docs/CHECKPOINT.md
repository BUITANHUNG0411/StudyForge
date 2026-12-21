# StudyForge checkpoint

## Current state

- **0.4.0 complete: Summary mode is the default** (one fresh whole-lesson tool-free request, prompt v21, 15–20% word target, required visuals, max 2 images), Full mode kept with v20 master-prompt bytes identical; mode/parallel choice, UI Summary/Full and 1|2 parts, reader badge/generate-other, history mode, PSS budgets in `tokens.ui.budgets`.
- **Source-fidelity bug hunt (T2, offline) done on top:** all 53 recorded real responses replay cleanly, 10 false Summary token errors removed without true-positive regressions; `parallel_parts` persisted/reused; budget-stop test added.
- **BAI_02_C_TO_ELF Summary acceptance (2026-12-22, new approved ≤2 requests): FAIL** — installed 0.4.0 at `a6fab7c` run once via installed-app tooling: 2/2 requests (1 validation retry), 339.2 s, reported tokens in 95,933 / out 17,372 / reasoning 25,098 / cache_read 1,024, cost 0.0; both attempts had 32 valid summary blocks (2,271 words = 18.5%, 2 source images) but all 3 scenes each were dropped (`visuals.plain_text` rejects `__...__` symbols as markup [high]; command-like step caption [low]), so final lesson is 1 placeholder block / 0 scenes; sidecar stopped. Evidence: `docs/screenshots/live-0.4.0-c-to-elf/README.md`; findings in `docs/BACKLOG.md`.
- Verification: compileall OK; **250 Python tests OK**; `pipeline.doctor` OK without live probe; live run as above. Independent T2 review: PASS on `5f32b9d` (non-blocking wording notes fixed in follow-up record commit).

## Last verified commit and result

- `a6fab7c1de685068c3ba8e06ed591ad9261ba4c8` — `packaging/install-local.sh` installed **StudyForge 0.4.0** (rollback `9e56ec66b39d` kept); offline installed verification PASS (15 blocks · 1 scene, cold start median 1418.3 ms, peak RSS 632.8 MiB, recent lesson reopened, sidecar stopped). `962e69d` recorded live evidence after it; no code changes since.

## Live Summary verification (approved budgets)

- Old approved ≤10 requests (9 used, 1 unspent): startup done (2 reqs, 19.7% words, 2 scenes, 2 images); vi-gpio done (2 reqs, 2 scenes); maths done (1 req, 2 scenes); c-to-elf done_with_errors (2 reqs; old false token errors then true `OPT` rejection); follow-up provider 503/exit 1 failed. Evidence: `docs/screenshots/live-0.4.0/README.md`.
- New 2026-12-22 approved ≤2 requests (2 used, 0 remaining, 1 validation retry): c-to-elf **FAIL** done_with_errors as above; stopped, no further live requests.

## Open blockers

- Scene plain-text validator false positive on `__...__` linker symbols (needs T2/ownership approval); provider responded normally again (no 503/exit errors in this run).

## Decisions taken without the maintainer

- No prompt, validator, contract, architecture or UI changes made per task scope; newly discovered issues recorded in `docs/BACKLOG.md` only.

## Next task

- Fix the scene `plain_text` double-underscore false positive with regression test; any new live acceptance run needs fresh maintainer approval.
