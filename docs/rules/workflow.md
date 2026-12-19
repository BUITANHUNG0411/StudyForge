# Workflow

How coding agents plan, verify and hand off work. Product invariants live in `CLAUDE.md`; technical rules live in the other files in this folder.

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
6. Update `TASKS.md` and `docs/CHECKPOINT.md` when a task starts, finishes or gets blocked. Keep `CHECKPOINT.md` short: current state, last verified commit, open blockers. History belongs in git.

## T2 review

Give a fresh session (a different agent or a new session with no shared context) the task goal, the exact commit, the relevant contracts, the acceptance criteria and the exact commands. Ask for PASS or FAIL with reproduced evidence from reading the source, not from your summary. Fix findings, then re-run the full suite on the new commit. If the same failure persists, or quota or prerequisites block verification, mark the task BLOCKED with the evidence and what would unblock it.

## End-to-end check (T2 and before any release)

- Backend: run the Vietnamese sample (`samples/vi-gpio`) through recorded-response revalidation and inspect blocks, order, verbatim code, provenance and logs.
- UI: open the same lesson in the viewer, step through every scene and confirm each AI-generated part shows its marker.
- Live provider runs cost money: run one only when the user explicitly asks in this session.

## README updates

`README.md` is for non-technical users. Update it in the same commit as any verified change users can see or that changes installation or requirements: new or changed UI, a new input type, a new supported CLI, install or requirement changes, or a removed feature. Refresh screenshots, install steps, what the app does and why it helps. Leave README alone for refactors, tests or internal fixes with no visible effect; put commands, architecture and internal details in `docs/DEVELOPMENT.md`.
