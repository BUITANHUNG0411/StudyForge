# UI architecture

Stack and structure rules for the desktop app. See `docs/ui.md` for the layout and the authoritative threading contract.

## Stack

- PySide6 (Qt 6.8+), Qt Quick / QML with Qt Quick Controls, and QtPdf for reading.
  No Qt Widgets UI, no web stack. Add no new UI dependency without an identified
  requirement recorded in `engineering.md` terms.
- QML lives in files, one component per file. Keep `main.py` to application setup,
  type registration and the controller; keep view logic in QML.
- Use native Qt Quick components for layout and interaction: `SplitView` with a
  reusable styled `SplitterHandle` for resizable panels, `QSettings` via the
  typed Controller boundary for persistence, and QtPdf/Document/BookmarkModel for
  the reader and outline.

## Typed Python/QML boundary

- Expose Python to QML as registered types (`@QmlElement` / `QML_IMPORT_NAME`), not loose
  `setContextProperty` globals, so `qmllint` can type-check the boundary. A single app/controller facade is the entry point.
- Properties are typed with explicit `notify` signals; prefer per-property notify over one coarse signal as surfaces grow. Slots are typed. Pass structured data (models/value types), not opaque blobs, where QML reads it.
- Layout persistence goes through typed controller slots (`setting`,
  `setSetting`, `clearLayout`) backed by the existing `QSettings`; QML does not
  access QSettings directly or hardcode storage paths.
- Run `qmllint` on QML as part of offline checks (see `ui-testing.md`).

## Resizable workspace

- Outer `SplitView` resizes sidebar vs reading workspace horizontally; an inner
  reading `SplitView` resizes outline vs PDF reader horizontally; the workspace
  vertical `SplitView` resizes reading area vs Master Prompt; the side rail
  vertical `SplitView` resizes History vs Model & usage.
- Persist key dimensions (`railWidth`, `outlineWidth`, `promptHeight`,
  `usageHeight`) with debounced writes after drag/size changes; load them at
  startup with clamping to valid ranges. Collapse/reopen states remain explicit
  window properties and restore the remembered size. Resizing the PDF reader
  must preserve the current page (restore after refit when needed).
- Provide a reset-layout action (Settings button and shortcut) that clears the
  stored layout values and restores default widths/heights and collapsed panel
  states.

## Lifecycle state

- Model the run lifecycle as explicit states — Idle, Doctor, Stage1, Stage2, Render, Done, Failed, Cancelled — exposed as one enum/state property. The UI derives what it shows from that state, never by parsing a free-text status string.
- One run at a time; Run is disabled while active. Guard a new start until the previous worker has finished cleanup. Define and bound close-while-busy: cancel, wait for completion, then exit.

## Threading and non-blocking UI

- The pipeline runs on a `QThread` worker; the GUI thread never blocks on it. The UI updates only via queued signals emitted from the worker; the worker never touches QML or GUI-owned objects directly.
- Prefer a worker object moved with `moveToThread` so slot affinity is correct; if subclassing `QThread`, keep all shared work inside `run()`. Deliver events in order and emit exactly one terminal outcome.
- No blocking I/O, no `sleep`, no synchronous subprocess on the GUI thread. Keep animations and scrolling smooth during a run.

## Dependencies and packaging

- Reuse existing dependencies; PySide6 (incl. QtPdf, QtQuick) is the UI runtime. Record supported versions and a reproducible import check (doctor already checks PySide6 + QtPdf + QtQml).
- Keep platform discovery (fonts, converters, paths) at the boundary, not in QML. Use XDG paths for user data; keep run artifacts local under the output root.
- Target a reproducible launch on Fedora KDE Wayland first. Any packaging (e.g. `pyside6-deploy`, or a venv launcher + `.desktop` entry) is a separate approved decision; do not add it implicitly.
