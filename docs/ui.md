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

- **Constant chrome:** the top import/run bar and the left column stay across states. The left column holds the small navigation (Trang chủ / Thư viện / Đang đọc) above the collapsible Workshop (Bit mặc định hiển thị), then a contextual panel (outline while reading, history/library otherwise) and a compact **Model & usage** panel showing only the configured model and, when a doctor result is already available, environment status. Idle usage never shows placeholder rows such as `—`; full run details live in the Read context pane.
- **Centre view — three automatic states:** Home (no open document or after Trang chủ), Run (worker busy) and Read (PDF open). Home contains the heading/explanation, choose-lesson / choose-folder / open-PDF actions, the large drop zone reusing the window drop handler, three short step cards (Chọn bài → Rèn → Đọc & kiểm tra), the Gần đây history grid (first-page QtPdf thumbnail cached off the UI thread, title, page count, date, per-PDF reading progress from QSettings) and failure/cancellation diagnostics only when present. Status chips appear only when the corresponding run data exists. `Ctrl+O` and `Ctrl+Enter` are visible in Home.
- **Read state:** the PDF reader fills the centre area while the collapsible outline moves to the left column. A right context pane has collapsible vertical sections **Lần chạy** (model/actual model, requests, tokens, context window, elapsed, corrections, reported cost — only fields with data) and **Xưởng** (compact Bit). A bottom bar shows page x / y, reading progress and zoom/fit controls. The last page per PDF is remembered in QSettings and restored on reopen.
- **Run state (Phase A shell):** lifecycle state, honest status line, Cancel and a single-request/no-auto-retry reminder; the detailed step timeline is Phase B, pending the PDF branch merge.
- **Master prompt:** appears as soon as Stage 1 produces it, read-only, copyable and vertically resizable; it stays visible on failure/cancellation in the Home diagnostics state and in Run/Read, and can be collapsed/reopened without losing its height.
- **Panels and splitters:** native Qt Quick `SplitView` handles resize the left column vs centre workspace and the reading/run centre vs Master Prompt; dimensions (`railWidth`, `promptHeight`) persist in QSettings through typed Controller slots (`setting`, `setSetting`, `clearLayout`). Settings provides **Reset workspace layout** (`Ctrl+Shift+R`) restoring defaults. Resizing refits the PDF while preserving the current page.
- **History and previews:** persisted runs under the output root are scanned in a background thread; first-page thumbnails are rendered with QtPdf and cached under `$XDG_CACHE_HOME/StudyForge/thumbnails`; no separate database.
- **Settings:** minimal persistent QSettings for theme, output root, workspace layout, **Show mascot** (default on), **Reduce motion**, and per-PDF reading progress. The desktop default output root is `$XDG_DATA_HOME/StudyForge/out`; the CLI default remains `out/`.
- **Typed boundary:** Python exposes a single `@QmlElement` `Controller` in QML module `StudyForge` with an explicit lifecycle enum (`Idle, Doctor, Stage1, Stage2, Render, Done, Failed, Cancelled`), automatic `mainView` (`Home`/`Run`/`Read`), read-only mascot manifest/asset base, `environmentStatus`, `latexErrors`, persisted `showMascot`/`reducedMotion`/reading-progress slots (`lastPage`/`setLastPage`) and `showHome`/`showRead`, plus `history` entries carrying thumbnail/page count/progress. QML components live one per file under `desktop/qml/StudyForge/` and use only the `Theme` token singleton.

## Flow

1. From Home pick a lesson (or drop one), press Run.
2. `doctor` check first; on failure show what is missing and stop.
3. Worker thread runs the pipeline; the centre switches to the Run state, and signals fill the master prompt inspector and honest status lines.
4. Success: switch automatically to Read with the PDF inline, outline in the left column, right context pane and bottom bar; reading progress is remembered per PDF. Failure (doctor fail, validation failure on the single generation request, LaTeX build fail): show the error clearly, with the first error line and the log path. One AI request per Run by default and no automatic retry; offer a single **user-initiated** retry (a new request) on a validation failure. Offer advisory acceptance only after mandatory checks pass (see `flow.md`).

## Dependencies

- PySide6, including QtPdf (and QtQuick/QML).
- Everything else is the pipeline's Prerequisites in `CLAUDE.md`.
