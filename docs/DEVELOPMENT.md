# Development

StudyForge is a Python lesson-processing backend. Its final deliverable is a
validated `blocks.json`; a local HTTP/SSE API now sits over `pipeline/` and a
web viewer is future work.

## Setup

Use Python 3.11+ and the packages in `requirements.txt` (`markdown-it-py` and
`Pillow` and `jsonschema`). Use the existing `.venv`; recreate it only when needed:

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
```

Install the OpenCode CLI separately and sign in with `opencode auth login`.
The default adapter and model live in `config.toml` under
`[backend].adapter`/`[backend].model`; a run can override them explicitly with
`--adapter`/`--model` or keyword arguments to `pipeline.run.main`, with no
automatic fallback. The doctor checks Python, the configured adapter on PATH,
login, model configuration and a sample lesson:

```sh
.venv/bin/python -m pipeline.doctor
```

## Local API

The thin standard-library HTTP/SSE API lives in `api/`. It binds only
`127.0.0.1`, requires `Authorization: Bearer <token>` on every request, and
sends no wildcard CORS headers. A browser preflight `OPTIONS` from the one
configured `--allowed-origin` is accepted without the token (browsers do not
send `Authorization` on preflight); every data request still requires it. Start
it from source with `--development` (required for typed local lesson paths;
packaged builds must use a shell-mediated picker path, which is not built yet):

```sh
.venv/bin/python -m api --development \
  --input-root /path/to/lessons \
  --allowed-origin http://127.0.0.1:5173
```

It prints one JSON line to stdout, `{"url": "http://127.0.0.1:<port>",
"token": "<random>"}`. `--port 0` (default) picks an ephemeral port; omit
`--token` to generate a fresh random token per launch (or pass one for a
shell); `--input-root` is repeatable (default repository root); `--output-root`
overrides `out/`; `--allowed-origin` takes one exact origin and rejects `*`.
Without `--development` the API rejects typed local paths, and `--development`
itself is refused when not running from source.

Endpoints (all data requests, including `/health`, require the bearer token; only exact-origin browser preflight `OPTIONS` is exempt):

- `GET /health`
- `GET /adapters` — registry detection status and models per adapter
- `POST /runs` — body `{"schema_version": 1, "path": "...", "adapter": "...", "model": "..."}` for one Markdown lesson file (folders are rejected); validates the explicit adapter/model selection before queuing
- `GET /runs`, `GET /runs/<run_id>` — recent runs in creation order
- `POST /runs/<run_id>/cancel` — cancels a queued run or requests cancellation of the active run
- `GET /runs/<run_id>/events` — SSE stream with stable kinds `queued`, `started`, `stage`, `master_prompt`, `review_round`, `step`, `warning`, `done`, `error`, `cancelled`; each `data:` JSON has `schema_version`, `run_id`, `seq`, `kind`, `timestamp` and sanitized measured payload fields
- `GET /runs/<run_id>/result` — the validated `blocks.json` document and warnings

Requests, responses, errors and SSE events are versioned in
`contracts/api.v1.schema.json`. Runs execute in one FIFO background worker, one
at a time, with start requests queued; cancellation sets the worker cancellation
event so the adapter reaps its CLI process tree. API responses and events never
include run directory, log paths, secrets or tokens. If a run is queued or
running, `/result` returns `409 run_not_ready`.

## Commands and verification

```sh
.venv/bin/python -m compileall -q pipeline backends api
.venv/bin/python -m unittest tests.test_validation -v
.venv/bin/python -m unittest discover -s tests -v
```

The test modules cover backend isolation and usage, pipeline events, input
loading and safety, integration, saved-response revalidation, recorded-response
replay, validation, agent instructions and the local API. Tests are
offline/mocked-provider; they do not send live AI requests. The full suite
currently contains 170 tests.

Generating a new lesson sends a live AI request, so run this command only when
a live generation is authorized:

```sh
.venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md
```

The same entry point accepts a folder and processes its lessons serially in
input order. `[flow].max_parallel_generate` is reserved for a future job queue.

Revalidate a saved response without an AI request:

```python
from pathlib import Path
from pipeline.run import revalidate

