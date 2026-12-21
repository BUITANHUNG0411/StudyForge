# StudyForge checkpoint

## Current state

- **0.4.0 complete: Summary mode is the default** (one fresh whole-lesson tool-free request, prompt v21, 15–20% word target, required visuals, max 2 images), Full mode kept with v20 master-prompt bytes identical. Mode/parallel choice recorded with runs; UI selects Summary/Full and 1|2 parts (remembered); reader badge + generate-other; history shows mode; PSS budgets in `tokens.ui.budgets`.
- **Source-fidelity bug hunt (T2, offline) done on top:** replaying all 53 unique recorded real responses plus property tests over every sample lesson found and fixed the token-check family — Vietnamese diacritic slicing (`m/bi`, `o/ra`), stripped leading dots (`.isr_vector`), grouped numbers (`436,000`), trimmed trailing punctuation (`80000ec:`) — and the `exact_source_sentence` markup asymmetry; `parallel_parts` is now persisted and reused for persisted generate-other/retry; the oversized-lesson budget stop has its test. Replay before/after: exactly 10 false Summary token errors removed, every true positive and all 44 recorded Full-mode responses unchanged.
- Verification: compileall OK; **250 Python tests OK** (9 property/regression tests new); UI verified at da3ebac (58 Vitest, 22 Playwright, typecheck, generated types) with no `ui/` or `contracts/` file changed since; cargo 3 OK (unchanged). Independent T2 review: round 1 **PASS** on `da3ebac` (4 non-blocking: 2 fixed, 2 BACKLOG), round 2 **PASS** on `9e56ec6` (3 non-blocking: 1 commit-message attribution note, 2 recorded in BACKLOG).

## Last verified commit and result

- `9e56ec66b39d13debb7c601744f19905c1fdbe4d` — `packaging/install-local.sh` installed **StudyForge 0.4.0** (rollback AppImage at `da3ebac4fa8c` kept); offline installed verification PASS (15 blocks · 1 scene, cold start median 1426.0 ms, peak RSS 628.2 MiB, recent lesson reopened, sidecar stopped).

## Live Summary verification (approved ≤10 requests)

- **Recorded (9 used, 1 unspent):** startup done (2 reqs, 19.7% words, 2 scenes, 2 images); vi-gpio done (2 reqs, 2 scenes); maths done (1 req, 2 scenes, general profile); c-to-elf **done_with_errors** (2 reqs; attempt 0 hit the now-fixed false token errors, attempt 1 a true `OPT` rejection → placeholder, re-runnable). Evidence: `docs/screenshots/live-0.4.0/README.md` + screenshots.
- **Pending:** the DeepSeek provider returned 503 `inference_failure` (21:05 stall) and `exit 1` again on the 21:14 re-run, so a clean live c-to-elf Summary re-run was not spent; re-run it through the installed app when the provider is healthy (1 request + at most 1 validation retry fits the unspent budget).

## Open blockers

- Provider availability only (above). No implementation blockers.

## Decisions taken without the maintainer

- Hunt fixes live in the shared validators, so Full-mode validation changes only through them; recorded responses stay byte-identical (replayed), Full prompt bytes untouched.
- Non-fixed observations recorded in `docs/BACKLOG.md` (scene slash-compound strictness, embedded scene shortcut in pipeline core, stats-only `_source_technical_tokens` slicing, link-wrapped exact captions, en-dash boundary softness) — all low severity.
- Commit `55f9275`'s message lists the budget-stop test among its changes; that test actually landed in `98e28d1` (staging slip, both commits verified green).

## Next task

- When the provider is healthy: one clean live c-to-elf Summary run through the installed app; then prompt/content BACKLOG items.
