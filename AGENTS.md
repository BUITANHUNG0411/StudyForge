# StudyForge session entry

Start with Git status, branch and HEAD, then read [the checkpoint](docs/CHECKPOINT.md) and [task graph](TASKS.md). Establish the task's baseline before editing. Preserve user changes. Implementation starts only after explicit approval of initialization.

## Commands

Use the existing `.venv` (`--system-site-packages`) and system TeX/sandbox tools:

```sh
.venv/bin/python -m pipeline.doctor
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m unittest tests.test_validation -v   # focused module
.venv/bin/python -m compileall -q pipeline backends render desktop
.venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md
.venv/bin/python -m desktop
.venv/bin/python prototype/main.py
.venv/bin/python prototype/capture.py
```

Run syntax/import checks, the focused test module, then the cumulative suite. Tests are offline/mocked-provider; renderer and desktop tests still need the real TeX, font, `bwrap`, `prlimit` and Qt packages. Use `python3 -m venv --system-site-packages .venv` only to recreate `.venv`. Keep fixtures outside ignored `out/`.

## Layout and boundaries

- `pipeline/`: input loading, Stage 1 prompt assembly, validation, orchestration, events, doctor. Must not import Qt.
- `backends/opencode.py`: the only AI adapter. Runtime is OpenCode CLI with the paid model in `config.toml` (`[backend].model`), tool-free fresh sessions and NDJSON `--format json` parsing. No fallback provider or hidden AI calls.
- `render/`: LaTeX/XeLaTeX via `latexmk`, native converters and the mandatory Linux bubblewrap sandbox.
- `desktop/`: PySide6/QML shell and one QThread worker; imports pipeline, never the reverse. QML imports nothing from `pipeline/`.
- `profiles/`: self-contained subject rules (only `coding.md` exists). `prototype/`: isolated QML UX mock; imports no production code and must not be integrated without approval.
- Run artifacts go to `out/<lesson-dir>/<timestamp>/` (prompt, blocks, summary, manifest, logs, PDF).

## Constraints

- `CLAUDE.md` holds product invariants; `pipeline/run.py` parses its `## Universal content rules (all subjects)` heading to build prompts, so preserve that heading and content contract. Details live in `docs/flow.md`, `input.md`, `schema.md`, `render.md`, `ui.md`, `decisions.md`; read before changing their contracts. Open gaps: `docs/BACKLOG.md`.
- Apply `docs/rules/` (engineering, security, frontend, workflow). Frontend rules index `ui-architecture.md`, `ui-design-system.md`, `ui-testing.md`; selected design spec is `docs/ui-design.md`.
- Block list is the single source of truth; renderer reads only blocks. Provenance (`source`/`ai-inferred`/`ai-generated`) is required, non-source blocks must show a visible marker, code/terminal text must match source verbatim, master prompt must not leak lesson content. Invalid diagrams degrade to captioned placeholders.
- Default is one AI request (`[flow].review_rounds = 0`); no automatic live retries or model fallback. Raise only on explicit user request.
- All tunable limits, timeouts and font names live in `config.toml`; docs/code reference it rather than hardcoding numbers. Preserve each lesson's language; code/comments/docs are English.
- Python: four-space indentation, snake_case. Stages exchange plain data (files/JSON) and stay testable without a harness. Prefer the smallest change across existing seams; add backend/profile behavior only at those seams.
- `docs/DEVELOPMENT.md` holds setup, commands, tests, layout and developer details; `config.toml`, `backends/`, `TASKS.md` and `docs/CHECKPOINT.md` remain authoritative for current runtime and status.

## Conventions

- Use concise imperative commit subjects. PRs explain the change and why, link relevant issues, list commands and outcomes, and show runtime screenshots for visible changes.
- Verify pipeline changes with the sample CLI or recorded-provider rendering, not only unit tests. Offscreen Qt screenshots cover layout, not physical-desktop dialog/drop acceptance.
- README.md is for non-technical users. After any verified change that users can see or that changes installation or requirements, update README.md in the same commit: screenshots, install steps, what the app does and why it helps. Keep commands, architecture, tests and internal details out of README; put them in docs/DEVELOPMENT.md.
- Update `TASKS.md` and `docs/CHECKPOINT.md` after verified functional work; update `README.md` when the README rule applies; record deferred items in `docs/BACKLOG.md`.
