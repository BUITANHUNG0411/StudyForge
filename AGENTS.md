# StudyForge session entry

Start with `git status`, branch and HEAD, then read `docs/CHECKPOINT.md` and `TASKS.md`. Classify the task by tier (`docs/rules/workflow.md`) before editing; T2 tasks wait for the user’s approval of a short plan. Preserve user changes.

## Where the rules are

- `CLAUDE.md`: product purpose and invariants, and the universal content rules that `pipeline/run.py` parses into the prompt.
- `docs/rules/workflow.md`: tiers, autonomous mode, verification, review, prompt/content-rule evaluation, spikes, commits, README updates.
- `docs/rules/engineering.md`: architecture, contracts, Python, CLI adapters, configuration.
- `docs/rules/security.md`: trust boundaries for lessons, model output, CLI execution, local API, shell and viewer.
- `docs/rules/scene.md`: rules for the isometric scene contract.
- `docs/rules/frontend.md`: React viewer, scene visual language, design tokens, performance on WebKitGTK, accessibility, Fedora UI testing.
- Contract details: `docs/schema.md`, `docs/flow.md`, `docs/input.md`. Decisions: `docs/decisions.md`. Open gaps: `docs/BACKLOG.md`.
- Archive: `docs/archive/contracts-verification-2026-12.md` (historical verification record; per-task verification now goes in commit messages).

## Commands (backend)

Use the existing `.venv` (`--system-site-packages`):

```sh
.venv/bin/python -m pipeline.doctor
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m unittest tests.test_validation -v   # focused module
.venv/bin/python -m compileall -q pipeline backends
.venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md
```

Run static checks, the focused module, then the full suite. Tests are offline and use recorded responses. Recreate `.venv` only with `python3 -m venv --system-site-packages .venv`. Frontend commands will be added here when `ui/` exists.

## Layout

- `pipeline/`: input loading, deterministic prompt assembly, validation, orchestration, events, doctor. No UI code.
- `backends/`: one adapter per CLI. Only `opencode.py` exists today.
- `profiles/`: self-contained subject rules (only `coding.md` exists).
- `samples/`, `tests/fixtures/`: sample lessons, golden output and recorded responses. Keep fixtures outside the ignored `out/`.
- `contracts/`: versioned block and scene JSON Schemas; Python structural validation derives from them.
- `spikes/<name>/`: throwaway experiments answering one stated question, each ending with a `REPORT.md` carry-over list; product code never imports from `spikes/`.
- Planned: `api/` (local HTTP API), `ui/` (React viewer) with `ui/src-tauri/` (Tauri shell).
- Run artifacts go to `out/<lesson-dir>/<timestamp>/`.

## Hard limits

- Never push, rewrite history or run a live (paid) provider request without the user’s explicit approval in this session.
- Never weaken a test, skip a check or report an unrun check as passed.
- Keep secrets, personal lessons, caches, build output and `out/` out of commits.
