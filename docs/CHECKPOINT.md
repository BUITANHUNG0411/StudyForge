# StudyForge checkpoint — 19 December 2026

## Documentation alignment (current task)

T0 documentation-only task on `main`, baseline `a5510492f74028080b844704babe2bfadd4e9937`;
baseline working tree clean. Status: DONE (documentation alignment only).
Scope: failure policy, heading behavior, configuration ownership and budget checking.
Code inspection found no parent-heading insertion in either generation or
revalidation, and only legacy-diagram conversion rather than general visual
failure degradation. Docs distinguish requirements from current behavior;
the visual implementation gap is recorded in `docs/BACKLOG.md`.
Verification: `.venv/bin/python -m compileall -q pipeline backends` passed;
focused `tests.test_validation`: 37 passed; full offline suite: 88 passed,
zero failures/errors/skips. Universal content rules are byte-identical (4459 bytes).
Only Markdown files changed; no code, tests or config changes. README remains
accurate because runtime behavior and requirements did not change. No live AI
requests, UI/end-to-end run or push. Local commit subject:
`Align docs on failure policy, headings, config and splitting`.
Further broad contradiction sweeps are out of scope; record incidental findings
under “Doc consistency” in the backlog.

The headless Python backend writes validated `blocks.json` as its final output.
Run directories retain source metadata, raw responses, staged assets, logs and
summaries. Saved-response revalidation retains its source-change guard and
makes zero AI requests. The previous app is preserved at tag `qt-final`
(`4427645`).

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


## Architecture-rule tidy-up

Goal: align security/workflow/input/runtime documentation with the implemented
headless backend and remove unused settings, with no behavior change.
Branch: main; baseline: `5ad0f1babe1c4ff12b9d3efa2ebbfc8eeefc8d39`.
Initialization continues under this session's existing approval. Baseline
compilation passed; focused validation: 37 passed; cumulative suite: 88 passed,
zero failures/errors/skips. Existing untracked `=3.11` remains untouched.
Status: DONE. No live AI requests; one local documentation commit, no push.
Confirmed the removed settings had no readers in `pipeline/` or `backends/`.
Security rules now describe fixed-layer prompt assembly and configured leak
checking. README policy has one authoritative section; other locations point
to it. Inputs and runtime documentation describe local loading and OpenCode;
repository fetching, splitting and caching are explicitly deferred.

Verification after edits:
- `.venv/bin/python -m compileall -q pipeline backends`: passed.
- `.venv/bin/python -m unittest tests.test_validation`: 37 passed.
- `python3 -m unittest discover -s tests`: 88 passed, zero failures/errors/skips.
- `.venv/bin/python -m pipeline.doctor`: all five checks passed.
- Both tracked-file grep and recursive working-directory grep (excluding Git
  internals) found no removed-setting or obsolete-task references.
- Universal content rules match the baseline byte for byte; the reserved
  job-queue setting and its comment are unchanged. `git diff --check` passed.

Local consistency checks apply to this documentation-only correction under
`docs/rules/workflow.md`; no independent functional-change sessions were needed.
README remains accurate: no user-visible behavior, installation or requirements
changed. No live provider/end-to-end generation ran. Runtime source and tests
are untouched.

## Headless repository cleanup

Goal: remove remaining UI resources and stale documentation; preserve the reusable
backend and all lesson data. Initialization explicitly approved.
Branch: main; baseline HEAD: `d4c860dd0a604944e613796e73fa2580f64b3a84`.
Baseline compilation passed; focused validation: 37 passed; full suite: 88 passed,
zero failures/errors/skips. The only initial untracked file was `=3.11`,
authorized for deletion in this task, superseding earlier preservation notes.
Status: DONE. No live AI requests; one local commit, no push.
Removed obsolete UI resources and their documentation references, plus `=3.11`.
Ignored legacy build output and bytecode were moved outside the repository to
`/tmp/studyforge-obsolete-builds-xat58k49` to preserve them while clearing the recursive gate.

Verification after cleanup:
- `.venv/bin/python -m compileall -q pipeline backends`: passed.
- `.venv/bin/python -m unittest tests.test_validation -v`: 37 passed.
- `.venv/bin/python -m unittest discover -s tests -v`: 88 passed,
  zero failures/errors/skips, matching the 88-test baseline.
- `.venv/bin/python -m pipeline.doctor`: all five checks passed.
- `tests.test_revalidate.RevalidateTests.test_legacy_diagram_fixture_validates_and_revalidates_as_reference`:
  passed independently; copies the recorded Vietnamese fixture, validates 16
  blocks, checks schema/code/provenance and persisted warnings, preserves original
  and copied evidence, and asserts zero provider calls and zero request counts.
- Recursive requested grep: only permitted lesson-resource references remain.
- Protected tracked paths unchanged; universal content rules byte-identical.
- `git diff --check`: passed. README reviewed: already describes the headless
  checkout and archived app accurately, with no obsolete resource references.

This removes unused resources without runtime behavior changes; local consistency
and offline regression checks apply. No live generation was run.
