# Engineering

## Architecture

```
React viewer (ui/)  ──HTTP + SSE, 127.0.0.1, per-launch token──▶  Python local API (api/)
        ▲                                                                   │
        │ launches, passes port + token, stops on exit                      ▼
Tauri shell (ui/src-tauri/) ──▶ Python sidecar process            pipeline/ ──▶ backends/<cli>.py ──▶ user’s CLI
```

- `pipeline/` turns lessons into validated `blocks.json` (and, once the scene contract exists, validated scenes). It has no UI, HTTP or Tauri code.
- `backends/` holds one adapter per CLI. Adapters know nothing about the UI.
- `api/` (planned) is a thin local HTTP layer over `pipeline/`: start, cancel and list runs, stream events, list detected CLIs, serve validated run output. No business logic beyond request handling.
- `ui/` (planned) is the React viewer. It reads only the API and the contracts. It never parses lesson files, model text or logs.
- `ui/src-tauri/` (planned) is a thin Rust shell: create the window, launch and stop the sidecar, pass it a free port and a random token. No business logic in Rust.
- The viewer must run unchanged in a normal browser against `api/` during development. The shell is replaceable (Tauri today, Electron if needed later) without touching `ui/src/`.

## Contracts

- `contracts/` (planned) is the single source of truth for every structure that crosses a boundary: block schema, scene schema, API requests, responses and events. Write them as versioned JSON Schema.
- Python validation and TypeScript types are derived from `contracts/`. Never hand-write a parallel TS type for a contract structure.
- Every contract defined in `contracts/` carries a `schema_version`. Documents written before `contracts/` existed (current `blocks.json` and run artifacts) have no such field; readers treat a missing field as the first version and accept it. Readers accept versions they know, or fail with a clear message; they never guess.
- Changing a contract is a T2 task (see `workflow.md`). Update the schema, both consumers, fixtures and `docs/schema.md` in the same commit.

## Python

- Python 3.11+, four-space indentation, snake_case, type hints on public functions. UTF-8 explicitly for every lesson and generated file.
- Stages exchange plain data (files, JSON) and stay testable without any installed CLI. Tests are offline and use recorded responses.
- Introduce a dependency only for an identified requirement. Document why, the version range and a reproducible check.
- Allocate a distinct run directory per run. Close files, workers and subprocess trees on every exit path. Write validated output (`blocks.json`, and scenes once they exist) only after every mandatory check passes. Run evidence (metadata, prompt, raw response, logs, `summary.json`) is written as `docs/flow.md` specifies, including for failed and cancelled runs.
- Give pipeline events stable kinds and documented payloads with run identity. Emit exactly one terminal outcome per run.
- Return actionable failures: stage, first cause, log location. Never silently swallow an exception. Distinguish a recoverable degraded diagram or scene from invalid input or failed validation.

## CLI adapters

- One file per CLI in `backends/`, all implementing the same interface: `detect()` (installed, version, logged in, as far as the CLI reports it), `list_models()` when the CLI supports it, `context_window()`, `run(prompt, lesson_files, cancel)` returning streamed events and the raw response.
- Adding an adapter must not change `pipeline/` or `ui/` beyond registering it.
- The user chooses the CLI and model. The pipeline sends one generation request through that adapter. No automatic retry, no fallback to another CLI or model, and no hidden auxiliary AI call. An adapter that cannot guarantee a tool-free, shell-free session for generation is not supported.
- Usage that the CLI reports (tokens used, cost, actual model) is shown as reported; when it is not reported it stays `unknown` and is never estimated. Budgeting is separate: estimating a lesson’s token size and using the fallback context window from `docs/flow.md` to decide whether a lesson fits is allowed, and such estimates are never shown as reported usage.
- Each adapter ships with recorded-response tests and a `detect()` test against a fake executable.

## Frontend

See `frontend.md`.

## Configuration

- Backend numbers (caps, timeouts, thresholds, scene limits) live in `config.toml`. Frontend numbers (animation durations, performance budgets) live in one UI config module. Code and docs reference them, never repeat them.
- Code, comments and docs are in English. Lesson content keeps its source language and is never translated.
