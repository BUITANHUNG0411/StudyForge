# Workflow

How coding agents plan, verify and hand off work. Product invariants live in `AGENTS.md`; technical rules live in the other files in this folder.

## Pick a tier first

Classify every task before editing and state the tier in your first message. When unsure, take the higher tier.

| Tier | What it covers | Before editing | Verification | Review |
|---|---|---|---|---|
| T0 – trivial | Typos, wording, comments, docs that change no contract | Nothing | Local consistency check; tests only if a parsed file changed | None |
| T1 – normal | Bug fixes, new UI components, new tests, refactors inside one area, a new adapter behind the existing interface | Record branch, HEAD and the baseline test result | Focused tests, then the full suite of every touched stack | Self-review of the staged diff |
| T2 – high impact | Any change to a contract (block schema, scene schema, API, adapter interface), prompt or content rules, security boundaries, CLI invocation, packaging, or work spanning several areas | Send a short plan (goal, files, risks, how it will be verified) and wait for the user’s approval | Everything in T1, plus the end-to-end check below | One fresh, independent review session |

## Every task

1. Start with `git status`, branch and HEAD. Read `docs/CHECKPOINT.md` and `TASKS.md`. Preserve user changes you did not make.
2. Implement only the scoped deliverable. If you find other problems, add them to `docs/BACKLOG.md` instead of fixing them on the side.
3. Never hardcode a sample result, mask a failure, skip a failing test or weaken an assertion to get green.
4. Report results by kind and keep them separate: static checks, unit tests, recorded-response tests, UI tests, live-provider runs, end-to-end. State the commands and counts. A check that did not run is reported as not run, never as passed.
5. Commit verified work locally with focused staging and a concise imperative subject. Inspect the staged diff. Keep secrets, personal lessons, caches, build output and `out/` artifacts out of commits. Never rewrite history or push without the user’s explicit approval.
6. Update `TASKS.md` and `docs/CHECKPOINT.md` when a task starts, finishes or gets blocked. Keep `CHECKPOINT.md` short (at most about 30 lines): current state, last verified commit and result, open blockers, decisions taken without the maintainer, and next task. Put per-task verification details in the commit message body; do not create or extend running verification log files. The historical record is archived at `docs/archive/contracts-verification-2026-12.md`.

## T2 review

Give a fresh session (a different agent or a new session with no shared context) the task goal, the exact commit, the relevant contracts, the acceptance criteria and the exact commands. Ask for PASS or FAIL with reproduced evidence from reading the source, not from your summary. Fix findings, then re-run the full suite on the new commit. If the same failure persists, or quota or prerequisites block verification, mark the task BLOCKED with the evidence and what would unblock it.

## Autonomous mode

Active only when a task explicitly says "autonomous"; it is not the default.

Loop:

1. Implement the scoped work in focused local commits.
2. Run one fresh independent review session on the final commit. The reviewer checks generality, honesty, safety and consistency, and returns PASS or FAIL with reproduced evidence.
3. Fix every finding in a new commit and send it back to the reviewer for re-review; at most 3 review rounds.
4. Record results only after the reviewer returns them. On PASS, update docs with the results as returned, commit, and push without force; stop if `main` is behind or diverged.
5. Finish with one short final report: commits, measurable results, decisions, what was skipped and any risk.

Decision delegation: when you would otherwise ask the maintainer to choose between options, write down the question, the options and the facts that matter (what each option changes, risks, costs, reversibility). Launch a fresh advisor session with only that write-up plus `AGENTS.md` and `docs/rules/`. Ask it to pick one option or propose a better one, judged by: follows the rules; safest and most reversible; keeps the product general (not fitted to one lesson, language or subject); stays inside the task scope; least new dependencies. Follow its pick unless it breaks a rule or a hard stop; if you disagree, run one more fresh session with both arguments and follow that verdict. Record every delegated decision in `docs/CHECKPOINT.md` under "Decisions taken without the maintainer": question, chosen option, reason, how to undo it. Keep going.

Hard stops (always ask the maintainer; never delegate):

- live provider requests or cost beyond what the task approved;
- `sudo`, system package installs, or any change outside the repository;
- downloading or running binaries or libraries from outside the official package managers already approved;
- deleting data, force-pushing, rewriting history, or pushing when `main` is behind or diverged;
- changing `profiles/universal.md`'s "## Universal content rules (all subjects)", `docs/rules/`, contract major versions, or scope beyond the task.

## Prompt and content-rule changes

- Any prompt or content-rule change must first be checked offline against `samples/eval/` with the leakage and generality tests (`tests/test_eval_samples.py`, `tests/test_generality.py`).
- Judge live quality only by repeated runs per lesson. State the number of runs per lesson and the total request count in the plan, and get the maintainer’s approval before running. Never tune a prompt from a single run.
- Every evaluation lesson keeps its expected outcome in `samples/eval/NOTES.txt`. The approved Summary-mode reference shape/length is `samples/eval/embedded-startup/EXPECTED_SUMMARY.md`: use it in tests and docs as the target reference, never in the runtime prompt.

## Spikes

- Spikes live in `spikes/<name>/`, answer one question stated up front, and end when that question is answered.
- Each spike finishes with a `REPORT.md` carry-over list (what carries over and what must be redesigned).
- Product code never imports from `spikes/`; carried-over code is rewritten under the product rules.

## End-to-end check (T2 and before any release)

- Backend: run the Vietnamese sample (`samples/vi-gpio`) through recorded-response revalidation and inspect blocks, order, verbatim code, provenance and logs.
- UI: open the same lesson in the viewer, step through every scene and confirm each AI-generated part shows its marker.
- Live provider runs cost money: run one only when the user explicitly asks in this session.

## Local install after changes

After any change that users can see, or any packaging or dependency change, autonomous tasks must run `packaging/install-local.sh` before the final report and state the installed version and commit it prints. The script builds or reuses the AppImage matching HEAD, installs it under `~/.local/opt/studyforge/` with an `~/.local/share/applications/studyforge.desktop` menu entry and an `~/.local/bin/studyforge` link, keeps the newest AppImage plus one previous for rollback, and refreshes the KDE menu cache; no sudo is used. `packaging/uninstall-local.sh` removes exactly what it created.

## README updates

`README.md` is for non-technical users. Update it in the same commit as any verified change users can see or that changes installation or requirements: new or changed UI, a new input type, a new supported CLI, install or requirement changes, or a removed feature. Refresh screenshots, install steps, what the app does and why it helps. Leave README alone for refactors, tests or internal fixes with no visible effect; put commands, architecture and internal details in `docs/DEVELOPMENT.md`.
