# StudyForge UI prototype (isolated)

A standalone, interactive Qt Quick/QML prototype of the StudyForge desktop UI.
It is **isolated from production**: it imports nothing from `pipeline/`, `backends/`
or `desktop/`, calls **no AI provider**, and drives everything from mocked data
(`mock.py`). It exists to explore the UX in `docs/ui-design.md`; do not integrate
it into production until approved.

## Launch

```
.venv/bin/python prototype/main.py
```

## What it demonstrates

- Light/dark theme switching (top-bar icon, settings, or `Ctrl+D`).
- Lesson selection: native File/Folder pickers, typed path, and drag-and-drop onto the window.
- Document history (left rail) — click an entry to open its PDF.
- PDF preview via QtPdf using a deterministic local fixture (`assets/sample.pdf`).
- Page navigation, zoom in/out, fit-width (reader toolbar; `Ctrl+=` / `Ctrl+-`).
- Collapsible prompt inspector (`Ctrl+P`), read-only + copy.
- Simulated generation progress (stage + percentage) and cancellation (`Esc`).
- Success, empty, working, cancellation and failure states, with user-initiated retry.
- Model & usage metadata (model id, one request per run, tokens, cost).
- Minimal settings sheet (theme, model id, output folder).
- Resizable rail/reading split; full keyboard navigation with visible focus.

The **"Mô phỏng lỗi"** checkbox forces the next run to fail, to demo error recovery.

## Fixtures & screenshots

- `make_fixture.py` regenerates `assets/sample.pdf` with QtGui only (no LaTeX/AI).
- `capture.py` saves light/dark screenshots to `screenshots/` offscreen:
  ```
  .venv/bin/python prototype/capture.py
  ```

## Known limitations

- Mocked data only; no real pipeline, no provider, no real generation.
- `qmllint` was unavailable in this environment; QML was verified by a headless load.
- Screenshots are rendered with the offscreen/software backend (layout evidence, not live-desktop evidence).
