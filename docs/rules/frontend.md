# Frontend

Rules for the local PySide6 + QML desktop app. `docs/ui.md` holds the layout and threading contract. Detail splits into three focused files; read the one for the change:

- [UI architecture](ui-architecture.md): stack, typed Python/QML boundary, lifecycle state, threading, dependencies, packaging.
- [UI design system](ui-design-system.md): tokens, components, theming, accessibility, Wayland/HiDPI, visual quality.
- [UI testing](ui-testing.md): offline tests, screenshot evidence, performance checks.

## Frontend/backend boundary

- QML imports nothing from the pipeline; Python imports no Qt into the pipeline. The desktop layer is the only place that bridges them.
- The block list stays the single source of truth; the reading view is the rendered PDF (QtPdf). No in-app block or HTML renderer, no web server.
- The UI calls the pipeline in-process on a worker thread and consumes its documented events (stage, master_prompt, review_round, warning, error, done). It adds no new pipeline behavior.

## AI usage protection

- One AI generation request per Run by default. The UI never issues a second provider request on its own: no automatic retry, no fallback to another model, no background or speculative calls.
- A correction round runs only when the user explicitly asks (maps to a non-zero `config.toml` `[flow].review_rounds`), one request per explicit action, and the UI states that it costs another request.
- Show the model id, request count and token/cost usage from the run summary when available. Never expose credentials or account diagnostics in the UI or logs.

## Error handling and recovery

- Distinguish and present distinctly: input error, doctor failure, generation/validation failure, diagram degradation (advisory), and PDF load failure. Never signal status by color alone.
- Show the first cause, the log path and any output paths. Keep the checked master prompt visible even on later failure.
- On validation failure offer a single user-initiated retry (a new request), not an automatic loop. Clear stale panel content at the start of each new Run.
- Allow advisory acceptance (e.g. a missing image rendered as a captioned placeholder) only after every mandatory gate passes, per `flow.md`.
