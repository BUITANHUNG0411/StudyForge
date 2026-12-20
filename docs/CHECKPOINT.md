# StudyForge checkpoint

## Current state

- Lesson splitting runs for every lesson (`pipeline/splitting.py`, `[flow].split_min_chars = 9000`, `split_max_chars = 20000`): deterministic heading-based ordered parts, tiny-chapter merging, recursive splitting of oversized chapters at the next heading level, per-part context-budget check, and the same master prompt v20 per part with lesson title/outline context and only that part's parsed-reference/path-boundary source content and assets; parts run concurrently up to `max_parallel_generate = 2`.
- Per-part total timeout `stage2_part_timeout_s = 1200` replaces the removed idle timeout (OpenCode streams nothing until the model finishes). A failed validation or timeout retries only that part once with redacted validator errors as feedback (timeout retries the same part prompt); a second failure inserts source headings in source order + a clearly marked localized placeholder (heading and first cause), keeps all other parts, marks summary `done_with_errors` / API `succeeded_with_errors` + `failed_parts`, and lets the reader re-run only failed parts via `POST /runs/<run_id>/retry-failed-parts` reusing successful part records and copied raw responses after source-hash/split checks. Security/input/process failures stop the run; part records are redacted and persisted immediately on fatal/cancel/merge-failure paths.
- Merge concatenates parts in source order, anchors failed placeholders under restored source headings, runs the whole-lesson gate (headings/order/restoration, provenance, schema, visuals, summaries, source URLs), then renumbers blocks/scenes deterministically (`b1..`, `s1..`) and remaps scene/failed-part references and warnings. API contracts/types include `part_state`, `failed_part`, part progress fields and new status/result fields; run screen shows `n of m parts`, per-part states/elapsed and completed-with-errors; reader shows failed banner/placeholder and retry action. App version is 0.3.0; prompt master bytes/version stay v20. Docs/rules, AGENTS.md, flow/input/schema/adapters/DEVELOPMENT/README/BACKLOG/run-screen screenshots updated; split revalidation copies raw part responses and works repeatedly.
- Verification: independent T2 review PASS round 2 on `37189fc` (round 1 findings all fixed and reproduced; two low non-blocking notes fixed in `9b23166`); compileall OK; 217 Python tests OK; generated types synced; typecheck, 57 Vitest, 17 Playwright Chromium e2e, production build OK. `packaging/install-local.sh` built/installed StudyForge 0.3.0 at `9b23166`; `packaging/verify_installed.py` offline installed flow PASS (15 blocks/1 scene, cold-start median 1092.8 ms, peak RSS 628.5 MiB, recent lesson reopened, sidecar stopped). Approved live verification through the installed app used 6/12 requests, 0 retries, 0 failed parts, prompt v20 embedded, both sidecars stopped: BAI_02_C_TO_ELF 4 parts 726.4 s (per-part 146.4/391.9/447.4/333.4 s, prompt sizes 47,747/40,557/42,645/33,890, tokens input 83,005 output 36,274 reasoning 122,049 cache_read 7,552, 288 blocks, 3 scenes kept/3 dropped); BAI_04_STARTUP 2 parts 444.9 s (per-part 394.2/444.2 s, prompt sizes 34,079/32,563, tokens input 32,327 output 27,694 reasoning 72,442 cache_read 7,040, 202 blocks, 5 scenes kept/2 dropped); evidence `docs/screenshots/live-0.3.0/`.

## Last verified commit and result

- `37189fc` independent T2 review PASS round 2; `9b23166` fixes the two low non-blocking residual notes (dot-suffix source-name boundary; reused retry raw/record copy) and is the code commit for the installed 0.3.0 AppImage and live verification above (217 Python tests OK, 57 Vitest, 17 Playwright, production build OK). The live evidence/record commit follows.

## Open blockers

- No implementation blockers. Local only: old system RPM `studyforge-0.1.0-1.fc45.noarch` remains until maintainer runs `sudo dnf remove studyforge` (desktop entry shadows it).

## Decisions taken without the maintainer

- Split defaults `split_min_chars=9000`, `split_max_chars=20000` yield 4 parts for BAI_02_C_TO_ELF and 2 for BAI_04_STARTUP, bounding worst-case retries to the approved 12 requests; `stage2_part_timeout_s=1200` total per part with no idle timer; `max_parallel_generate=2`.
- Bumped app version to 0.3.0 for the user-visible feature/packaging change; undo by reverting `ui/src-tauri/Cargo.toml`, its `Cargo.lock` line, README/DEVELOPMENT mentions and `packaging/verify_installed.py` default AppImage name.
- Failed-part placeholders are schema-v2 `note` blocks (`provenance: ai-generated`, section heading as `title`, localized section-not-generated text, first cause) after inserted source headings in source order, listed in `failed_parts` with `block_id`; retry endpoint takes no body and reuses stored adapter/model/part records/raw copies after hash checks, returning a new queued run. Non-blocking review notes fixed in `9b23166` per prior record-commit pattern.

## Next task

- None queued for this session; live verification used 6/12 approved requests and all requested deliverables are complete.
