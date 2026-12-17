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

- **Language and strings:** all UI/status strings are Vietnamese and centralized in `desktop/strings.py`; QML components read them through `Controller.tr(key)` and helper formatting, so a later locale switch only needs a new table. Brand names, model ids, paths, code, prompt/PDF content and tool names stay as data.
- **Constant chrome:** the top bar and left column stay across states, with context-specific simplification. On Home with no lesson selected the top bar shows only brand + theme + settings; selecting a lesson reveals the path field, Run and file buttons. The left column always starts with navigation (Trang chủ / Thư viện / Đang đọc) and the Workshop (Bit). On Home/Library it shows only nav + Workshop (no Model & usage panel); the library list lives under the **Thư viện** tab in the centre (`LibraryView.qml`). On Read the left column is outline-first (collapsible outline listed first), Workshop collapses to a compact strip (small Bit + state label), and Model & usage is hidden. Model & usage appears only as a compact model/environment panel while a run is active, never as placeholder rows.
- **Centre view — three automatic states:** Home (no open document or after Trang chủ), Run (worker busy) and Read (PDF open). Home has heading "Rèn bài học thành giáo trình", explanation, actions (Chọn bài…, Chọn thư mục…, Mở PDF…), a dashed primary-tinted drop zone with upload icon and hover highlight (content centred) reusing the window drop handler, three short step cards (Chọn bài → Rèn → Đọc & kiểm tra), the Gần đây grid (cover-title-area QtPdf thumbnail cached off the UI thread filling its frame, lesson title from manifest/summary title else PDF metadata title else file name, page count, date, per-PDF reading progress from QSettings) and failure/cancellation diagnostics only when present. Status chips appear only when the corresponding run data exists. `Ctrl+O` and `Ctrl+Enter` are visible in Home. The **Thư viện** tab shows the generated-document list (`libraryList`) in the centre. Home's left column leaves the space under Xưởng empty (simpler option; recent history already lives in the centre).
- **Read state:** the PDF reader fills the centre area (the lesson title replaces the old generic label, one line elided with `…` and the full title in a tooltip), the outline is first in the left column with one highlight style on the current section only (all other entries normal text), and the Workshop is a compact strip there. The reader sits on a neutral `surfaceSunken` surface with a subtle frame border so the page edge is visible in both light and dark themes. A right context pane has collapsible vertical sections **Lần chạy** (model/actual model, "Số request AI", tokens, "Giới hạn ngữ cảnh" with grouped digits, elapsed, "Vòng sửa", reported cost — only fields with data) and **Prompt gốc** (moved from the removed Read bottom master-prompt bar; read-only selectable text + copy; no second Bit). A bottom bar shows page x / y, reading progress and zoom/fit controls; fit-width is the default, and the window bottom status line shows `Đang đọc trang x/y` while reading. The last page per PDF is remembered in QSettings and restored on reopen. When Workshop settles from done/cancelled to idle outside Read, both its status line and the window bottom status line return to the idle message, never showing "Chờ" beside a completion message.
- **Run state:** vertical five-step timeline (Đọc bài → Lắp master prompt → AI viết → Kiểm tra → Dàn trang) built only from pipeline `step` events: done/running/pending/failed/cancelled icons, one detail line (read counts/warnings, prompt version/chars/layers, generate request/receiving and provider-reported tokens when available, validation blocks/warnings/summary and output-state counts, diagrams counts folded into the render row, render page/LaTeX-error/PDF facts), observed duration, Cancel and Retry, a collapsible short event log and the read-only master prompt section on the right. Failure/cancellation mark the active step with a short message and keep the failed/cancelled timeline visible until Trang chủ; no percentages or time estimates. The single-request/no-auto-retry reminder stays visible. Bít maps `step: validate` → `validating` and `step: diagrams` → `diagram`; `imagegen` remains reserved.
- **Master prompt:** appears as soon as Stage 1 produces it; in Run it is a read-only, copyable section on the right. On Home failure/cancellation it is a bottom, read-only, copyable, vertically resizable inspector; in Read it lives in the right Prompt gốc section without a bottom bar. It stays visible on failure/cancellation diagnostics and can be collapsed/reopened without losing its height.
- **Panels and splitters:** native Qt Quick `SplitView` handles resize the left column vs centre workspace and the reading/run centre vs Master Prompt; dimensions (`railWidth`, `promptHeight`) persist in QSettings through typed Controller slots (`setting`, `setSetting`, `clearLayout`). Settings provides **Reset workspace layout** (`Ctrl+Shift+R`) restoring defaults. Resizing refits the PDF while preserving the current page.
- **History and previews:** persisted runs under the output root are scanned in a background thread; first-page thumbnails are rendered with QtPdf and cached under `$XDG_CACHE_HOME/StudyForge/thumbnails`; no separate database.
- **Settings:** minimal persistent QSettings for theme, output root, workspace layout, **Show mascot** (default on), **Reduce motion**, and per-PDF reading progress. The desktop default output root is `$XDG_DATA_HOME/StudyForge/out`; the CLI default remains `out/`.
- **Typed boundary:** Python exposes a single `@QmlElement` `Controller` in QML module `StudyForge` with an explicit lifecycle enum (`Idle, Doctor, Stage1, Stage2, Render, Done, Failed, Cancelled`), automatic `mainView` (`Home`/`Run`/`Read`), read-only mascot manifest/asset base, `environmentStatus`, `latexErrors`, persisted `showMascot`/`reducedMotion`/reading-progress slots (`lastPage`/`setLastPage`) and `showHome`/`showRead`, run timeline properties (`steps`, `activeStep`, `eventLog`), plus `history` entries carrying thumbnail/page count/progress. QML components live one per file under `desktop/qml/StudyForge/` and use only the `Theme` token singleton.

## Flow

1. From Home pick a lesson (or drop one), press Run.
2. `doctor` check first; on failure show what is missing and stop.
3. Worker thread runs the pipeline; the centre switches to the Run state, and signals fill the step timeline, event log and right master prompt section with honest status lines.
4. Success: switch automatically to Read with the PDF inline, outline in the left column, right context pane and bottom bar; reading progress is remembered per PDF. Failure (doctor fail, validation failure on the single generation request, LaTeX build fail): show the error clearly with the failed step, first error line and log path; pipeline failures keep the timeline visible until Trang chủ (which shows Home diagnostics), while doctor/input failures go to Home diagnostics. One AI request per Run by default and no automatic retry; offer a single **user-initiated** retry (a new request) on a validation failure. Offer advisory acceptance only after mandatory checks pass (see `flow.md`).

## Dependencies

- PySide6, including QtPdf (and QtQuick/QML).
- Everything else is the pipeline's Prerequisites in `CLAUDE.md`.