fixture = Path("tests/fixtures/vi_gpio_v8_live").resolve()
blocks_path = revalidate(
    fixture, Path("out/rechecked"),
    source_path=fixture / "lesson" / "lesson.md",
)
print(blocks_path)
```

This writes a new timestamped run and leaves the original evidence untouched.
Runs with source hashes must match the source; older runs need an existing
source path and receive an unverified-source warning. See `tests/test_revalidate.py`
for fixtures and source-change refusal checks.

## Layout

- `pipeline/`: input loading, deterministic prompt assembly, validation,
  orchestration, cancellation, events and doctor. Keep UI code out.
- `api/`: thin local HTTP/SSE layer (`server.py`), background run queue
  (`runs.py`) and contract validation helpers (`contracts.py`). No UI code.
- `backends/base.py`: shared adapter protocol and context floor.
- `backends/__init__.py`: adapter registry, `detect_adapters()` and explicit
  `select_adapter()` validation for `[backend].adapter`/`.model`.
- `backends/opencode.py`: the OpenCode adapter (the only shipping adapter);
  `detect()`, local-cache `list_models()`, `context_window()` and fresh
  tool-free `run()` sessions with NDJSON events/raw output and no hidden
  provider fallback. Claude Code and Codex CLI feasibility findings are in
  `docs/adapters.md`.
- `profiles/coding.md`: the existing subject profile.
- `contracts/api.v1.schema.json`: versioned local API requests, responses and events.
- `samples/`: sample lesson and golden block list.
- `tests/fixtures/`: committed recorded responses and lesson inputs.
- `docs/`: contracts, engineering rules, decisions and current status.

## Runtime and artifacts

Stage 1 assembles the versioned master prompt deterministically from fixed
layers, including the universal content rules in `profiles/universal.md`.
The leak check prevents lesson content from entering that prompt. Stage 2
uses the configured model in a fresh, tool-free OpenCode session. The default
is one generation request with no automatic retries or model fallback.
`profiles/coding.md` intentionally retains the historical parenthetical
`universal rules (CLAUDE.md)` in its prompt text: editing it would change the
byte-identical v17 master prompt required after moving the universal rules to
`profiles/universal.md`; revisit only with an explicit prompt version bump.
Correction rounds require an explicit request through `[flow].review_rounds`.

The shared `stages.validate_response` gate enforces schema, provenance, source
heading order, language fidelity, verbatim code and terminal-input integrity.
It preserves terminal output states, filters invalid summaries, restores
whitespace-only code drift from the source, appends missing source references
and records advisory warnings. Contracts in `contracts/` derive structural validation;
scene checks enforce source-exact values, references, entity provenance and lifecycle. Input loading retains unsafe-SVG rejection.
Prompt v17 permits embedded images, captioned reference placeholders and source-grounded semantic scenes, requiring a scene for clearly described ordered processes, with source-faithful entity facts/technical tokens and explanatory relation labels/captions; scene v2 carries provenance on entities only, and legacy v1 scenes are accepted with other provenance fields ignored.
Saved legacy diagrams normalize to reference placeholders with warnings through
the shared validation gate; raw schema validation accepts only current kinds.

A successful run writes `out/<lesson-dir>/<timestamp>/blocks.json` using
`{"schema_version": 2, "blocks": [...], "scenes": [...]}` (scenes omitted when absent), preserving content and order while restoring missing source ancestor headings. Runs also keep
`meta.json`, `summary.json`, `assets/` and `logs/run.log`; generation keeps the
master prompt, raw response and provider evidence. Failed validation retains
diagnostics without writing a successful block list.

`pipeline.run.main` returns the block-list path (or ordered paths for a folder).
Callbacks receive synchronous `stage`, `master_prompt`, `review_round`, `step`,
`warning`, `error` and `done` events; `done` carries `blocks_path`. The four
steps are `read`, `prompt`, `generate` and `validate`. Finalized step events and
reported usage are persisted in `summary.json`, including partial summaries
for failed or cancelled runs. Unreported usage remains unknown.

## Limits and documentation

The local loader uses Linux no-follow file access. Public-repository fetching,
large-lesson splitting, caching, additional profiles, packaged native file
picker integration and the new UI remain future work. Lessons exceeding the
estimated context budget stop before generation. No UI or packaging is provided
by this checkout; the API currently accepts typed local paths only in
`--development` mode from source.

- [AGENTS.md](../AGENTS.md): single coding-agent entry point (product invariants, commands, layout, rule map).
- [profiles/universal.md](../profiles/universal.md): runtime universal content rules parsed into the master prompt.
- [CLAUDE.md](../CLAUDE.md): short pointer to `AGENTS.md` for Claude Code users.
- [flow.md](flow.md), [input.md](input.md), [schema.md](schema.md): pipeline contracts.
- [decisions.md](decisions.md): product decisions.
- [TASKS.md](../TASKS.md), [CHECKPOINT.md](CHECKPOINT.md): current status.
- [BACKLOG.md](BACKLOG.md): deferred work and historical notes.

## Contract dependency

`jsonschema>=4.18,<5` executes the versioned draft-2020-12 contracts instead of
a second handwritten structural validator. On this Fedora host,
`dnf repoquery --latest-limit 1 --qf '%{name} %{version}-%{release}' python3-jsonschema`
reported `4.26.0-10.fc45`; `rpm -q python3-jsonschema` found no installed package.
The existing system-site-packages venv initially could not import it. Installed
4.26.0 in that venv; the requirement range also accepts Fedora's offered version.
Reproduce with `.venv/bin/python -m pip install -r requirements.txt`, then
`.venv/bin/python -m unittest tests.test_contracts -v`. That checks the bundled
schemas, version handling and local-only resolution.
