# Desktop UI (PySide6 + QML)

Engineering rules: [frontend](rules/frontend.md) (boundary, AI-usage, error recovery), [ui-architecture](rules/ui-architecture.md), [ui-design-system](rules/ui-design-system.md), [ui-testing](rules/ui-testing.md). Concrete tokens and the UX journey: [ui-design](ui-design.md).

## Purpose

A local, single-user PySide6 + QML desktop app that drives the existing pipeline and shows the result. It is NOT a web app: no HTTP server, no browser, no HTML renderer.

## Primary reading view

The app displays the generated `lesson.pdf` in-app (QtPdf). The reading view IS the PDF. There is no separate in-app block renderer and no HTML renderer. The block list stays the single source of truth; the LaTeX renderer is its only consumer.

## Architecture

- The app calls the existing pipeline (`pipeline/run.py` and the stage modules) directly, IN-PROCESS. No subprocess wrapper, no IPC.
- **The one rule that must be right: the pipeline runs on a worker thread (`QThread`), never on the GUI thread. The UI updates ONLY via Qt signals emitted from the worker. No polling, no direct widget/QML access from the worker.**
- The pipeline reports through a small callback interface (stage change, master prompt ready, review round, warning, error, done); the worker turns each callback into a signal. The pipeline itself imports no Qt, so it stays testable without a GUI.
- One run at a time; Run is disabled while a run is active.

## Input (v1)

- Drag-drop a lesson file or folder, a file-dialog picker, or a typed local path.
- One lesson at a time (a folder follows `input.md`: one `.md` = one lesson). GitHub fetch is out of scope (later).

## Layout

- **Input + Run control:** path field, Browse, drop target, Run.
- **Workshop panel:** collapsible compact card at the top of the left rail showing the decorative “Bit” mascot, a state label with tone dot (`Theme.stateTone`), one status line and an indeterminate busy bar; the mascot never triggers work or network access and the PDF remains dominant.
- **Panel 1, master prompt:** appears as soon as Stage 1 produces it. Read-only, copyable, vertically resizable; can be collapsed and reopened without losing its height.
- **Panel 2, progress:** current lifecycle state, warnings (e.g. missing assets), errors, concrete validation errors, and the run's requested/actual model, pipeline vs auxiliary request counts, token usage, elapsed time, correction rounds and reported cost (unavailable values shown as `—`). On success it shows the generated PDF inline (QtPdf) with a resizable collapsible outline panel populated from PDF bookmarks (clicking navigates; current entry highlighted), page/zoom/fit controls, "Open PDF" and "Open output folder" buttons, and "Open PDF…" for reading a user-selected local PDF without calling the generation backend.
- **Resizable workspace:** native Qt Quick `SplitView` panels with visible `SplitterHandle` grips and resize cursors:
  - Sidebar (History + Model & usage) vs reading workspace horizontally;
  - Outline vs PDF reader horizontally;
  - History vs Model & usage vertically (Model & usage scrolls when short);
  - Reading area vs Master Prompt vertically.
  Collapse/reopen controls are the existing top-bar, Outline and prompt buttons/shortcuts; reopening restores the previous size. Resizing refits the PDF while preserving the current page/reading position. Dimensions persist in `QSettings` through typed Controller slots (`setting`, `setSetting`, `clearLayout`); Settings provides **Reset workspace layout** (also `Ctrl+Shift+R`) to restore defaults.
- **History:** persisted runs under the output root are scanned in a background thread and listed to reopen a past PDF; no separate database.
- **Settings:** minimal persistent `QSettings` for theme, output root, workspace layout, **Show mascot** (default on) and **Reduce motion**. The desktop default output root is `$XDG_DATA_HOME/StudyForge/out`; the CLI default remains `out/`.
- **Typed boundary:** Python exposes a single `@QmlElement` `Controller` in QML module `StudyForge` with an explicit lifecycle enum (`Idle, Doctor, Stage1, Stage2, Render, Done, Failed, Cancelled`), read-only mascot manifest/asset base (from `desktop/assets/mascot/mascot.json`) and persisted `showMascot`/`reducedMotion` settings. QML components live one per file under `desktop/qml/StudyForge/` and use only the `Theme` token singleton.

## Flow

1. Pick a lesson, press Run.
2. `doctor` check first; on failure show what is missing and stop.
3. Worker thread runs the pipeline; signals fill Panel 1 (master prompt), then Panel 2 (progress).
4. Success: show the PDF inline plus paths. Failure (doctor fail, validation failure on the single generation request, LaTeX build fail): show the error clearly, with the first error line and the log path. One AI request per Run by default and no automatic retry; offer a single **user-initiated** retry (a new request) on a validation failure. Offer advisory acceptance only after mandatory checks pass (see `flow.md`).

## Dependencies

- PySide6, including QtPdf (and QtQuick/QML).
- Everything else is the pipeline's Prerequisites in `CLAUDE.md`.
