# StudyForge checkpoint — 19 December 2026

The headless Python backend writes validated `blocks.json` as its final output.
Run directories retain source metadata, raw responses, staged assets, logs and
summaries. Saved-response revalidation retains its source-change guard and
makes zero AI requests. The previous app is preserved at tag `qt-final`
(`4427645`). Mascot sprites and the app icon remain in `assets/`.

## Final cleanup initialization

Approved goal: remove stale documentation and asset lifecycle references in
Part A, then retire the legacy diagram output kind with saved-response
compatibility and prompt v10 in Part B. Separate local commits on main; no push.
Baseline HEAD: `677347bcac22420f1530e263d345bea908a3950f`.
The untracked `=3.11` is pre-existing and must remain untouched.
Baseline `python3 -m unittest discover -s tests`: 86 passed, zero failures,
errors or skips. The three previously reported environment failures did not
reproduce; no CLI-dependency test fixes were needed. No live AI requests are authorized.

Part A (`7b7e61d`) is DONE; its post-commit suite also passed all 86 tests. Syntax/import compilation passed; focused
validation: 36 passed; full suite: 86 passed (zero failures/errors/skips).
Doctor: all five checks passed. Offline copied vi-gpio revalidation: 16 blocks,
zero AI requests, original/copy evidence unchanged; code, order and provenance
validated. Expected warnings: absent source hash/image and six dropped summaries.
README wording reflects the preserved old app. Part A left universal rules unchanged.
The exact grep gate passes on a clean tracked-file snapshot (only the allowed
tag references and test example URLs). On this working directory, ignored
`.venv/` dependencies and historical `out/` artifacts also match; they are
preserved, not part of either commit. No live provider/end-to-end generation ran.


Part B implementation: prompt v10 emits embedded/reference diagrams only.
Legacy drawings become captioned references with unchanged ID/provenance and a
logged warning in validation and revalidation. Two new regression tests cover
recorded vi-gpio replay, zero requests, immutable evidence and mandatory checks.
Existing prompt-version and exact warning-count assertions reflect the new
contract; no CLI-dependency fixes were needed. Initial cumulative testing found
two expected warning-count mismatches (six became seven); assertions now require
the extra conversion warning and retain all six summary-drop checks.
Compilation passed; focused validation/revalidation/events/replay: 58 passed;
full suite: 88 passed, zero failures/errors/skips. Copied-fixture offline replay
produced 16 valid blocks with unchanged order, verbatim code and provenance,
the legacy diagram converted and warning logged, zero AI requests. Temporary
verification artifacts are removed by the test harness. README describes
caption-only text-described diagrams.

Part B moved IMPLEMENTED → REVIEWING → REGRESSION → DONE. Independent native
sessions `/root/review` (source inspection + 58 focused tests) and
`/root/regression` (source inspection + 37 validation tests + 88 cumulative tests)
returned PASS on immutable tree `8d5c8d9b4f9e6232eb535be5619564c32492e57c`.
Only task/checkpoint handoff text changed after that reviewed tree.

Verification commands:
- `.venv/bin/python -m compileall -q pipeline backends tests`: passed.
- `.venv/bin/python -m unittest tests.test_validation tests.test_revalidate tests.test_events tests.test_replay`: 58 passed.
- `python3 -m unittest discover -s tests`: 88 passed, zero failures/errors/skips.
- `.venv/bin/python -m pipeline.doctor`: five checks passed in both parts.
- `PYTHONPATH=. .venv/bin/python /tmp/studyforge_offline_check.py`: temporary
  copied-fixture revalidation, 16 validated blocks and zero AI requests.
  The committed `tests.test_revalidate` regression reproduces compatibility,
  warning persistence and evidence preservation without that temporary script.

The exact grep gate also passed against an archive of the reviewed tree, with
only permitted tag/example-URL matches. Existing ignored local artifacts remain
untouched. No live provider or live end-to-end generation was requested or run;
new prompt teaching quality remains unverified. No push. The pre-existing
untracked `=3.11` is excluded from both commits.
