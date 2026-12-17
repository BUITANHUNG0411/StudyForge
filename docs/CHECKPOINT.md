# Session checkpoint — 17 December 2026

**Milestone M1, desktop application. M1-A is DONE. M1-B is BLOCKED on live-provider verification.** Branch `main`. The implementation commit is `da1fcd2149d42922a08dca4fa9d6e27bd0d4c189`, based on `47f2e8e`. Its tree is `e99a1638465733edb30ed36e7e70f27f2177f089`, the exact revision independently reviewed and regression-tested. The following checkpoint commit changes documentation only. No desktop task has started.

## What passed

| Gate | Evidence |
|---|---|
| M1-A callable doctor and event stream | Commit `984d4ee`, tree `f6f4859`. Independent review and regression passed. Nine tests and 17 doctor rows passed. A real Claude run built a two-page Vietnamese PDF with nine ordered blocks. See `out/vi-gpio/20261217-162136-8ypme6eh/` and the M1-A task ledger. |
| M1-B source and mocked integration | Fresh review `/root/b_hint_recheck` passed on the exact implementation tree. Its two-lesson fixture checked snapshot stability across source changes, same-named source files, staged paths, metadata and Stage 1 extension hints. The provider and renderer were stubbed in this fixture. |
| M1-B cumulative regression | Separate session `/root/b_regression` passed `git diff --cached --check`, external-cache `python -m compileall -q pipeline backends render tests`, import checks, `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m unittest discover -s tests -v` (19/19) and `.venv/bin/python -B -m pipeline.doctor` (17/17). Doctor included authenticated login and a real XeLaTeX trial. |
| M1-B recorded-response CLI and real rendering | In an archive of the exact tree, the verifier ran `python -m pipeline.run samples/vi-gpio/lesson.md` using a temporary CLI fixture replaying historical replies, real rsvg and XeLaTeX. It inspected both A4 pages, all nine ordered manifest entries, matching source listings and SVG, the missing-image placeholder and visible generated-diagram marker. A two-lesson folder run produced distinct PDFs in order. Temporary sample: `/tmp/studyforge-b-regression.Eb0zXBFg/tree/out/vi-gpio/20261217-163333-8u4b4__y/lesson.pdf`. |

Earlier reviews failed on Markdown reference and literal handling, directory-entry bounds, ambiguous nested metadata, a linked-source name collision and missing source extensions in Stage 1. The implementation and regression fixtures were corrected. The exact-tree review supersedes those failures. Both final independent sessions returned their results. No implementation or verifier remains in flight.

## What remains

During M1-B development the real sample completed Stage 1, then Stage 2 exited 1 without a PDF. See `out/vi-gpio/20261217-162726-92fosu18/logs/run.log`. A separate authenticated Claude CLI probe reported its five-hour limit and a reset at **17:30 Asia/Bangkok on 17 December 2026 (10:30 UTC)**. This was the provider's estimate. Codex quota was reported as approaching its limit by the owner; no Codex reset time is known.

The final implementation still needs a successful real-provider sample and inspection. The prior live failure occurred on an earlier M1-B revision. Desktop runtime, Qt tests/screenshots and M1-C onward remain unstarted. M1-C provider safeguards and M1-D renderer confinement remain open. The accepted flat schema, required diagram caption and other owner decisions are recorded in the specifications.

## Resume

1. Inspect Git status and HEAD. Confirm that implementation paths match `da1fcd2` and that no other session owns the task. The local `.venv` contains the loader dependencies. For another checkout use the installation commands in README.md.
2. After the reported reset, run the remaining **live** check from the repository root with the authenticated local Claude CLI on the normal PATH:
   ```sh
   PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md
   ```
   Inspect the new run's logs, prompt, blocks, staged SVG, manifest and PDF. Verify block order, exact code and terminal input, visible non-source markers, Vietnamese rendering and the missing-photo placeholder. Record the run path and outcome. If quota persists, retain BLOCKED and record the updated provider diagnostic. If implementation must change, debug with a regression fixture and obtain fresh review/regression on the changed revision.
3. Reuse the completed exact-tree evidence above. Once the outstanding live gate passes, update README, TASKS and this checkpoint, close M1-B, then start M1-C in task order. Keep Stage 2 tool-free, enforce mandatory validation and preserve unsafe-SVG rejection.

## Update — M1-C deterministic work (17 December 2026)

M1-B stays BLOCKED (Claude 5-hour limit, reset 17:30 Asia/Bangkok). M1-C was implemented in separate commits `4f1fdcc`, `33b1d17`, `140f7aa` and a pyc-untracking commit on top of `da1fcd2` (M1-B code paths unchanged except shared validator and backend). 36 tests and 17 doctor rows pass. Fresh review found five gaps, all fixed and rechecked by a second fresh review. Known heuristics: language fidelity uses a diacritic check; first-line indentation of a code block is not enforced.

Resume: run the live gate `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md` on HEAD. If it passes, inspect the PDF, mark M1-B and M1-C DONE, then M1-D. If it fails for validation reasons, debug with a regression fixture. M1-D onward depends on M1-C acceptance, so it is not started.

## PAUSED by owner — 17 December 2026, 17:16 Asia/Bangkok

All work stopped on the owner's instruction. Nothing resumes automatically. HEAD is the commit that records this pause, on top of `f5c33b7`; no uncommitted implementation changes exist. The scheduled retry timer and both review subagents were terminated. No live Claude run was made after the quota failure.

Outstanding gates: M1-B live-provider run (BLOCKED, quota reset reported for 17:30 Asia/Bangkok) and M1-C live run on the integrated revision. M1-D onward is not started.

Known weaknesses: language fidelity is a diacritic heuristic; first-line indentation of code blocks is not enforced; early stop on repeated errors can shorten retries; the provider timeout kill has no dedicated test; the second M1-C review read the diff and test names but not every test body.

Resume only when the owner says so: check `git status`/`git log`, then run `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md`, inspect the PDF per the sections above, then mark M1-B and M1-C DONE and start M1-D.

## Takeover correction — 17 December 2026

Owner resumed autonomous Codex-only development. Baseline: clean main at
1b444e67de8c03aeb9f461f2925edede92824abe. Self-review replaces independent
review per owner instruction; no independent review is claimed.

Corrected code matching to require complete lines, preserving first-line
indentation and trailing spaces. Malformed enum/source/output types now return
validation errors rather than raising incidental exceptions. Added mocked
provider timeout/interruption kill-and-reap tests. Corrected the stale provider
failure integration mock from subprocess.run to Popen; it previously failed to
isolate the real adapter. Final regression: `.venv/bin/python -B -m unittest
discover -s tests -q`: 40 tests passed. Targeted validation/backend/input suite:
31 passed. Live provider and fresh PDF inspection were not verified in this
pass. Language detection remains heuristic. M1-D and desktop remain TODO.
