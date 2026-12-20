# StudyForge checkpoint

## Current state

- Lesson splitting is implemented for every lesson (`pipeline/splitting.py`, config `[flow].split_min_chars = 9000`, `split_max_chars = 20000`): deterministic heading-based ordered parts, small-chapter merging, recursive split of oversized chapters at the next heading level, same master prompt v20 per part with lesson title/outline context and only that part's source/assets; per-part context budget check; parts run concurrently up to `max_parallel_generate = 2`.
- Per-part total timeout `stage2_part_timeout_s = 1200` replaces the removed idle timeout (OpenCode can stay silent while generating). Failed validation or timeout retries only that part once with validator feedback; a second failure inserts a clearly marked localized placeholder (heading + first cause), keeps other parts, finishes with summary `done_with_errors` / API `succeeded_with_errors` + `failed_parts`, and the reader can re-run only failed parts via `POST /runs/<run_id>/retry-failed-parts` reusing successful part records after source-hash/split checks. Security/input/process failures still stop the run.
- Parts are concatenated in source order, block/scene IDs renumbered deterministically (`b1..`, `s1..`), and the merged whole-lesson gate runs headings/order/restoration, provenance, schema, visuals, summaries and URLs plus final renumber/warning remap. API contracts/types include `part_state`, `failed_part`, part progress fields and new status/result fields; run screen shows `n of m parts`, per-part states/elapsed and completed-with-errors; reader shows failed banner/placeholder and retry action. App version bumped to 0.3.0 (Cargo.toml/README/packaging verifier); prompt master bytes/version stay v20. Docs/rules, AGENTS.md, flow/input/schema/adapters/DEVELOPMENT/README/BACKLOG updated; run-screen running screenshots refreshed.
- Offline verification: compileall OK; 217 Python tests OK (incl. new splitting/parallel/retry/timeout/cancellation/merge/retry-failed-parts API/persisted tests with fake adapters and round 1 review regressions); generated UI types in sync; typecheck, 57 Vitest, 17 Playwright Chromium e2e and production build OK. Historical installed-app follow-up (0.2.0) remains recorded in git history and `docs/screenshots/live-0.2.0/`.

## Last verified commit and result

- Independent T2 round 1 on `6a98678` returned FAIL with 7 findings (placeholder ancestor heading order, unredacted part-record errors, split revalidation raw copy, stale running elapsed in progress events, substring source/asset filtering, missing part records on fatal/cancel/merge failure, flaky summary selection); all fixed with regression tests in the follow-up commit, which awaits round 2 review, local install and approved live verification (BAI_02_C_TO_ELF and BAI_04_STARTUP, budget <=12 requests incl. retries). Prior verified commit `e5cb4b8` recorded the 0.2.0 follow-up (198 Python tests, 55 Vitest, 16 Playwright, independent review PASS).

## Open blockers

- No implementation blockers. Local live verification needs the reference machine desktop stack (WebKitWebDriver/tauri-driver, native picker, real signed-in OpenCode CLI); <=12 provider requests are approved for exactly one run of each of the two lessons through the installed app.

## Decisions taken without the maintainer

- Split defaults `split_min_chars=9000`, `split_max_chars=20000` produce 4 deterministic parts for BAI_02_C_TO_ELF and 2 for BAI_04_STARTUP, bounding worst-case retries (6 initial + 6 retries) to the approved 12 requests; `stage2_part_timeout_s=1200` keeps the generous total limit per part without an idle timer; `max_parallel_generate=2` default unchanged.
- Bumped app version to 0.3.0 for the user-visible feature/packaging change (previous 0.2.0 install had no live success); undo by reverting `ui/src-tauri/Cargo.toml`, matching `Cargo.lock` line, README/DEVELOPMENT version mentions and `packaging/verify_installed.py` default AppImage name.
- Failed-part placeholders are schema-v2 `note` blocks (`provenance: ai-generated`, section heading as `title`, localized section-not-generated text with first cause) listed in `failed_parts` with `block_id`; retry endpoint takes no body and reuses stored adapter/model/part records after hash checks, returning a new queued run.

## Next task

- Run fresh independent T2 review on the implementation commit; fix findings and re-run full suite. Then run `packaging/install-local.sh`, offline installed verification, and the two approved live runs through the installed app (`verify_live.py --only c-to-elf --lesson samples/eval/embedded-c-to-elf/BAI_02_C_TO_ELF.md` and `--only startup --lesson samples/eval/embedded-startup/BAI_04_STARTUP.md`), record results/screenshots with prompt v20 per-part size/scenes, update TASKS/CHECKPOINT and install the final HEAD.
