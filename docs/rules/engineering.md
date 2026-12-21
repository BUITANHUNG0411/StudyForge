# Engineering

## Architecture

```
React viewer (ui/)  ──HTTP + SSE, 127.0.0.1, per-launch token──▶  Python local API (api/)
        ▲                                                                   │
        │ launches, passes port + token, stops on exit                      ▼
Tauri shell (ui/src-tauri/) ──▶ Python sidecar process            pipeline/ ──▶ backends/<cli>.py ──▶ user’s CLI
```

- `pipeline/` turns lessons into validated `blocks.json` (and optional validated scenes). It has no UI, HTTP or Tauri code.
- `backends/` holds one adapter per CLI. Adapters know nothing about the UI.
- `api/` (planned) is a thin local HTTP layer over `pipeline/`: start, cancel and list runs, stream events, list detected CLIs, serve validated run output. No business logic beyond request handling.
- `ui/` (planned) is the React viewer. It reads only the API and the contracts. It never parses lesson files, model text or logs.
- `ui/src-tauri/` (planned) is a thin Rust shell: create the window, launch and stop the sidecar, pass it a free port and a random token. No business logic in Rust.
- The viewer must run unchanged in a normal browser against `api/` during development. The shell is replaceable (Tauri today, Electron if needed later) without touching `ui/src/`.

## Contracts

- `contracts/` is the single source of truth for every structure that crosses a boundary: block schema, scene schema, API requests, responses and events. Write them as versioned JSON Schema.
- Python validation and TypeScript types are derived from `contracts/`. Never hand-write a parallel TS type for a contract structure.
- Every contract defined in `contracts/` carries a `schema_version`. Documents written before `contracts/` existed (current `blocks.json` and run artifacts) have no such field; readers treat a missing field as the first version and accept it. Readers accept versions they know, or fail with a clear message; they never guess.
- Changing a contract is a T2 task (see `workflow.md`). Update the schema, both consumers, fixtures and `docs/schema.md` in the same commit.

## Python

- Python 3.11+, four-space indentation, snake_case, type hints on public functions. UTF-8 explicitly for every lesson and generated file.
- Stages exchange plain data (files, JSON) and stay testable without any installed CLI. Tests are offline and use recorded responses.
- Introduce a dependency only for an identified requirement. Document why, the version range and a reproducible check.
- Allocate a distinct run directory per run. Close files, workers and subprocess trees on every exit path. Write validated output (`blocks.json`, and scenes once they exist) only after every mandatory check passes; a run completed with errors writes output only after the whole-lesson gate passes with approved failed-part placeholders. Run evidence (metadata, prompt, per-part raw responses and records, logs, `summary.json`) is written as `docs/flow.md` specifies, including for failed and cancelled runs.
- Give pipeline events stable kinds and documented payloads with run identity. Emit exactly one terminal outcome per run.
- Return actionable failures: stage, first cause, log location. Never silently swallow an exception. Distinguish a recoverable degraded diagram or scene from invalid input or failed validation.

## CLI adapters

- One file per CLI in `backends/`, all implementing the same interface: `detect()` (installed, version, logged in, as far as the CLI reports it), `list_models()` when the CLI supports it, `context_window()`, `run(prompt, lesson_files, cancel, *, model, tools="", timeout, ...)` returning streamed events and the raw response. `timeout` is the total per-request maximum; there is no idle timer because some CLIs (OpenCode) can stay silent while generating.
- Adding an adapter must not change `pipeline/` or `ui/` beyond registering it.
- The user chooses the CLI and model. **Summary mode is the default** and sends the whole lesson as one fresh request through that adapter (reusing the one-part pipeline path; oversized lessons fail the pre-generation context-budget check rather than chaining hidden requests), writing a short visual summary validated by the Summary-mode gate. **Full mode** keeps the pre-existing behavior byte-identical for the same inputs: every lesson is split deterministically into parts; each part is one fresh generation request through that adapter, with up to `max_parallel_generate` requests in flight (UI-selectable 1 or 2). A part (or the single summary request) that fails validation or times out is retried once with the validator errors as feedback (same CLI/model, fresh session); if it still fails, its section becomes a clearly marked placeholder and the run completes with errors, keeping every other part. Security failures and invalid input still stop the run. No other automatic retry, no fallback to another CLI or model, and no hidden auxiliary AI call. An adapter that cannot guarantee a tool-free, shell-free session for generation is not supported, and every provider CLI process must exit promptly when its request/part finishes (including any lingering process-group children).
- Usage that the CLI reports (tokens used, cost, actual model) is shown as reported; when it is not reported it stays `unknown` and is never estimated. Budgeting is separate: estimating a lesson’s token size and using the fallback context window from `docs/flow.md` to decide whether a lesson fits is allowed, and such estimates are never shown as reported usage.
- Each adapter ships with recorded-response tests and a `detect()` test against a fake executable.

## Frontend

See `frontend.md`.

## Configuration

- Backend numbers (caps, timeouts, thresholds, scene limits) live in `config.toml`. Frontend numbers (animation durations, performance budgets) live in one UI config module. Code and docs reference them, never repeat them.
- Code, comments and docs are in English. Lesson content keeps its source language and is never translated.
