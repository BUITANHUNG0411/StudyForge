# StudyForge checkpoint — 19 December 2026

## File picker QUrl selection fix — 19 December 2026 (base e467c22)

- **Root cause confirmed:** `Main.qml` `FileDialog.onAccepted` passed
  `selectedFiles` (a list of `QUrl` objects) to `Controller.selectPaths`.
  `Controller._normalize_local` did `QUrl(str(raw))`; `str()` of a PySide6
  `QUrl` is `PySide6.QtCore.QUrl('file:///…')`, which parses as a non-local
  path with no scheme, so `selectPaths` silently skipped every item (drag-and-drop
  works because it passed `toString()` strings). `setPath` also called `str()`
  on `QUrl` values.
- **Fix (`desktop/controller.py`, `Main.qml`, `tests/test_jobs.py`,
  `tests/test_desktop.py`):** `_normalize_local` now handles `QUrl` objects
  directly (local file URLs via `toLocalFile()`, remote schemes rejected, never
  parses `str(QUrl)`); `setPath` uses it. `selectPaths` and `selectFolder` no
  longer fail silently when nothing usable is selected and show the existing
  Vietnamese input-error notice (also while busy via queue notice). QML maps
  `selectedFiles` and multi-file drop URLs through `toString()` in
  `selectLessonUrls`; folder/pdf pickers and checklist paths were already
  strings. Added QUrl controller tests (single file sets `lessonPath` and `run()`
  starts a job; several files/folder checklist; single-lesson folder; non-.md,
  missing folder and empty selection notices) plus a QML-level test invoking
  `selectLessonUrls` with real `QUrl` values. `compileall` passed; `qmllint -I
  desktop/qml` clean for Main/HomeView/RunView/IconButton; `pipeline.doctor`
  20/20 OK; full offline suite once: **183 tests OK**. No AI request was made.
  The real KDE native file dialog still needs a physical desktop check.

## Enqueue more lessons while jobs run — 18 December 2026 (base d1ac346)

- **Controller queue (`desktop/controller.py`, `strings.py`):** `setPath`,
  `selectFolder`, `selectPaths` and `startChecklist` no longer drop input while
  jobs are active; they validate and append lessons to the existing queue with
  the shared `_start_generate_jobs`/`_enqueue_job` path (no cancel/restart,
  same generate/render semaphores, one request per added job). Appended jobs
  start queued (`Đang chờ`), become running on their first worker event, append
  at the end of `jobs`, and count separately (`{n} đang chờ`) until running. A
  path already queued/running is rejected with the short Vietnamese notice
  `Bài này đã có trong hàng đợi hoặc đang được rèn.` exposed as `queueNotice`
  (also appended to `statusText`); invalid input while busy sets the notice
  instead of clobbering the active batch's error state. `requestClose` now
  emits `closeReady` as soon as the last active job finishes cancelling, so
  closing while busy cannot race the queued worker-cleanup signal.
- **UI (`Main.qml`, `HomeView.qml`, `StudyForge.qmltypes`, `RunView.qml`):**
  top-bar and Home **Chọn bài…**/**Chọn thư mục…**, drop zone/window drop and
  `Ctrl+O` remain enabled while busy; output-folder change, job-affecting
  settings and `Ctrl+Enter` re-run stay disabled. The top bar shows
  `queueNoticeText`, folder/multi-file checklists still open and enqueue on
  confirm, and Run headings/counters switch from single to batch when a second
  job is added. `RunView.qml` itself needed no change (existing batch/queued
  rendering).
- **Tests + verification:** added fake-backend tests in `tests/test_jobs.py`
  for enqueue while running (existing job kept, new job at end as `Đang chờ`,
  counts update, one request each), duplicate rejected while running/queued
  with notice, parallel limits respected after adding jobs, plus a
  `tests/test_desktop.py` QML test for single→batch heading/counter switch.
  `compileall` passed; `pipeline.doctor` 20/20 OK; `qmllint` clean for
  Main/Home/Run/Library; full offline suite once: **181 tests OK**. Recaptured
  `docs/screenshots/batch/*.png` and inspected
  `running-plus-queued-{light,dark}.png` natively (running job + appended
  `Đang chờ` card, `Đang rèn 2 bài`, `1 đang chạy · 1 đang chờ`); README
  updated with the busy-time enqueue workflow; no AI requests made.

## Batch Run header/counts and Home card layout copy fixes — 18 December 2026 (base 5510e95)

- **Batch Run headings + counts (`RunView.qml`, `controller.py`,
  `strings.py`):** batch headers now aggregate the jobs — `Đang rèn N bài`
  while active, `Đã rèn xong N bài` when all succeed, `Xong D/T bài · F lỗi`
  (plus cancelled count when present) when finished with non-success jobs, and
  `Rèn chưa thành công` only when every job failed; single-job headings keep
  the existing state wording. `jobsOverallText` now emits separate non-zero
  counts (`1 xong · 1 lỗi · 1 đang chạy`; failed/cancelled are not counted as
  `xong`) and is empty/hidden for a single job. Batch subtitle uses
  `Mỗi bài một yêu cầu AI, không tự động thử lại.`; the header cancel button
  reads `Huỷ tất cả` in batch mode. In batch mode the header-level
  **Kiểm tra lại** / **Viết lại bằng AI** buttons and validation error line are
  hidden; per-job summary rows and the selected job detail row
  (`runDetailFailedActions`) keep the plain-Vietnamese validation error and
  actions. Single-job failed runs keep the header buttons/error line.
- **Home cards (`HomeView.qml`, `strings.py`):** recent cards now compute a
  per-row height (`recentFlow.cardHeightFor`) so all cards in the same row
  share the taller height when any card in that row shows **Kiểm tra lại**;
  the failed card button stays inside the card. Successful cards label
  non-fatal validation/LaTeX warning chips as `N mục cần chú ý`; failed cards
  retain `N lỗi kiểm tra` / `N lỗi LaTeX`.
- **Tests + verification:** updated existing queue/desktop expectations and
  added desktop tests for batch headings/counts/subtitle/cancel-all/all-success
  /2-of-3-failure/all-failed, hidden batch header actions with visible detail
  and summary actions, single-job wording/counter hiding, equal Home card
  heights with the failed revalidate button inside its card, and successful vs
  failed quality badge labels. `compileall` passed; `pipeline.doctor` 20/20 OK;
  `qmllint -I desktop/qml ...Main/RunView/HomeView/IconButton.qml` clean; full
  offline suite once: **177 tests OK**. Recaptured all light/dark
  `docs/screenshots/batch/` images and inspected them natively (clean Home
  history fixture, equal card heights, inside failure button, new headings,
  counts, subtitle and batch detail actions). README/docs updated. No AI
  request was made. Remaining limits unchanged: real concurrent OpenCode /
  provider rate limits and physical KDE Wayland checks remain unverified.

## Multi-lesson job queue, folder checklist, batch Run view and UI copy fixes — 18 December 2026 (base 4019037)

- **Config + OpenCode concurrency check:** `config.toml` `[flow]` adds
  `max_parallel_generate = 2` and `max_parallel_render = 1`. Inspected the
  installed OpenCode CLI/state (v2.5.1, no live request): `opencode run` talks
  to a shared background service (`~/.local/state/opencode/service.json`),
  stores sessions in SQLite WAL (`~/.local/share/opencode/opencode.db` plus
  `-wal`/`-shm`), and shares log/state/history/locks directories. The adapter
  creates a unique temp cwd with its own `opencode.json` per process, a fresh
  archived session per job (no `--session`/`--continue`), unique session ids
  and reads the model cache read-only; no project/config/session file conflicts
  exist across concurrent jobs, so only the existing pipeline steps are
  semaphore-bounded (no extra serialization). SQLite WAL/service locks are
  OpenCode's own concurrency handling; provider rate limits remain external
  and were not tested live.
- **Job queue (`desktop/controller.py`):** replaced the single worker with
  per-lesson `_Job` records (`path`, `kind: generate | revalidate`, `status`,
  run dir, events, summary) and independent `Worker` threads. `Worker` wraps
  the existing pipeline steps with `generate` and `render` semaphores (AI step
  releases before validate/render; diagrams+render holds the render slot; a
  revalidate job reuses/skips generate and takes no generate slot; waiting
  checks cancellation). Per-job failure/cancel isolation, duplicate active path
  rejection, per-job cancel (`cancelJob`), cancel-all (`cancel`), retry/rewrite
  and revalidate job slots, explicit `openJobPdf` (no automatic PDF opening for
  multi-job batches), rerun-directory isolation, aggregate lifecycle/active
  step for mascot (generating while any job runs, failed only when all
  finished and any failed, done when all done), and selected-job mirror
  updates that preserve single-lesson behavior. `shutdown`/close cancels and
  waits workers/loaders safely.
- **Choosing many lessons + checklist (`Main.qml`, `controller.py`,
  `strings.py`):** file dialog accepts multiple `.md` files
  (`FileDialog.OpenFiles`), multi-file drag-drop uses `selectPaths`, and
  **Chọn thư mục…** calls `selectFolder` which detects nested lessons and opens
  a modal checklist (title + path, all checked, toggle/select all/clear all,
  start selected) when more than one lesson is found; single-lesson folders
  keep the existing folder-path mode. All new strings live in
  `desktop/strings.py`.
- **Batch Run UI (`RunView.qml`, `HomeView.qml`, `Theme.qml` usage):** compact
  top job list with title, current step, `Theme.stateTone` tone dot, elapsed
  time, selected border and per-job cancel; selecting a job swaps the detailed
  timeline/log/prompt; aggregate progress line (`N/M xong · K lỗi`); header
  copy (`Huỷ`/`Huỷ tất cả`); all-finished multi-job summary card with **Mở
  PDF** links and **Kiểm tra lại** / **Viết lại bằng AI** per failed job; no
  auto-open for batches. Single runs keep one job card and old auto-open Read
  behavior. Failed-run copy now explains **Kiểm tra lại** (useful after app
  updates, no AI request) and **Viết lại bằng AI** (one new request), shows the
  first validation error in plain Vietnamese next to the buttons
  (`plainValidationError` mapping in `strings.py`), and Home cards use a small
  neutral trash glyph (`IconButton` `trash`) instead of a red text button; red
  remains only on the confirmation dialog action.
- **Tests + verification:** added `tests/test_jobs.py` (6 queue tests: N=5
  bounded generate/render limits with overlap, per-job failure isolation +
  aggregate state/plain error, per-job cancel and cancel-all, duplicate path
  rejection, folder checklist/single-folder/multi-path, real recorded-pipeline
  generate=1 request / revalidate=0 requests with distinct run dirs) and 3
  `BatchDesktop` QML tests (folder checklist untick/start, 3-job Run view
  selection/summary/mascot/open-PDF, neutral Home trash control), plus updated
  failed-run copy assertions. `compileall` passed; `pipeline.doctor` 20/20 OK;
  `qmllint -I desktop/qml ...Main/RunView/HomeView/IconButton.qml` clean; full
  offline suite once: **175 tests OK**. Offscreen light/dark screenshots
  committed under `docs/screenshots/batch/`
  (`run-3-jobs-{light,dark}.png`, `folder-checklist-{light,dark}.png`,
  `summary-all-finished-{light,dark}.png`,
  `failed-run-buttons-{light,dark}.png`, `home-delete-{light,dark}.png`),
  inspected natively (fixed header validation copy overlap, clock/thumbnails
  and clean checklist/Home background). README updated for non-technical users
  (batch workflow, one AI request per lesson, parallel setting); docs/ui.md,
  DEVELOPMENT, UI rules/design updated. No live AI request was made. Remaining
  limits: real concurrent OpenCode/provider rate-limit behavior and physical KDE
  Wayland dialog/drop/scaling checks were not verified; offscreen screenshots
  prove layout/state only.

## Saved-response re-check, source metadata, whitespace repair and layout polish — 18 December 2026 (base c47005c)

- **Shared validation (`pipeline/stages.py`):** `validate_response(text, md_text,
  lesson_dir, source_texts, cfg) -> (blocks, errors, warnings, facts)` now owns
  parse → sanitize → normalize → validate/heading-order and lead-in warnings.
  Both `stage2_and_gate` and `pipeline.run.revalidate` call it; existing live
  gate tests and step behavior stay unchanged.
- **Source metadata + revalidate (`pipeline/run.py`):** new runs write absolute
  `source_path` and `source_sha256` into `meta.json` at start (file mode lesson
  hash; folder mode mapping of every source file relative to `source_root`; file
  mode with sibling code also records `source_files_sha256`), preserving
  `mode`/`lessons`/`lesson`. `run.revalidate(run_dir, output_root, on_event=None,
  source_path=None)` verifies the latest `attempt*.raw.txt` and source hash,
  refuses clearly in Vietnamese on hash mismatch/missing raw/missing source,
  falls back for old runs without metadata only when the known source file
  exists and warns `source could not be verified as unchanged`, creates a NEW
  timestamped run dir (old evidence untouched), copies raw as `attempt0.raw.txt`,
  runs `validate_response` → diagrams → render → quality, writes
  `summary.json` with `pipeline_requests: 0`, `ai_requests: 0`,
  `revalidated_from`, original `prompt_version`, `source_verified`, and emits
  the same six step events with `generate` `reused`/`skipped` /
  `request_sent: false` / no tokens. `_generate` render tail extracted into
  `_render_validated_blocks` reused by both paths.
- **Whitespace repair + fixture (`pipeline/schema.py`):**
  `restore_whitespace_code_blocks` inside `normalize_lesson_blocks` copies the
  exact source fenced block and warns `code block <id> restored from source
  (whitespace)` only when horizontal whitespace differs; other changes still
  fail `code is not verbatim`. Added `tests/fixtures/startup_v9_live_ws/` from
  `20261218-154830-wvccmcrw`; exact b11 diff vs source is one extra space before
  `Kiểm tra kết quả khởi tạo` (source has 18 spaces, b11 has 19 after
  `src/main.c`). The fixture fails raw validation on b11 and passes only after
  the repair.
- **Desktop UI (`desktop/controller.py`, `HomeView.qml`, `RunView.qml`,
  `Main.qml`, `strings.py`, `StudyForge.qmltypes`):** failed validate runs with
  saved raw responses expose `canRevalidate`; RunView and Home failure
  diagnostics show primary **Kiểm tra lại (không tốn lượt AI)** and relabelled
  **Viết lại bằng AI (1 lượt)** retry; failed Home history cards expose
  `canRevalidate`/re-check and the controller passes the known source path for
  old runs, displays the unverified-source notice in Run/Home/Read, marks the
  reused generate step as `Dùng lại phản hồi AI đã lưu (không tốn lượt AI)` and
  keeps requests at 0. Re-check skips OpenCode doctor rows and uses one Worker.
- **Quality + layout (`pipeline/quality.py`, `render/latex.py`,
  `desktop/strings.py`):** language-check-skip, code-restored and
  source-unverified warnings classify as info (`language_check_skipped`,
  `code_restored`, `source_unverified`), keeping `other_warning` for unknown
  warnings; summary boxes and list items containing inline code use
  `\RaggedRight` while body paragraphs stay justified.
- **Tests + replay + visual evidence:** added 9 tests in `tests/test_revalidate.py`,
  quality/renderer assertions and 3 desktop UI tests; full offline suite:
  **166 tests OK**; `compileall` passed; `pipeline.doctor` 20/20 OK; `qmllint`
  clean. Offline `run.revalidate` replay of `startup_v9_live` into
  `out/revalidate-startup-v9/lesson.pdf`: 33 pages, 196 blocks (same as earlier
  replay), 0 requests, 0 AI requests, source unverified fallback, PDF audit
  passed all checks, quality `attention: []` and info = 2 summaries skipped,
  2 trimmed, `source_unverified`, `language_check_skipped`, prose ratio 1.361.
  Screenshots committed under `docs/screenshots/revalidate/`:
  `failed-run-buttons-{light,dark}.png`, `summary-before-light.png`,
  `summary-after-light.png`; inspected natively. README/docs updated; no AI
  request was made.

## Safe lesson/run deletion to system Trash — 18 December 2026 (base c1cfdce)

- **Controller/path safety (`desktop/controller.py`):** history scan now also lists
  failed run directories with saved evidence (summary/meta/attempt/last_errors/log)
  and adds `lessonDir`/`runCount`/`failed` per entry; `_guard_trash_target`
  resolves symlinks and accepts only lesson (depth 1 with runs) or run (depth 2
  run dir) paths strictly inside the configured output root, refuses symlink
  final targets, directories with missing structure, and protected repo `out/`
  and `tests/fixtures/` paths; `trashRun`/`trashLesson` are refused while a run
  is active, reject targets containing the selected source lesson, close an open
  Read document back to Home first, move the directory atomically to the
  freedesktop Trash via `QFile.moveToTrash` (no permanent-delete fallback; creates
  missing XDG Trash dirs), leave everything untouched with a clear Vietnamese
  error on failure, refresh history immediately, and expose `trashMessage` /
  `trashMessageError`.
- **Home UI (`HomeView.qml`, `strings.py`, `StudyForge.qmltypes`):** each recent
  card has a themed **Xóa** button; the confirmation Popup defaults focus to
  **Huỷ**, states lesson title, run count, Thùng rác and restore, offers **Lần
  chạy này** vs **Cả bài (N lần chạy)**, and disables deletion while busy. Failed
  runs show the failure chip/“Không tạo được PDF” and are not opened as PDFs.
  After deletion a success/error notice appears in Home (e.g. **Đã chuyển vào
  Thùng rác**). `desktop/capture.py --trash` generates screenshots.
- **Tests + evidence:** new `TrashDeletion` tests cover inside/outside/symlink/
  fixtures path guard, Trash failure leaves files untouched, deleting one failed
  run vs whole lesson (both runs), running lesson refusal, deleting an open Read
  lesson returns Home, and the QML delete dialog default focus/scope/refresh.
  Full offline suite once: **153 tests OK**; `compileall` passed; `pipeline.doctor`
  passed 20/20; `qmllint` clean for HomeView. Screenshots committed under
  `docs/screenshots/trash/` (`home-delete-{light,dark}.png`,
  `confirm-dialog-{light,dark}.png`, `home-after-delete-{light,dark}.png`);
  inspected natively (dialog text, default Huỷ, 2-run scope, banner and list
  refresh). README and `docs/ui.md` updated. No AI request was made.

## Validator language false positive and Startup v9 replay — 18 December 2026 (base fa313cb)

- **Diagnosis (case b, false positive):** desktop run directories present under
  `~/.local/share/StudyForge/out/Bai_04_Startup/` are
  `20261218-154830-wvccmcrw` (`last_errors.txt`: `b11` code tree verbatim
  whitespace + `b52` language) and `20261218-155554-ockn9sam` (only `b46`
  language); no third earlier directory exists on disk. Both language errors
  are the same source block text `Mở project/linker/stm32f103c8.ld:` (theory,
  `source`) matching lesson line 204. Old check: 33 chars, 7 alpha tokens,
  1 Vietnamese diacritic character = 0.143 < 0.15 on both block and source span.
  After excluding the file path only 1 natural-language word (`Mở`) remains;
  the block is technical lead-in text, not translated prose.
- **Validator fix (`pipeline/schema.py`, `pipeline/stages.py`):** language
  check now removes inline/fenced code, Markdown/URLs, technical tokens (paths,
  dots, digits, hyphens/flags, snake_case/CamelCase/acronyms, CLI commands,
  source code tokens) and source-verbatim quoted material; locates the block's
  source span (normalized/plain match, best source sentence fallback, else
  lesson) and skips the Vietnamese requirement when that span is not
  predominantly Vietnamese prose (same 0.15 threshold, minimum 8 natural
  words); blocks below 8 natural words never fail and emit a logged warning
  when the old naive measurement would have flagged them (`b46` now warns).
  `validate(..., warnings=...)` passes skip warnings to stage logging/step
  warnings; translated Vietnamese prose still fails with the original error.
  No prompt change; `PROMPT_VERSION` remains 9. The initial replay audit also
  exposed missing visible source URLs for Markdown links in a theory bullet
  list; `render/latex.py` now shows URLs for theory/list links like tables and
  a renderer assertion covers it.
- **Fixture + tests:** committed latest failed run at
  `tests/fixtures/startup_v9_live/` (lesson sources/assets, `attempt0.raw.txt`,
  `master_prompt.txt`, `meta.json`, failed `summary.json`, `logs/run.log`);
  added fixture validation regression (198 raw blocks → 196 normalized blocks,
  12 summaries kept, 4 normalize warnings + `b46` skip warning), synthetic
  translated prose still fatal, command/path-heavy block warns instead of
  failing, and non-Vietnamese source-span block allowed. Focused
  validation/replay/renderer/events: **68 tests OK**; full offline suite once:
  **147 tests OK**; `compileall` passed; `pipeline.doctor` 20/20 OK.
- **Replay + visual evidence (no AI request):**
  `out/replay-startup-v9/lesson.pdf` — 33 PDF pages (30 numbered body pages),
  433,494 bytes, 196 blocks/manifest parity, 50/50 outline bookmarks, 12
  `Tóm tắt nhanh` summary boxes kept/2 dropped (`b194`, `b197`), 26 unknown
  terminal panels all show `Chạy lệnh để xem đầu ra` (0 known-empty, 0 false
  no-output claims), 0 raw Markdown links, 0 orphan headings, 0 LaTeX errors;
  `out/replay-startup-v9/pdf-audit.json` passed all checks including
  `markdown_links` (5/5 visible URLs); `quality.json` attention 1
  (`other_warning` = b46 language-skip warning), info 2 summaries skipped + 2
  trimmed + prose ratio 1.361 report-only. Native review of the 33-page contact
  sheet plus full pages 1, 2, 4, 5, 18, 30, 33 (cover, TOC, summaries, unknown
  terminal panels, tables, references); screenshots committed under
  `docs/screenshots/pdf-quality-v9/`. No live provider request was made.

## Three-state main view — Phase C.1 meaningful warnings (base c9e6116)

- Scope: quality report item classification, no-internal-id diagram naming,
  separated attention/info UI, tests, v2 screenshots, README/docs. No AI
  requests, no new dependencies, no PDF changes.
- Report classification (`pipeline/quality.py`, `QUALITY_VERSION = 2`):
  - `_classify_items` splits items into `attention` ("Cần chú ý") and `info`
    ("Thông tin"). Attention contains missing/unusable source assets, diagram
    placeholders (deduplicated when both original and `blockNNNN` renderer ids
    are reported; caption stripped of its unavailable-reason parenthetical and
    chapter resolved from heading blocks), dangling lead-ins, outline mismatch,
    LaTeX errors and unknown/other real warnings. Info collapses all dropped
    summaries into one `{"code": "summaries_skipped", "count": N}` item (trimmed
    summaries likewise), plus the report-only prose ratio item.
  - No internal block ids are emitted into attention items. `quality.json`
    keeps raw warnings alongside `attention`/`info` plus counts; version bump
    invalidates old cached reports. UI formatting lives in
    `desktop/strings.py:quality_item_text` (e.g. `Hình 'Ảnh bảng mạch thực tế'
    trong chương 'Sơ đồ mạch' chưa có ảnh, đang hiện khung chú thích`,
    `Không tạo tóm tắt cho 6 chương ngắn`).
- UI (`ReadContextPane.qml`, `desktop/controller.py`, `desktop/strings.py`):
  - Quality rows show **Cần chú ý** count (chip counts only attention items)
    with expandable plain list; **Thông tin** is a muted, collapsed sub-list
    (chevron + muted title/items) containing collapsed skipped-summary line and
    prose ratio. Removed the old mixed "Cảnh báo" list and standalone prose line.
  - Visual review found expanded attention/info chevrons still pointed right
    because `IconButton.qml` Canvas did not repaint on `glyph` changes; added
    `onGlyphChanged` repaint to the shared component, recaptured and rechecked
    clean.
- Verification (offline, no live provider/AI request):
  - Recorded fixture replays: `c-to-elf` -> attention 2 (`lead_in`,
    `lead_in_multiple`), info 1 (prose ratio 0.96); `vi-gpio` -> attention 2
    (`asset_missing` `assets/board-photo.png`; `diagram_placeholder` caption
    `Ảnh bảng mạch thực tế`, chapter `Sơ đồ mạch`), info 2
    (`summaries_skipped` count 6, prose ratio 1.00).
  - Captured `docs/screenshots/quality/{c-to-elf,vi-gpio}-{light,dark}-v2.png`
    and `vi-gpio-warnings-light-v2.png` (v1 images kept). Native inspection:
    collapsed light/dark views show `Cần chú ý 2` and muted collapsed
    `Thông tin`; expanded view shows the two plain attention lines without
    `img-board`/`block0005`, and muted `Thông tin` with
    `Không tạo tóm tắt cho 6 chương ngắn` + `Tỉ lệ văn bản (chỉ tham khảo): 1.00`;
    chevrons update and nothing clips.
  - Tests updated for classification, caption/chapter naming, no internal ids,
    attention count vs info sub-list, collapsed/expanded states, no-attention
    state. `.venv/bin/python -m compileall -q pipeline backends render desktop
    tests` passed; `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml`
    clean; focused `tests.test_quality`, `tests.test_desktop.ReadQualityPanel`,
    `tests.test_events` vi-gpio real-render case passed; full offline suite run
    once: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s
    tests -v` → **143 tests OK**.
  - README screenshots/text and `docs/ui.md`/`docs/ui-design.md` updated.
- Remaining limits: offscreen screenshots prove layout/state only; physical KDE
  Wayland scaling/dialog/drop checks remain unverified. No live AI request made.

## Three-state main view — Phase C Read quality panel (base ac4d3cf)

- Scope: reusable audit module + quality report writing/caching, Read right-pane
  **Chất lượng** section above **Lần chạy**, AI-marker page navigation, strings,
  capture, tests and docs. No live provider/AI request, no new dependencies, no
  PDF mutation, no Qt imports in `pipeline/`.
- Report data:
  - Moved the deterministic audit logic from the skill script to
    `pipeline/pdf_audit.py` (Qt-free, importable; `ROOT` adjusted) and kept
    `.opencode/skills/studyforge-pdf-quality/scripts/pdf_audit.py` as a thin
    wrapper preserving the CLI and module helper surface used by existing tests.
    Extended `check_outline` to optionally accept source text or a block-derived
    outline and still return bookmark counts when no source is available;
    extended `check_length` to accept source text.
  - Added `pipeline/quality.py`: `build_quality_report` reuses the audit helpers
    for pages, bookmarks/TOC match (against canonical source headings when the
    source is available, else `blocks.json` heading blocks, else unknown),
    LaTeX-error count from the render/summary/log fallback, AI-marker count and
    sorted 1-based page numbers (both localized markers, NFKC-normalised),
    warnings (summary warnings + lead-ins), and report-only prose ratio.
    `write_quality_report` stamps PDF size/mtime and atomically writes
    `quality.json` next to the PDF; `read_cached_quality` rejects stale or
    unavailable reports; `load_or_compute_quality` reuses a valid cache or
    computes once and caches.
  - `pipeline/run.py` writes `quality.json` after each successful render before
    the `done` event (safe fallback report if report generation hits a broken
    test PDF; never fails the PDF build).
- Desktop (`desktop/controller.py`, `desktop/strings.py`,
  `desktop/qml/StudyForge/{Main,ReadContextPane}.qml`, `StudyForge.qmltypes`):
  - Added `QualityLoader` QThread (off the UI thread) and typed `Controller`
    `quality`/`qualityState` properties with generation guards. Opening a
    rendered, history or local PDF sets `checking` immediately, loads or computes
    the report off-thread, caches `quality.json`, and updates UI via signals;
    loaders are released safely across teardown (no UI-thread audit work).
  - Read right pane has collapsible **CHẤT LƯỢNG** above **LẦN CHẠY** with plain
    Vietnamese rows (Số trang; Mục lục count + match/unknown status; Lỗi LaTeX
    red/bold when > 0; Phần AI viết; Cảnh báo count + expandable plain-language
    list; Tỉ lệ văn bản (chỉ tham khảo) muted and never an error), a short
    `Đang kiểm tra…` state and error state. All labels/warning phrasings live in
    `desktop/strings.py`.
  - Button **Nhảy tới phần AI viết tiếp theo** jumps `PdfMultiPageView` to the
    next unique page containing an AI marker in ascending order, wraps to the
    first page, shows `x/y` (current AI page index, or next target while between
    pages), is disabled with the note `PDF này không có phần nào do AI viết.`
    when `ai_pages` is empty, and only calls `goToPage` (PDF bytes unchanged).
- Verification (all offline, no live provider/AI request):
  - Recorded-fixture replay renders through the real pipeline: `c-to-elf`
    (`tests/fixtures/c_to_elf_v7_live`) -> 43 pages, TOC 68/68 matched, 0 LaTeX
    errors, **0 AI parts** (`ai_pages: []`), 2 warnings (captured v7 lead-ins),
    prose ratio 0.96; `vi-gpio` (`tests/fixtures/vi_gpio_v8_live`) -> 4 pages,
    TOC 7/7 matched, 0 LaTeX errors, **1 AI part on page 4**, 9 warnings, prose
    ratio 1.00. Opened both in the offscreen app and captured
    `docs/screenshots/quality/c-to-elf-{light,dark}.png`,
    `vi-gpio-{light,dark}.png` and `vi-gpio-warnings-light.png` (1180x760).
    Native image inspection round 1: the four light/dark captures are clean
    (quality rows, match status, disabled note/AI button, contrast, no clipping);
    round 2: expanded warnings list wraps in the pane and stays readable. No
    visual corrections were needed.
  - Tests: `.venv/bin/python -m compileall -q pipeline backends render desktop
    tests` passed; `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml`
    clean; focused `tests.test_quality`, `tests.test_desktop.ReadQualityPanel`
    and `tests.test_events.FixtureStepEvents.test_vi_gpio_v8_recorded_fixture_events_and_real_render_facts`
    passed; full offline suite run once:
    `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v`
    → **143 tests OK** (covers report creation, cache reuse/stale signature,
    off-UI-thread blocking/responsiveness, chip/row values, warnings expansion,
    jump order/wrap-around/PDF bytes unchanged, no-AI state, section collapse,
    and quality.json creation in the real render pipeline).
  - README, `docs/ui.md`, `docs/ui-design.md`, UI rules, `docs/DEVELOPMENT.md`,
    `docs/BACKLOG.md`, `TASKS.md` updated. Multiple PDF tabs skipped and recorded
    in `docs/BACKLOG.md` (single-document controller/reader/quality state would
    make tabs a cross-cutting change).
- Assumptions / remaining limits: offscreen screenshots prove layout/state only;
  physical KDE Wayland fractional scaling/dialog/drop checks remain unverified.
  Bookmark/TOC inspection reuses the existing optional `pypdf` path from
  `pdf_audit.py` (if unavailable, entries/match report unknown rather than
  failing or blocking). No live provider request was made; the c-to-elf fixture
  has no AI-written blocks, so its 0-AI state is real, not mocked.

## Fedora RPM dependencies and clean-system verification (base 74a4949)

- Scope: `packaging/studyforge.spec`, `README.md`, `docs/DEVELOPMENT.md` and
  status docs only; no application code changed, no AI requests.
- `packaging/studyforge.spec`: retained `BuildArch: noarch`; replaced the
  Python-only `Requires` with verified Fedora 45 runtime dependencies:
  `python3`, `python3-pyside6`, `qt6-qtdeclarative`, `qt6-qtpdf`,
  `python3-markdown-it-py`, `python3-pillow`, `texlive-xetex`, `latexmk`, the
  21 `tex(_*.sty)` virtual provides checked by `pipeline.doctor`
  (`fontspec`, `polyglossia`, `geometry`, `xcolor`, `graphicx`, `longtable`,
  `array`, `ragged2e`, `fvextra`, `tcolorbox`, `tikz`, `float`, `caption`,
  `titletoc`, `titlesec`, `hyperref`, `xurl`, `preview`, `tabularx`,
  `colortbl`, `needspace`), `google-noto-serif-fonts`,
  `google-noto-sans-fonts`, `google-noto-sans-mono-fonts`,
  `dejavu-serif-fonts`, `dejavu-sans-mono-fonts`, `librsvg2-tools`,
  `bubblewrap` and `util-linux`. Every provider was verified with
  `dnf repoquery --whatprovides` on Fedora 45. OpenCode CLI is not required;
  the description notes it must be installed separately.
- Clean rootless-podman `fedora:45` container (podman 6.1.3):
  - `packaging/build_rpm.sh` built
    `build/rpm/RPMS/noarch/studyforge-0.1.0-1.fc45.noarch.rpm` (and SRPM).
  - `dnf install` pulled 1089 packages: **Total size of inbound packages is
    1 GiB. Need to download 1 GiB. After this operation, 3 GiB extra will be
    used (install 3 GiB, remove 4 MiB).** These are the README disk figures.
  - `PYTHONPATH=/usr/share/studyforge python3 -m pipeline.doctor` reported
    every check OK except `[MISSING] opencode` and
    `[MISSING] OpenCode login check unavailable (FileNotFoundError)`, both
    because OpenCode is intentionally absent; exit 1.
  - Replayed recorded fixtures through the installed pipeline without AI
    (recorded `attempt0.raw.txt` response stub, real installed renderer):
    `c_to_elf_v7_live` produced a 406,326-byte PDF and `vi_gpio_v8_live`
    produced an 80,347-byte PDF.
  - Nested bubblewrap failed under default rootless podman and with
    `--security-opt seccomp=unconfined` / `--cap-add=ALL` alone. The narrow
    option combination that allowed the unchanged app sandbox was
    `--security-opt label=disable --security-opt unmask=all --cap-add=SYS_ADMIN`
    (`--privileged` also worked but was not used; no app sandbox changes).
  - Desktop launch from installed files (`/usr/share/studyforge/desktop`):
    `/usr/bin/studyforge` stayed alive offscreen (5 s timeout exit 124) and an
    installed-module window grab produced a 1180x760 screenshot, inspected
    natively.
  - `dnf remove studyforge` removed the package and 1058 dependencies;
    `rpm -q studyforge` reports not installed and `rpm -ql` packaged
    files are gone. Only `__pycache__` files/directories created under
    `/usr/share/studyforge` by root test runs remained (a normal user cannot
    write there; build-time `%install` strips pycache).
- README `Cài đặt` now documents downloading/building the RPM, one
  `sudo dnf install` command, 3 GiB disk free / 1 GiB download, OpenCode
  official install page link plus sign-in, and launching from the menu; the
  manual dependency list was removed and the user-level installer remains
  only in `docs/DEVELOPMENT.md`. `docs/DEVELOPMENT.md` RPM notes list the
  declared `Requires`, container options, uninstall command and OpenCode
  manual step.
- Verification: `.venv/bin/python -m compileall -q pipeline backends render
  desktop tests` passed; full offline suite run once:
  `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v`
  → **138 tests OK**. Final RPM rebuild with `packaging/build_rpm.sh`
  succeeded after README edits. No live provider/AI request was made.
- Remaining note: when `opencode` is absent, doctor's login row detail is
  `check unavailable (FileNotFoundError)`; the missing-CLI row already reports
  `[MISSING] opencode`. Physical-desktop dialog/drop/Wayland scaling checks
  remain unverified; container desktop proof is offscreen only.

## Three-state main view — Phase B.1 run-view polish (base 59e28ad)

- Desktop-only polish (`desktop/qml/StudyForge/{Main,RunView,SideRail,Workshop,HomeView}.qml`,
  `desktop/controller.py`, `desktop/strings.py`, `desktop/capture.py`,
  `desktop/qml/StudyForge/StudyForge.qmltypes`, `tests/test_desktop.py`, UI docs):
  - Single action location: top bar keeps the lesson path and file pickers but
    has no Cancel/Retry/Run action while the Run view is shown; Cancel and
    Retry live only in the run header.
  - Run header title follows state (`Đang rèn tài liệu`, `Rèn chưa thành công`,
    `Đã huỷ`, `Đã xong`); the internal stage chip (`Giai đoạn 2`) is removed.
  - Plain Vietnamese failure messages mapped from failure kind (invalid AI
    response format, validation failed, LaTeX render failed, OpenCode not
    signed in, cancelled, doctor/generation fallbacks), each noting that retry
    costs one new AI request. `plainError` drives Run step detail, Workshop and
    bottom status, and Home diagnostics; technical message + validation errors
    remain in **Chi tiết** and the event log only.
  - Step detail text wraps to at most two lines with the full text in its
    tooltip; counts no longer ellipsis mid-word. Right section label is
    `PROMPT GỐC` (no truncated suffix).
  - During a run, compact **Model & sử dụng** sizes to its content and shows
    request count, tokens (in/out, grouped digits) and elapsed seconds as soon
    as step events report them; partial summaries preserve live values.
- Verification (offline, no live provider/AI request):
  - `.venv/bin/python -m compileall -q pipeline backends render desktop tests`
    and `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml` passed.
  - Focused desktop module passed; full offline suite run once:
    `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v`
    → **138 tests OK** (includes new run-view polish assertions for headings,
    plain failures, tooltip/detail limits, live usage and hidden top-bar
    actions).
  - `desktop/capture.py --run-view` generated
    `docs/screenshots/run-view/{run-generate,run-validate,run-failed,run-cancelled,read-status}-{light,dark}-v2.png`
    (v1 images and `contact-sheet.png` preserved), plus
    `contact-sheet-v2.png`; inspected natively in 2 rounds (round 1 expanded
    Workshop plain-message line limit so full retry sentence fits; round 2
    clean). No pipeline, backend, renderer or config changes.
- Remaining limits: offscreen screenshots prove layout/state only; physical KDE
  Wayland fractional scaling, hover/tooltip and live-run timeline checks remain
  unverified; no live AI request was made.

## Three-state main view — Phase B run timeline (base bd5272e)

- Pipeline step events (`pipeline/run.py`, `pipeline/stages.py`, `render/latex.py`):
  `pipeline.run` now emits `kind: "step"` events for `read`, `prompt`, `generate`,
  `validate`, `diagrams` and `render` with `started_at`/`ended_at`/`duration_s`
  and only facts the pipeline knows: read (title, heading/image/code counts,
  missing-asset warnings), prompt (version, chars, layers), generate (request
  sent, receiving phase without invented counts/percentages, provider-reported
  tokens when available), validate (block count, warnings, summaries kept/
  dropped, terminal output states), diagrams (embedded/TikZ/degraded) and render
  (page count, LaTeX errors, PDF path). Failure/cancellation finalizes the active
  step with a short redacted message; finalized events are persisted as
  `summary.json` `events` (running updates are live-only). `Renderer` gained
  `prepare_diagrams()` plus `page_count`/`latex_errors`; `stage1` reports
  prompt facts and `backend.run` accepts an optional `on_start` hook.
  - Tests added in `tests/test_events.py` against the recorded
    `vi_gpio_v8_live` (real renderer: 4 pages, 0 LaTeX errors, diagrams 1/1/1;
    validate 16 blocks, 6 warnings, 0/6 summaries, 0/1 output states) and
    `c_to_elf_v7_live` (302 blocks, 2 lead-in warnings, 9/36 output states, 5
    embedded diagrams), plus validation-failure and cancellation step marking.
- Run state UI (`desktop/qml/StudyForge/RunView.qml`, `Main.qml`,
  `controller.py`, `strings.py`): the Phase A shell is replaced by the vertical
  five-step timeline (Đọc bài → Lắp master prompt → AI viết → Kiểm tra → Dàn
  trang) with done/running/pending/failed/cancelled Canvas icons, one
  event-derived detail line, observed duration, Cancel/Retry, collapsible short
  event log and the read-only master prompt section on the right; no percentages
  or time estimates. Every visible string is in `desktop/strings.py`. Pipeline
  failures/cancellations keep the timeline visible with the active step marked
  until Trang chủ (which still shows Home diagnostics); doctor/input failures
  still go to Home. Bít wires the previously reserved `validating` and
  `diagram` sprites from `validate`/`diagrams` step events in `mascot.json` /
  `Mascot.qml` / `WorkshopPanel.qml`; `imagegen` remains reserved.
- Read leftovers (`Main.qml`): bottom status shows `Đang đọc trang x/y` while
  reading (outside Read the Workshop settle idle message is preserved); long
  Read header titles are single-line, elided with `…`, with the full title in a
  tooltip. `test_thumbnail_cache_rendered_off_ui_thread_and_reused` no longer
  depends on mtime/timing: it waits for loader completion and counts
  `_render_cropped_thumbnail` calls (asserting one render on first load and
  cache reuse without rerender on second load), still off the UI thread; it
  passed 20 consecutive runs.
- Verification (all offline, no live provider/AI request):
  - `.venv/bin/python -m compileall -q pipeline backends render desktop tests`
    passed; `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml` clean.
  - Full offline suite run once:
    `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v`
    → **137 tests OK**.
  - `desktop/capture.py --run-view` generated
    `docs/screenshots/run-view/{run-generate,run-validate,run-failed,run-cancelled,read-status}-{light,dark}.png`
    (1180×760 offscreen; mocked step events for run states, recorded real
    renderer for Read) plus `contact-sheet.png`; inspected natively in 2 rounds
    (round 1 fixed the cancelled capture to wait for the cancelled outcome;
    round 2 clean). No AI request was made.
- Assumptions / remaining limits: offscreen screenshots prove layout/state only;
  physical KDE Wayland fractional scaling, hover/drop and live-run timeline
  checks remain unverified. Read status screenshot uses the recorded real sample
  PDF; run-state screenshots use mocked step events matching the pipeline event
  schema (covered by fixture pipeline tests). Phase C Read quality pane remains
  in `docs/BACKLOG.md`; `imagegen` mascot stays reserved.

## Three-state main view — Phase A.2 polish (base d67426f, branch ui-mascot)

- Document title resolution (`_resolve_document_title` in `desktop/controller.py`):
  manifest/summary title first (`manifest.json`/`manifest.latex.json` or
  summary/meta explicit title keys), then PDF metadata title via
  `QPdfDocument.metaData(Title)`, then lesson/PDF file name. History loader
  resolves it off the UI thread, Worker `_emit(done)` resolves it off the UI
  thread, `openLocalPdf` uses PDF metadata title else file stem; recent cards,
  history list and the Read header now show the lesson title (recorded sample:
  "Bài 1: Điều khiển LED bằng GPIO" instead of "lesson"). Read header wraps
  instead of eliding.
- Cover thumbnails: `_pdf_preview` (cache version `v3`, still in the
  HistoryLoader QThread) renders page 1 at 720 px, detects the cover title band
  from dark-pixel row projection ignoring the left accent strip, crops a 2.65:1
  band around it (title + source strip), and falls back to the first content
  page crop when the cover crop is mostly blank (<0.15% ink). Cached PNGs reuse
  without rerendering; Home/Library cards fill their frames with the crop.
- Read light theme: reader sits on a `surfaceSunken` rounded surface with a
  subtle frame border so the white page edge is clearly visible in both themes.
  Outline now tracks a single current row (`currentOutlineRow`, synced from
  `currentPage`/click) with one accent+bold style; every other entry is normal
  text style (level indentation retained).
- State consistency: Workshop status line and the window bottom status line
  both show the idle message whenever Mascot is idle/resting while Controller
  state is Done/Cancelled; no "Chờ" beside "Đã xong…".
- Small items: drop-zone icon/text group centred; labels renamed "Số request
  AI" and "Vòng sửa"; Home left column left empty under Xưởng (chosen simpler
  option; history remains in centre Gần đây and Thư viện tab).
- Verification (all offline, no live provider/AI request):
  - `.venv/bin/python -m compileall -q pipeline backends render desktop tests`
    passed; `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml` clean.
  - Added/updated desktop tests for title priority, cover crop + blank-cover
    fallback, single outline highlight, Workshop idle status settle, Read
    context labels/surface and recorded lesson title. Full offline suite run
    once: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q`
    → **101 tests passed, 1 pre-existing skip**.
  - `desktop/capture.py --main-view` generated
    `docs/screenshots/main-view/{home,read}-{light,dark}-v3.png` (v1/v2 and old
    contact sheets preserved) from recorded real renderer output with mocked
    doctor checks. `contact-sheet-v3.png` rebuilt and v3 images + contact sheet
    inspected natively in 2 rounds (round 1 fixed Read header title wrap; round 2
    clean).
- Assumptions / remaining limits: canvas boards remain unavailable; hover and
  physical interactions/fractional scaling remain unverified on physical KDE
  Wayland; PDFs whose page 1 has no dark text fall back to page 2 crop, and
  fully blank PDFs fall back to the rendered page; no second locale exists
  (strings table ready); Phase B/C unchanged.

## Three-state main view — Phase A.1 polish (base 62b0f02, branch ui-mascot)

- Centralized all desktop UI/status strings in `desktop/strings.py` (Vietnamese
  table, locale-selectable) and exposed `Controller.tr(key)`; QML helper bindings
  format placeholders locally. Dialogs, buttons, settings, details, Workshop
  states/messages, status lines/errors, nav, Home/Read/context pane and prompt
  bar are Vietnamese; model ids, paths, code, prompt/PDF content and tool names
  stay as data.
- Home: top bar shows only brand + theme + settings until a lesson path is
  selected, then reveals the path field, Run and file buttons. Left column is
  nav + Workshop only; no Model & usage panel; library list lives under the
  **Thư viện** tab in the centre (`LibraryView.qml`, `libraryList`). Heading is
  "Rèn bài học thành giáo trình"; drop zone has a dashed accent Canvas border,
  light accent tint, upload icon and hover/drop highlight; recent-card thumbnail
  uses crop-top `PreserveAspectCrop` filling its frame.
- Read: left column is outline-first with compact Workshop strip (small Bit +
  state label) and no Model & usage; right pane keeps Lần chạy and adds a
  collapsible Prompt gốc section; the second Bit and Read bottom master-prompt
  bar are removed. Document title replaces "Tài liệu đang đọc"; context field is
  "Giới hạn ngữ cảnh" with grouped digits (`1.000.000`); fit-width remains the
  default. Workshop card padding is `Theme.s3` with separated sprite/props.
- Verification (all offline, no live provider/AI request):
  - `.venv/bin/python -m compileall -q pipeline backends render desktop tests`
    passed; `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml` clean.
  - Updated desktop tests for Vietnamese strings/visibility rules, top-bar
    selection state, Home rail contents, library tab, Read outline-first/compact
    Workshop/right-pane fields/document title/prompt section, and toolkit-only
    token scan. Full offline suite run once:
    `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q`
    → **98 tests passed, 1 pre-existing skip**.
  - `desktop/capture.py --main-view` generated
    `docs/screenshots/main-view/{home,read}-{light,dark}-v2.png` (old v1 images
    and `contact-sheet.png` preserved) from recorded real renderer output with
    mocked doctor checks; `contact-sheet-v2.png` rebuilt with Pillow and all four
    v2 screenshots + labels inspected natively in 2 rounds (round 2 clean).
- Assumptions / remaining limits: canvas boards "Ý tưởng 1–3" remain unavailable
  so layout follows the written A.1 brief; hover highlight is implemented and
  inspectable at runtime but not captured in static screenshots; the optional
  environment-status row is absent in captures because doctor checks are mocked
  empty (covered by unit test); physical KDE Wayland interactions, fractional
  scaling and live desktop hover/drop remain unverified; Phase B/C unchanged.

## Three-state main view — Phase A (base 436538b, branch ui-mascot)

- Added left-column navigation (Trang chủ / Thư viện / Đang đọc) above the
  constant Workshop panel. Controller now exposes automatic `mainView`
  (`Home`/`Run`/`Read`), `showHome`/`showRead`, per-PDF reading progress
  (`lastPage`/`setLastPage` with QSettings keys derived from the resolved PDF
  path), `environmentStatus` from doctor events, and `latexErrors` from run
  summaries. History items carry `pageCount`, cached thumbnail URI, `lastPage`,
  `progress`, `validationErrors` and `latexErrors`.
- Home state (`HomeView.qml`) implements heading/explanation/actions (Chọn bài,
  Chọn thư mục, Mở PDF), a large drop zone reusing the window-wide DropArea,
  three step cards (Chọn bài → Rèn → Đọc & kiểm tra), a Gần đây grid of history
  cards with first-page QtPdf thumbnails, title, page count, date and reading
  progress, conditional status chips only when data exists, visible Ctrl+O /
  Ctrl+Enter hints, and failure/cancellation diagnostics without placeholder
  rows. `Ctrl+O` opens the lesson picker; the master prompt panel stays available
  on Run/Read and on failure/cancellation Home diagnostics.
- Run state is an honest Phase A shell (lifecycle chip, status line, Cancel,
  one-request reminder). Read state keeps the existing QtPdf reader and moves
  the outline into the left column; adds a right context pane
  (`ReadContextPane.qml`) with collapsible **Lần chạy** (only existing fields) and
  **Xưởng** (compact Bit), plus a bottom bar with page x / y, reading progress
  bar and zoom/fit controls. The last page per PDF is saved on page change and
  restored after document ready (verified across a fresh QML engine/window).
- Thumbnails are rendered with `QPdfDocument.render` on an opaque white page in
  the background `HistoryLoader` QThread and cached on disk under
  `$XDG_CACHE_HOME/StudyForge/thumbnails` (path+mtime+size hash, atomic replace);
  cached files are reused without rerendering. Idle Model & usage collapses to
  model name plus environment status only if a doctor result is already
  available; full run fields live in the Read pane only when present, with no
  `—` placeholder rows.
- Verification (all offline, no live provider/AI request):
  - `.venv/bin/python -m compileall -q pipeline backends render desktop tests`
    passed; `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml` clean.
  - Focused new tests passed: main-view context switching/nav, last-page
    persistence/restore, thumbnail cache off-UI-thread/reuse, idle placeholder
    absence + Theme-token-only QML scan, doctor environment status.
  - Full offline suite run once:
    `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q`
    → **97 tests passed, 1 pre-existing skip** (recorded live response absent).
  - `desktop/capture.py --main-view` generated `docs/screenshots/main-view/`
    (`home-light.png`, `home-dark.png`, `read-light.png`, `read-dark.png`,
    1180×760) from the recorded real renderer output (doctor checks mocked
    empty, so the optional environment-status row is absent in screenshots;
    its behavior is covered by a unit test). Older `docs/screenshots/desktop/`
    and `mascot/` evidence was preserved. Native image inspection: round 1
    found transparent dark thumbnail + prompt panel hiding Home progress card;
    fixed white thumbnail fill and Home prompt visibility; round 2 clean across
    both themes.
- Assumptions / remaining limits: the user's canvas boards "Ý tưởng 1–3" are
  not present in the repository, so layout follows the written Phase A brief;
  Run is intentionally only the Phase A shell (Phase B timeline and Phase C
  quality pane are deferred after the PDF branch merge/rebase); physical KDE
  Wayland dialogs/drop/fractional scaling and native vision of physical desktop
  remain unverified. No pipeline/, backends/, render/, config.toml or dependency
  changes were made.

## UI mascot “Bit” and Forge Workshop palette — 18 December 2026 (base fd6fdef)

- Included the prepared Forge Workshop `Theme.qml` tokens (`canvas`, `teal`,
  `ember`, `stateTone`) and inspected/copied `desktop/assets/mascot/` (12
  48×16 RGBA sprite sheets + `mascot.json`). Window background uses
  `Theme.canvas`; panels use `Theme.surface`. A computed contrast test verifies
  every UI text/background role pair is ≥ 4.5:1 in light and dark.
- Added `Mascot.qml` (`AnimatedSprite`, `smooth: false`, `interpolate: false`,
  6× = 144×96 logical px; frame counts, durations, looping and lifecycle mapping
  read from `mascot.json` via Controller properties) and `WorkshopPanel.qml`
  (collapsible top-left panel with state label + `Theme.stateTone` dot, one
  wrapped status line, indeterminate ember busy bar). Persisted `showMascot`
  (default on) and `reducedMotion` settings/toggles added; done/cancelled play
  once then return to idle, failed holds its last frame, 5-minute idle timeout
  enters resting and user interaction wakes it, reduced motion stops animation
  on frame 0, and the sprite is `Accessible.ignored`. Reserved
  `validating`/`diagram`/`imagegen` sprites are shipped unwired.
- Offscreen screenshots saved under `docs/screenshots/mascot/` (light/dark ×
  idle/generating/done/failed, 1180×760), inspected with native image input in
  two rounds: round 1 fixed Workshop height clipping Model & usage and the
  default blue progress bar; round 2 clean. Older
  `docs/screenshots/desktop/` evidence was preserved unchanged.
- Verification: `.venv/bin/python -m compileall -q desktop` passed; `qmllint -I
  desktop/qml ...Main/Mascot/WorkshopPanel/SideRail.qml` clean; focused
  `tests.test_desktop.MascotAndPalette -v` 6/6 passed; full offline suite
  `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v`
  → **92 tests, OK (1 pre-existing skip: captured live response not present)**.
  No live provider, AI request, network or nested session was used.
- Remaining: reserved states need pipeline events; physical KDE Wayland
  fractional-scaling/dialog/drop checks remain unverified.

## PDF quality prompt v9 follow-up — summary suppression/filtering, 9.4 list tail, audit and localization (base 5c7037d)

- **Evidence fixtures:** committed captured prompt-v8 vi-gpio live run under
  `tests/fixtures/vi_gpio_v8_live/` (`attempt0.raw.txt`, `master_prompt.txt`,
  `meta.json`, `summary.json`, `logs/run.log`, `lesson/lesson.md`,
  `lesson/assets/led-circuit.svg`); kept captured prompt-v7 C-to-ELF fixture
  `tests/fixtures/c_to_elf_v7_live/`.
- **Prompt/validator policy:** `PROMPT_VERSION = "9"`; prompt/CLAUDE/profile/
  schema require summary bullets to state knowledge only (no meta statements
  about lesson/document, figures/images, attached or missing assets).
  `config.toml` `[flow]` adds `summary_min_source_words = 150` and
  `summary_copy_overlap = 0.70`. `schema.sanitize_summaries` keeps a summary
  only when its top-level chapter has at least the configured source words or
  two subsections, drops meta bullets and near-copy bullets (token Jaccard to a
  source sentence), rebuilds trimmed bullets, and drops summaries with fewer
  than 3 remaining bullets with warnings; all summary drops are logged and
  persisted in `summary.json` without retries. All 15 bài 02 chapters exceed
  the threshold (191–1662 words); vi-gpio chapters (3–49 words, 0 subsections)
  drop all 6 summaries.
- **Renderer/audit/localization fixes:** summary block `title` is never rendered
  as heading/TOC/bookmark/running header (box label `Tóm tắt nhanh` only);
  inline bullet recovery stops the list before a trailing non-item sentence and
  renders that sentence as its own paragraph after the list (9.4 "Nếu còn thiếu
  một điểm…"); `LABELS` adds localized `image_unavailable` (`vi`: `hình ảnh
  không khả dụng; chỉ để tham khảo`, `en`: `image not available; reference
  only`) used by missing-image reference placeholders. `pdf_audit.py`
  `summary_boxes` tolerates leading indentation in extracted text and reports
  `summary_kept`, `summary_dropped` and drop reasons from `summary.json`
  warnings (auto-discovered beside blocks/PDF or via `--summary`).
- **Offline replay v9:** `out/replay-c-to-elf-v9/lesson.pdf` — 43 pages,
  409,969 bytes, 302 blocks/manifest parity, 0 summary boxes (captured v7
  fixture has no summaries), 9/9 source URLs visible, 68/68 outline bookmarks,
  3 recovered list blocks, 0 placeholders/orphan labels/headings/false no-output;
  audit execution fails only expected `dangling_lead_ins` (2 captured v7
  warnings `b50`/`b114`), length report-only 0.960. `out/replay-vi-gpio-v9/lesson.pdf`
  — 4 pages, 80,347 bytes, 16 blocks/manifest parity, 7/7 outline bookmarks,
  0 summary blocks (6 dropped warnings with reasons: 5 chapter-content
  threshold drops for `sum-khainiem`/`sum-sodomach`/`sum-manguon`/`sum-thanhghi`/
  `sum-sodotrinhtu`, 1 bullet-count drop for `sum-chaychuongtrinh` 2 bullets),
  0 placeholders, localized missing-image placeholder reason, audit passed all
  checks (`summary_kept=0`, `summary_dropped=6`, report-only length 1.0).
  Reports: `out/replay-c-to-elf-v9/pdf-audit.json`,
  `out/replay-vi-gpio-v9/pdf-audit.json`; normalize/lead warnings alongside.
- **Native review:** viewed 43-page C-to-ELF contact sheet and full-resolution
  p.34 (9.4 bullets end before separate "Nếu còn thiếu…" paragraph; section 10
  table fine), 4-page vi-gpio contact sheet/full pages (7-entry TOC, no summary
  titles/boxes, localized placeholder label, TOC/body outline matches source),
  plus a temporary pre-filter summary smoke render `out/summary-smoke-v9/`
  (`lesson.pdf`, raw vi-gpio blocks with summary titles) confirming compact
  teal `Tóm tắt nhanh` boxes with one localized marker, no own title headings,
  and a 7-entry TOC/outline with no "Tóm tắt:" entries.
- **Verification:** focused `test_validation`+`test_pdf_audit`+`test_replay`+
  `test_renderer` → 67 tests passed; full offline suite
  `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v`
  → **115 tests passed**; `compileall` passed; `pipeline.doctor` 20/20 OK;
  `qmllint` clean. No AI requests were made for this follow-up.

## PDF quality prompt v8 — Direction A faithful handbook + chapter summaries (base aa681a9)

- **Evidence baseline:** captured prompt-v7 live C-to-ELF run
  (`out/lesson/20261218-034306-z9n3oos9/`, 43 pages, 302 source blocks)
  confirmed literal Markdown links in tables (`tb3`, `tb25`), collapsed
  exercises/9.4 lists, hidden reference URLs, dangling lead-ins (5.2 `b50`,
  A.3 `b114`) and p.11 orphan output label. Its raw response, prompt, metadata,
  log and lesson inputs are committed under
  `tests/fixtures/c_to_elf_v7_live/` for replay.
- **Prompt v8 / policy:** `PROMPT_VERSION = "8"`; `[flow].prose_ratio_max` and
  the step-template/"Hay nhầm"/merged-"Đạt:" editorial instructions were removed
  from `config.toml`, `pipeline/stages.py`, `CLAUDE.md`, `profiles/coding.md`
  and docs. Prompt v8 keeps lab lessons nearly complete with clear teaching, no
  redundant repetition and no syntax narration; adds one `role: "summary"`
  `ai-generated` note per top-level `##` chapter (3–5 bullet lines, source-only
  numbers/hex/registers/files/code tokens), one-item-per-line real lists,
  Markdown link/source-URL preservation, and lead-in adjacency; retains
  terminal output-state and mixed-OS rules. `pdf_audit.check_length` is now
  report-only (`ok: true`, `report_only: true`, metric retained).
- **Schema / deterministic fixes:** `schema.normalize_lesson_blocks` drops
  invalid/duplicate summary notes with warnings (position/chapter count up to
  one, 3–5 bullets, `ai-generated`, source token fidelity), warns and appends a
  deterministic source `Tài liệu tra cứu` table when source URLs are missing
  from blocks, and `schema.lead_in_warnings` reports dangling or double-clause
  `:`/`ví dụ` lead-ins; warnings are logged and persisted in `summary.json`
  without retries. Raw validation rejects invalid summary role/provenance/bullet
  shape. Renderer: relative Markdown link labels render plain text, external
  links become `\href` with visible breakable monospace URLs in table cells
  (reference tables show URLs, not only labels); theory/note lists render as
  real `itemize`/`enumerate` and collapsed `• …` / `1) …` sequences are
  recovered with numbered start values preserved; summary notes render as a
  compact non-breaking teal box titled `Tóm tắt nhanh` with one localized AI
  marker; terminal output with fewer than two lines groups label and output in
  one unbreakable `minipage`.
- **Audit extension:** `pdf_audit.py` adds `dangling_lead_ins`, `markdown_links`
  (no literal link syntax; all source URLs visibly present in raw extracted
  text), `summary_boxes` (report counts/parity), and `collapsed_lists` (no
  remaining same-line multi-marker sequences, ignoring repeated running
  headers); `orphan_output_labels` treats the one-line output content as part
  of the grouped label; `length` is report-only.
- **Offline replay v8:** `out/replay-c-to-elf-v8/lesson.pdf` — 43 pages,
  409,970 bytes, 302 blocks/manifest entries (parity exact), 0 normalize
  warnings, 2 lead-in warnings (`b50`, `b114`), code `.txt` artifacts
  byte-identical, 0 placeholders, 0 false "(no output)" claims (9 known-empty
  panels), 0 orphan output labels, 0 orphan headings, 0 prose identifier splits,
  0 dash/font/contrast failures, 9/9 source URLs visibly present, 3 collapsed
  list blocks recovered, 0 summary boxes (captured pre-v8 fixture). Audit
  failure is only `dangling_lead_ins` (`b50` 5.2, `b114` A.3), the expected
  captured-v7 fixture gap because the renderer must not rewrite prose; length
  reports 0.960 report-only. Reports/artifacts:
  `out/replay-c-to-elf-v8/pdf-audit.json`,
  `out/replay-c-to-elf-v8/normalize_warnings.json`,
  `out/replay-c-to-elf-v8/contact-sheet.png`, `out/replay-c-to-elf-v8/pages/`.
- **Visual check:** native inspection of the 43-page contact sheet plus
  full-resolution pages 7 (2.1 table), 18–20 (5.2 terminals/lead-in),
  34 (9.4 checklist + section 10 table), 35–37 (exercises 1–7, 11.1–11.3),
  38 (A.3 captured misplaced lead-in), and 43 (reference table) confirms no
  clipping/overlap/orphan headings; relative link labels render plainly; 9.4
  and exercises render as real bullets/numbered lists; reference table prints
  breakable visible URLs; captured v7 dangling lead-ins remain visible only as
  documented fixture gaps. A temporary real-render summary-box smoke check
  confirmed the compact non-breaking teal `Tóm tắt nhanh` box with one
  localized marker and bullet list.
- **Verification:** focused `test_validation`+`test_renderer`+`test_replay`+
  `test_pdf_audit` → 62 tests passed; full offline suite
  `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v`
  → **110 tests passed**; `compileall` passed; `pipeline.doctor` 20/20 OK;
  `qmllint` clean. Commit follows; then exactly one authorized live run on
  `samples/vi-gpio/lesson.md` (`review_rounds = 0`, no retries/fallback) is
  reported without further code changes.

## PDF quality V6 follow-up — prompt v7 editorial structure and negative-test output context (base 02e31ef)

- **Prompt v7 / config:** `PROMPT_VERSION = "7"`; `[flow].prose_ratio_max` lowered
  to `0.60`; editorial layer adds the per-practical-step pattern (what to do
  1 sentence → command → what to look at 2–3 bullets → why it matters 1
  sentence), one "Hay nhầm" caution note per chapter, one consolidated "Đạt:"
  checklist per chapter, and reference detail moved to the appendix. Terminal
  contract/prompt/docs distinguish `known_empty` (silent command in success
  context) from `unknown` (source omitted output or negative test expecting an
  error/warning; source error text kept if given).
- **Negative-test allowlist fix:** `schema._context_expects_failure` inspects
  neighbouring theory/note/heading prose and the source paragraphs around the
  command; `sanitize_blocks(blocks, source_texts)` downgrades `known_empty` to
  unknown for exercise 7 missing-Memory.o link (b139), 11.3 Flash-small cp
  setup (b149) and 11.3 Flash-small link (b151). Validator rejects explicit
  `known_empty` in failure context. Offline replay v7 has 9 known-empty / 27
  unknown panels and 0 false no-output claims.
- **Audit extension:** `pdf_audit.py` adds `no_output_error_context` (flags a
  "(no output)" panel immediately followed by prose expecting an error/undefined
  reference/overflow); old v6 report flags 2 such panels (pp.34/36) and v7 has 0.
- **Offline replay v7:** `out/replay-c-to-elf-v7/lesson.pdf` — 43 pages,
  407,115 bytes, 175 blocks/manifest entries, 9 known-empty / 27 unknown
  terminal states, 0 placeholder template lines, 0 false no-output panels,
  0 error-context no-output panels, 0 orphan output labels, 0 prose identifier
  splits, 0 LaTeX errors/overfull/missing characters, 0 warnings, 68 bookmarks
  matching 68 source headings. Reports: `out/pdf-audit-v6-before.json` (failures:
  `no_output_error_context`, `dangling_os_prose`, `length`) and
  `out/replay-c-to-elf-v7/pdf-audit.json` (only `dangling_os_prose` and `length`,
  both expected for captured pre-v7 fixture content).
- **Visual check:** native inspection of v7 pp.34/36 confirms exercise 7 and
  11.3 cp/link use the neutral run-for-output line with consistent layout.
- **Verification:** focused `test_validation`+`test_renderer`+`test_replay`+
  `test_pdf_audit` passed; full offline suite
  `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v`
  → **104 tests passed**; `compileall` passed; `pipeline.doctor` 20/20 OK;
  `qmllint` clean. Commit `02e31ef` is the base; v7 changes committed separately
  before the authorized live run. No live request was made for offline replay.
- **Live acceptance:** explicitly authorized exactly one request
  (`.venv/bin/python -m pipeline.run tests/fixtures/c_to_elf/lesson/BAI_02_C_TO_ELF.md`,
  `review_rounds = 0`, no retries/fallback); result reported in the delivery
  report, not modified after the live run.

## PDF quality V5 follow-up — truthful output states, mixed-output cleanup, label/pagination and prose-break fixes (base 5fc4062)

- **Evidence and confirmed defects in `out/replay-c-to-elf-v5/lesson.pdf`:**
  36 "(no output)" panels, of which 25 came from stripped placeholder-only AI
  outputs and falsely claimed commands such as `pwd`, `ls -l`, `--version`,
  `nm`, `readelf`, `objdump -h`, `info files`, `x/wx` print nothing; 5 mixed AI
  outputs still carried `<...>` template lines beside real values; output labels
  at pp.11/20/38 had fewer than two following lines (printed p.35 = PDF p.38
  label alone); prose had identifier splits at `/` boundaries
  (`project/ build/...`, `DataOk/ BssOk/...`); dropping MSYS2 b005 leaves
  "Hai đường dẫn trên…" prose in section 1.
- **Contract/validation/prompt v6 update:** `terminal` gains optional
  `output_state` (`known_empty` only for silent-on-success allowlist
  mkdir/cp/gcc -E/-S/-c/ld/objcopy; `unknown` when source omitted output and
  rendered neutrally, never "(no output)" and never labelled source). Prompt v6
  preamble, `CLAUDE.md`, `profiles/coding.md`, `schema.SCHEMA_TEXT` and
  `docs/schema.md`/`flow.md`/`render.md`/rules updated; `sanitize_blocks` drops
  placeholder lines from AI outputs while keeping real values (empty remainder
  becomes `unknown` source) and normalizes legacy empty output states;
  `validate` rejects placeholder template lines, non-silent `known_empty` and
  states with non-empty output.
- **Renderer:** unknown outputs show localized `Chạy lệnh để xem đầu ra` (no
  output label); known-empty keeps `(không có đầu ra)`; `\sflabel` reserves
  `\Needspace{3\baselineskip}` so input/output labels keep at least two following
  lines; identifier break opportunities are restricted to narrow table cells
  (`_ . /` only, never between two underscores or before a file extension),
  removed from prose/headings/captions/inline code, with `\emergencystretch=8em`
  absorbing long prose identifiers without mid-token breaks or overfull boxes.
- **Audit/skill updates:** `pdf_audit.py` adds `no_output_claims` (counts false
  "(no output)" panels outside the allowlist), `orphan_output_labels`
  (<2 following lines), `prose_identifier_splits`, `dangling_os_prose` (flags
  sibling-variant phrase patterns when source had a non-Linux variant but block
  list dropped it), and rejects any placeholder template line in AI outputs.
  `references/defects.md` records D12–D16, including D16 as an open
  live-acceptance check; `references/checklist.md` updated.
- **Offline replay v6:** `out/replay-c-to-elf-v6/lesson.pdf` — 43 pages,
  407,128 bytes, 175 blocks/manifest entries, 11 known-empty + 25 unknown
  terminal states, 0 placeholder template lines, 0 false no-output claims, 0
  orphan output labels, 0 prose identifier splits, 0 LaTeX errors/overfull/missing
  characters, 0 warnings, 68 bookmarks matching 68 source headings. Saved audit
  reports: `out/pdf-audit-v5-before.json` (old v5: failures include
  `prose_identifier_splits`, `placeholders`, `no_output_claims` 36 panels /
  24 outside the command allowlist, `orphan_output_labels` 3,
  `dangling_os_prose`, `length`) and `out/replay-c-to-elf-v6/pdf-audit.json`
  (only `dangling_os_prose` and `length` remain, both expected for captured
  pre-v6 fixture content).
- **Visual review:** one focused round on contact sheet + full-res pages
  inspected natively; v6 evidence stored under `docs/screenshots/pdf-quality-v6/`
  (cover, TOC, unknown/known-empty terminal pages, mixed-output page, diagram
  pages, continuation page, appendix). No visual defects introduced; no renderer
  rewrite of dangling source prose.
- **Verification:** `compileall` passed; `pipeline.doctor` 20/20 OK; `qmllint`
  clean; focused `test_validation`+`test_renderer`+`test_replay`+`test_pdf_audit`
  passed; full offline suite
  `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v`
  → **103 tests passed**. No live provider request, fallback model, nested AI
  session or historical `out/` overwrite occurred.
- **Open live-acceptance gaps:** prompt v6 editorial length (replay still 0.933
  > 0.75) and dangling sibling-variant prose ("Hai đường dẫn trên") require an
  explicitly authorized live generation. Prepared command (not executed):
  `.venv/bin/python -m pipeline.run tests/fixtures/c_to_elf/lesson/BAI_02_C_TO_ELF.md`.

## PDF quality skill, prompt v6 and V5 hardening (base fd6fdef)

- **Evidence identified:** `out/replay-c-to-elf-v4-before/lesson.pdf` — 47 pages,
  414,369 bytes, CreationDate 2026-12-18 01:37:17, Creator StudyForge / producer
  xdvipdfmx; offline replay of `tests/fixtures/c_to_elf/attempt0.recovered.raw.txt`
  (176 blocks), `meta.json` lesson `BAI_02_C_TO_ELF.md`, no `master_prompt.txt` in
  replay dir; pre-V4-hotfix renderer base `f183368`. Also inspected
  `out/replay-c-to-elf-v4/lesson.pdf` (44 pages, 412,586 bytes, base `36d69fc`).
- **Defects confirmed in 47-page evidence:** D1 near-transcription (output/source
  prose 6104/6542 = 0.93, sections 0.84–1.00); D2 25 placeholder-only
  ai-generated terminal outputs (18 tags/punctuation only + 7 with paths/values;
  all 35 ai outputs total contain 30 with `<...>` tags); D3 37 mixed
  `AI-generated, chưa kiểm chứng` badges (v4 has 0 mixed / 37 localized); D4
  whole-terminal AI badge despite source-verified input; D5 table `--gc-sections` /
  `--build-id=none` rendered as en dashes (pp. 46/43); D6 `MemorySections_Init`
  split `MemoryS / ections_Init` (pp. 44/41); D7 sections 4/6/7 orphaned at page
  bottoms pp.14/21/27 (v4 still orphaned section 10 p.34); D8 panel spacing/table
  font mismatch; D9 MSYS `/c/` variant kept beside Linux `$HOME` variant (b005);
  D10 repeated `Văn bản · BAI_02_C_TO_ELF.md` labels on lesson excerpts; D11
  WinAnsi TrueType subsets confirmed on diagram pages (14 unique fonts) with
  visual correctness, but Vietnamese text is extractable via ToUnicode (all SVG
  nodes present via `pdftotext`; non-extractability not reproduced).
- **Prompt v6:** `PROMPT_VERSION = "6"`; deterministic editorial-budget layer
  reads `config.toml` `[flow].prose_ratio_max = 0.75` (teach don't transcribe,
  merge repetitive steps, prefer one worked example, move references to appendix);
  terminal rule defaults to empty source output and bans placeholder-only output
  / `<...>` templates; Linux-only mixed-OS tie-break stated in preamble,
  `CLAUDE.md`, `profiles/coding.md` and `schema.SCHEMA_TEXT`.
- **Validation/sanitization:** `schema.sanitize_blocks` deterministically strips
  placeholder-only AI terminal outputs to `output=""`/`source` and drops non-Linux
  OS variants when a Linux variant exists before validation; raw validation also
  rejects both; Windows-only commands stay verbatim and render `Cần kiểm chứng`.
- **Renderer fixes:** single localized marker from `LABELS` (unused `MARK`
  removed); terminal marker/illustrative label on the output part only; TeX
  `--`/quote ligature escaping in all non-verbatim text; identifier breaks only
  at `_ . /` boundaries with column-width floors for longest allowed segments;
  one `\sffamily` family per table; consistent `after skip=0.8em` code/terminal
  spacing; top-level/section heading Needspace minimum 12 baselines; source
  filename omitted for lesson-file code excerpts; SVG source assets untouched.
- **Project skill:** `.opencode/skills/studyforge-pdf-quality/SKILL.md` (+
  `references/checklist.md`, `references/defects.md`, `scripts/pdf_audit.py`)
  created in verified OpenCode project path `.opencode/skills/<name>/SKILL.md`;
  audit covers outline/bookmarks/links, localization, dash ligatures, identifier
  splits, placeholders, missing glyphs, embedded/WinAnsi fonts, orphan headings,
  length ratio from config and sampled rendered contrast on every page including
  continuations. Short installed-skill audit table at `docs/skills-audit.md`.
- **Offline replay v5:** `out/replay-c-to-elf-v5/lesson.pdf` — 43 pages,
  407,189 bytes, 175 blocks/manifest entries (1 non-Linux variant dropped, 25
  placeholder-only outputs stripped), 9 non-source blocks all badged, 68
  bookmarks matching 68 source outlines, 68 internal links, 0 LaTeX errors/
  overfull/missing characters, 0 renderer warnings. Audit reports saved at
  `out/pdf-audit-v4-before.json` (6 failing checks) and
  `out/replay-c-to-elf-v5/pdf-audit.json` (only D1 length fails at 0.933, expected
  for captured pre-v6 blocks; contrast min sampled 10.94, fonts 14 WinAnsi with
  no non-Latin Vietnamese mapping, 0 placeholder-only files, 0 orphan headings).
- **Visual review:** two focused rounds; round 1 found new table header clipping
  (`MemorySections_` overflowing narrow columns) and fixed column-width floors;
  final contact sheet + representative full-res pages inspected natively and
  stored under `docs/screenshots/pdf-quality-v5/` (cover, TOC, first terminal,
  all five diagrams, terminal continuation, long table, references).
- **Verification:** `compileall` passed; `pipeline.doctor` 20/20 OK; `qmllint`
  clean; focused `tests.test_validation` + `tests.test_renderer` (43 tests),
  `tests.test_replay` (3), `tests.test_pdf_audit` (4) passed; full offline suite
  `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v`
  → **98 tests passed**. No live provider request, fallback model, nested AI
  session or historical `out/` overwrite occurred.
- **Prepared, NOT executed live acceptance command (requires explicit user
  authorization; costs one request with `[flow].review_rounds = 0`):**
  `.venv/bin/python -m pipeline.run tests/fixtures/c_to_elf/lesson/BAI_02_C_TO_ELF.md`
  (writes a new timestamped directory under `out/lesson/`; inspect length ratio,
  placeholder absence and editorial quality, then authorize or reject).

## V4 focused hotfix — terminal colours, orphan headings, padding, localized provenance, diagram palette (base f183368)

- Terminal continuation text now receives the foreground colour on every verbatim
  line via a staged `.col` file (`\color{sfterminalout}` etc. with
  `commandchars=\\\{\}`), so continuation pages stay readable across page breaks;
  original `.txt` artifacts remain byte-identical. Terminal padding reduced with
  `vspace=0pt` and compact `sftermbase` spacing.
- Orphan protection reserves `min(18, block_need + 2 * len(heading_chain))`
  baselineskip for the parent→first-subsection chain plus its following block;
  headings 4/6/7 now share pages with 4.1/6.1/7.1 and body content.
- Vietnamese provenance marker fully localized to
  `Do AI tạo, chưa kiểm chứng` (English unchanged `AI-generated, unverified`)
  across renderer, rules, schema/render docs, README, decisions and tests.
- Embedded SVG render copies map generic colours to semantic V4 tokens
  (`#F6F9FC→#E8EEF6`, `#7F93A8→#64748B`, `#426B94→#2563EB`,
  `#1F2933→#1E293B`); source fixture SVG files and technical content/geometry are
  untouched.
- Offline replay of `tests/fixtures/c_to_elf/attempt0.recovered.raw.txt` (no live
  AI request): `out/replay-c-to-elf-v4/lesson.pdf` — 44 pages, 412,586 bytes,
  176 manifest entries, 0 renderer warnings, 68 bookmarks, 37 localized markers,
  0 `AI-generated` markers, 0 LaTeX errors/overfull/missing chars; baseline V4
  preserved at `out/replay-c-to-elf-v4-before/lesson.pdf` (47 pages), and
  v1–v3 PDFs unchanged. Visual evidence:
  `docs/screenshots/v4-hotfix/` (before/after orphan and diagram pages,
  terminal continuation/marker pages).
- Targeted regression tests added in `tests/test_renderer.py` and
  `tests/test_replay.py` (localized marker, per-line coloured verbatim, SVG
  recolor, orphan-chain page sharing, terminal padding). Verification:
  `compileall` passed, `pipeline.doctor` 20/20 OK, full offline suite
  `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q`
  → **86 tests passed**.
- Remaining limitations: live teaching-quality acceptance still needs a
  separately authorized generation; physical desktop checks remain unverified;
  no live provider/fallback/nested session was used.

## Acceptance rework V4 — canonical headings, editorial prompt, balanced PDF, resizable workspace (base 4ae3541)

### Phase 1 — deterministic heading hierarchy

- Root cause: block titles existed on captured C-to-ELF blocks but `level`/parent
  headings did not; renderer inferred levels from numbering and deduplicated by
  title, putting 3.x–9.x under chapter 2 and missing 8 parent headings. The stored
  outline collapsed duplicate heading names.
- `pipeline.stages.source_outline()` now returns the canonical Markdown heading
  tree from `markdown-it-py`: fenced-code headings excluded, unique `index`/`key`
  for duplicate titles, Markdown depth 1–6, and `parent` index.
- `render.latex.Renderer` reconciles validated blocks with that outline: it matches
  source titles by occurrence in order, accepts older blocks lacking
  `level`/heading metadata, deterministically inserts genuine omitted parent
  headings before the next matched section, and emits body headings, TOC entries
  and PDF bookmarks from the same plan (depth mapped to chapter/section/
  subsection/subsubsection/paragraph/subparagraph; `tocdepth=5`, `bookmarksdepth=5`).
  No extra AI request, no invented headings, duplicate headings preserved.
- Original Markdown fixture outline = 68 headings; replay PDF now has 68 unique
  bookmarks with correct parent-child depths, all 8 omitted parents restored
  (`1. Chuẩn bị…`, `3. Preprocess…`, `4. Compile…`, `5. Assemble…`, `6. Startup…`,
  `7. Link…`, `8. Tạo và đọc BIN`, `9. Tổng hợp…`), and every bookmark destination
  page is reachable by a clickable internal TOC `GoTo` link (68 internal links,
  9 external links).

### Phase 2 — editorial teaching prompt (runtime only)

- `PROMPT_VERSION = "5"`; rewrote `TEACHING_PREAMBLE`, `CLAUDE.md` universal
  content rules, `profiles/coding.md` and `schema.SCHEMA_TEXT` for a carefully
  edited technical handbook: concise conceptual explanation, no redundant
  paragraphs/syntax narration, bullets/tables/diagrams where useful, grouped
  practical steps with observation guidance, core/exercise/reference separation,
  adaptive structure, preserved facts/code/tables/headings/provenance, and no
  fabricated missing terminal results (unavailable output labeled; illustrative
  output `ai-generated` with marker and no invented versions/paths/timings/IDs).
- Prompt assembly remains deterministic (framing + core rules + profile + contract
  once each) and development-agent workflow rules stay in `docs/rules/`, separate
  from runtime teaching instructions. No schema change was necessary.

### Phase 3 — balanced PDF design (V4)

- Palette in `config.toml` `[render.colors]`: Paper `#FFFFFF`, body `#1E293B`,
  primary `#2563EB`, code `#E8EEF6`/header `#D5DFEC`, terminal
  `#17212E`/header `#253244`/command `#F1F5F9`/output `#CBD5E1`, concept
  `#E7F2F0`/`#0F766E`, table borders `#94A3B8`.
- Renderer updates: balanced cover (actual metadata + blue side accent + source
  card, single page), dark terminal containers with readable command/output
  contrast and single shell header, blue-gray syntax-highlighted code containers,
  concept boxes with amber supplementary distinction, localized provenance marker
  (`Do AI tạo, chưa kiểm chứng` vi / `AI-generated, unverified` en), strong
  bordered tables with short-table non-breaking minipages and longtable headers,
  `\Needspace` orphan protection, top-level running headers, narrower-break logic
  for identifiers/URLs, larger readable diagrams with light frame/captions, and
  `needspace.sty` added to `pipeline.doctor` package/trial checks.
- Renderer degraded-diagram behavior unchanged; manual manifest/provenance checks
  retained; code `.txt` artifacts remain byte-identical.

### Phase 4 — resizable desktop workspace

- Kept PySide6/QML/QtPdf. Added reusable `SplitterHandle.qml` (visible grip line,
  hover accent, `SplitH/V` cursor) and native `SplitView` for: sidebar↔workspace,
  outline↔PDF reader, History↔Model & usage, reading↔Master Prompt.
- Collapse/reopen controls preserved and restore remembered sizes; dimensions
  persist via typed Controller slots (`setting`/`setSetting`/`clearLayout`) in
  `QSettings`; Settings **Reset workspace layout** + `Ctrl+Shift+R` restore
  defaults. Resizing refits the PDF but restores the current page; dark palette
  contrast and outline row readability/current-page highlight improved.
- Actual `QTest` mouse-drag test asserts all four splitters move real controls,
  persist across a fresh QML engine/window, reset restores defaults, prompt
  collapses/reopens to saved height, and reading page survives resize. Capture
  script performs real drags for `docs/screenshots/desktop/10-light-resized-panels.png`
  and `11-dark-resized-panels.png`.

### Phase 5 — rules consolidated

Updated existing files only: `docs/rules/pdf-design.md`, `ui-design-system.md`,
`ui-architecture.md`, `ui-testing.md`, `docs/render.md`, `docs/ui.md`,
`docs/ui-design.md`, `CLAUDE.md`, `profiles/coding.md`, `docs/schema.md`,
`docs/flow.md`, `README.md` (no redundant rule files). Made canonical heading
preservation, meaningful contrast, editorial quality, draggable panels, real
drag tests and mandatory native-vision self-review permanent requirements.

### Phase 6 — vision check, offline replay and visual review

- Vision path verified offline: installed OpenCode v2.5.1 documents
  `opencode run --file/-f`; `~/.cache/opencode/models.json` for provider
  `opencode` model `deepseek-v4.1-flash` reports `attachment: true` and
  `modalities.input: ["text","image"]`; current model session actually received
  and analyzed PDF page PNGs/contact sheets and Qt screenshots via native image
  reads. No nested AI session or live provider request was made.
- Replayed captured recovered C-to-ELF blocks (+ original lesson fixture) through
  real parse → validate → heading outline → renderer into
  `out/replay-c-to-elf-v4/lesson.pdf` (47 pages, 414,369 bytes; 176 manifest
  entries, 23 byte-identical code artifacts, 37 localized markers, 68 bookmarks,
  68 internal links, 9 external links, 0 LaTeX errors/overfull/missing chars).
  Previous `out/replay-c-to-elf{,-v2,-v3}/lesson.pdf` preserved unchanged.
- Visual evidence: `docs/screenshots/v4/round0-before/` (V3 PDF contact +
  representative pages and pre-change desktop screenshots), `round1/`, `round2/`,
  `round3/` (contact sheets + representative full-resolution pages and updated
  desktop screenshots). Three focused correction rounds:
  1. Round 1 inspected initial V4: canonical hierarchy worked, dark terminals and
     blue-gray code read clearly, heading 10 was not orphaned; defects found:
     body running headers missing (`\pagestyle{plain}` cleared fancy fields),
     cover content top-heavy/empty lower page, Model & usage last row clipped,
     splitter grips too subtle, reader page reset to 0 on resize, awkward table
     cell wrapping. Fixed cover vertical layout, headers, usage default height,
     handle grips, page preservation.
  2. Round 2 inspected fixed cover/headers/desktop: header restored, cover balanced
     and single-page, usage rows all visible, grips visible, resized desktop in
     light/dark/narrow inspected; remaining defect found: table comment cells
     wrapped awkwardly and a breakable change introduced overfull inline-code
     pairs in tables. Fixed two-column minimum share and token-aware breaks.
  3. Round 3 rebuilt and inspected final contact sheet + cover/TOC/body/diagram/
     table/heading-10/references pages and final desktop screenshots: 0 overfull,
     clean table cells, correct hierarchy/headers/localized markers. Remaining
     known limitation: teaching-quality improvements in prompt v5 cannot be
     verified without a separately authorized live generation.

### Verification commands/results (final)

- `.venv/bin/python -m compileall -q pipeline backends render desktop`: passed.
- `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml`: clean.
- `.venv/bin/python -m pipeline.doctor`: 20/20 checks OK (includes
  `needspace.sty` in `LaTeX renderer packages` and expanded trial compile).
- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v`:
  **83 tests passed** (offline/mocked provider; includes real C-to-ELF replay
  hierarchy/destination/code/marker checks, duplicate-heading render test,
  real-renderer/recorded-provider desktop test, and actual mouse-drag splitter
  persistence/reset/page-preservation test).
- Pre-existing `AGENTS.md` modification preserved unchanged; production
  QSettings not touched by tests/capture (isolated XDG trees).

### Remaining limitations

- Prompt v5 editorial teaching quality requires a separately authorized live
  generation and review; offline replay only verifies renderer/structure.
- Visual checks used offscreen Qt screenshots; physical KDE Wayland desktop
  interactions (native dialogs, OS drag/drop, fractional scaling, live window
  resize feel) remain unverified on physical hardware.
- No live provider request, fallback model, nested AI session or delegated
  reviewer ran.

## PDF Design System V3 — Minimal Engineering Handbook (base 3c4c412)

### Root causes fixed

- V2 inferred heading levels from numbered-title regexes; 9 parent source headings
  were absent from the captured block list and hierarchy/grouping was wrong
  (e.g. top-level TOC entries started at `1.1`). Blocks now support optional
  exact source `title` + `level` (1–6) and a `heading` block for parent headings
  with no directly owned body; the pipeline derives a deterministic source
  outline and the renderer uses it for level lookup without inventing omitted
  headings. Prompt version bumped to **4**.
- V2's dark navy/amber filled `tcolorbox` title bars, repeated heavy amber
  generated-output boxes, separate input/output boxes, duplicate table headers
  from `needspace` before `longtable`, and orphaned/wrapped labels were replaced
  in V3: Slate/Blue/Teal palette from `config.toml`, minimal typographic cover,
  thin borders/off-white surfaces, one coherent terminal component per block
  with internal command/output labels and compact amber unverified marker,
  accepting-ready `.txt` artifacts preserved byte-identically.
- `pipeline.doctor` now checks the actual LaTeX renderer package set via
  `kpsewhich` plus the expanded trial compile; packaging/README prerequisites
  were updated and the unused `needspace` dependency removed.
- Short code/terminal boxes are non-breaking; long boxes continue with localized
  titles. Tables use adaptive light-header `longtable`s with repeated headers,
  alternating rows and wrapped long URLs; all 45 pages were rendered and
  visually inspected (contact sheet + full-resolution pages).

### Prompt and rules updates

- `pipeline/stages.py`: `TEACHING_PREAMBLE` now frames a technical teacher
  (progression, concept-before-complex-steps, grouped command/output/explanation,
  observation guidance, concise paragraphs, adaptive comparisons/tables/diagrams,
  preserve facts/code/heading hierarchy, no arbitrary expansion, keep source vs
  supplementary channels distinct, never fabricate terminal results). Added
  deterministic `source_outline()` used by `pipeline/run.py` and replay.
- `pipeline/schema.py`: added `heading` block type and optional any-block
  `title`/`level` validation (`PROMPT_VERSION = "4"`), strict literal JSON
  contract retained. Updated `CLAUDE.md`, `profiles/coding.md`, `docs/schema.md`,
  `docs/flow.md` (contract/source outline), `docs/render.md` and
  `docs/rules/pdf-design.md` (V3 Minimal Engineering Handbook rules, mandatory
  native-vision review workflow; model metadata confirms image input and
  `opencode run --file`).

### Offline replay evidence (no live provider)

- Source: preserved recovered C-to-ELF response (`tests/fixtures/c_to_elf/attempt0.recovered.raw.txt`);
  176 blocks, 0 validator errors, 0 heading-order errors, 35 non-source blocks all
  badged, 0 renderer warnings.
- Output: `out/replay-c-to-elf-v3/lesson.pdf` — 45 pages, 406,631 bytes, 176
  manifest entries, 60 unique PDF bookmarks, 60 internal links, 9 unique external
  links, 35 `AI-generated, unverified` markers, 4 localized continuation labels,
  `→` glyphs preserved, 0 LaTeX errors/overfull/missing characters. Earlier
  `out/replay-c-to-elf/lesson.pdf` and `out/replay-c-to-elf-v2/lesson.pdf`
  preserved unchanged.
- Screenshots: `docs/screenshots/pdf-v3/` — V2 before images (`before-*-v2.png`),
  V3 after images (`after-01-cover.png`, `after-02-toc.png`,
  `after-04-body.png`, `after-10-code-continuation.png`, `after-27-table.png`,
  `after-29-diagram.png`, `after-45-references.png`) and `contact-all.png` for
  all 45 pages.

### Verification commands/results

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q`
  → **80 tests passed** (includes new heading schema/outline/prompt tests,
  missing-render-package doctor test, replay heading-aware real render checks).
- `.venv/bin/python -m compileall -q pipeline backends render desktop`: passed.
- `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml`: clean.
- `.venv/bin/python -m pipeline.doctor`: 20/20 checks OK (includes
  `LaTeX renderer packages`).

### Remaining limitations

- Deterministic prompt/rules changes are not proof of improved live teaching
  quality; that requires a separately authorized live generation and review.
- Visual verification used offscreen/local PDF rendering; physical-desktop
  dialog/drop/scaling checks remain unverified.
- Captured V2 blocks predate `heading`/`level`, so omitted parent headings remain
  omitted (never fabricated); newly generated lessons should emit them.
- No live provider request, automatic retry, fallback model or delegated AI
  reviewer ran during this phase.

## PDF Design System V2 — 18 December 2026 (base 4d19335)

### Rules and visual system

- Added `docs/rules/pdf-design.md` (Modern Technical Textbook V2): central palette
  in `config.toml` `[render.colors]` (Academic Navy, Technical Blue, Concept
  Teal, Amber, Error Red, Slate, Light Background), typography from `[fonts]`,
  role mapping, cover/TOC/bookmark rules, tables/code/terminal/diagram/notes,
  pagination, localization and desktop reader rules. Updated `docs/render.md`
  (design-system section; safe local highlighting instead of “no highlighting”),
  `docs/ui.md` and `README.md`.
- LaTeX output now includes: academic cover from actual lesson metadata with no
  duplicated body title; detailed clickable two/three-level TOC with 60 unique
  PDF bookmarks and 60 internal links; navy running headers with current heading
  and page numbers; symbol fallback for arrows; anchored raggedbottom layout,
  orphan/widow control and `needspace`.
- Adaptive `longtable` tables with navy repeating headers, white header text,
  alternating light rows and full cell boundaries; long identifiers/URLs wrap
  without overflow. Code blocks use local Python token highlighting through
  fvextra `.hl` escape files inside breakable `tcolorbox` headers (language +
  source file, continuation `(tiếp theo)` labels), preserving byte-identical
  `.txt` source artifacts and whitespace; no shell escape, Pygments or eval.
  Terminal input/output are distinct navy/teal boxes with labels as titles and
  amber generated-output provenance; diagrams are `figure[H]` with captions,
  `0.92\linewidth`/`40%` height scaling and placeholders that never fail the
  build; notes/supplementary blocks use restrained teal/amber concept boxes.
- Additional defects found and fixed during review: missing `→` glyph in Noto
  Serif (font fallback added), duplicated cover/body title, TOC/bookmark
  duplicates (removed redundant `\pdfbookmark`), header duplicate/omission on
  first body page, 24 repeated overfull hbox warnings from tables/inline code
  (reduced to 0), fixed-size table headers crowded on page 39, and raw URL
  overflow on the reference table.

### Desktop reader refinements

- `SideRail.qml`: compact non-overlapping Model & usage rows; unavailable
  metrics show neutral `—`; pipeline vs auxiliary request rows distinguished;
  complete identifier accessible via tooltip, accessible text and click-to-copy
  (`Controller.copyText`).
- `Main.qml` + `QtPdf PdfBookmarkModel`: collapsible outline panel (`Ctrl+Shift+O`
  or Outline button) populated from PDF bookmarks with indentation and click
  navigation; “Open PDF…” picker calls `Controller.openLocalPdf` (local PDF only,
  no backend invocation, remote/non-PDF rejected); `Open PDF`/`Open output
  folder` allowed for explicitly chosen local PDF and validated run outputs.
- `StudyForge.qmltypes` updated; `qmllint -I desktop/qml
  desktop/qml/StudyForge/Main.qml` clean.

### Offline verification

- Offline replay used the preserved recovered C-to-ELF response and fixture
  under `tests/fixtures/c_to_elf/` with real validators and renderer; zero live
  provider requests. Output: `out/replay-c-to-elf-v2/lesson.pdf` (41 pages,
  409,718 bytes, 176 manifest entries, 35 badged non-source blocks, no renderer
  warnings, 0 LaTeX errors, 0 overfull hboxes, 0 missing characters; 60 unique
  bookmarks, 60 internal links, 9 unique external links). Original
  `out/replay-c-to-elf/lesson.pdf` preserved unchanged.
- Visual review: all 41 pages rendered to PNG/contact sheets and inspected;
  representative pages reviewed at readable resolution. Before/after evidence
  stored in `docs/screenshots/pdf-v2/` (cover, TOC, body, code continuation,
  table/diagram, references vs original title/table/URL defects).
- Focused offline tests cover prompt/replay validation, original malformed
  response rejection (exact parse error), recovered artifact validation and real
  render (bookmarks, internal/external URLs, cover/TOC, continuation labels,
  provenance markers, byte-identical code artifacts, no warnings), renderer
  highlighting/escaping/containment, desktop local-PDF open without backend and
  QML outline loading. Full suite result recorded below after the final run.

### Verification commands/results (this phase)

- `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q`
  → **76 tests passed** (includes focused replay validation + real C-to-ELF
  render checks, desktop recorded-provider render/outline test, local-PDF open
  without backend, highlighting/escaping/containment, and all prior regression
  tests).
- `compileall pipeline backends render desktop`, `qmllint -I desktop/qml
  desktop/qml/StudyForge/Main.qml`, LaTeX log checks: passed; zero
  errors/overfull/missing. Production QSettings hash unchanged by the suite.

### Remaining limitations

- Physical Fedora KDE Wayland desktop checks (native file dialog interaction,
  fractional scaling, physical drop) remain unverified.
- Outline panel relies on PDFs containing bookmarks; PDFs without bookmarks show
  the explicit “No bookmarks in this PDF.” empty state.
- No live AI provider request was made for this phase.


Base for the production hotfix was `095a474` on `main` (previous delivery
`afc6eb9`/`095a474`, baseline `c62fd5f`). The pre-existing unstaged `AGENTS.md`
documentation change was preserved. No live StudyForge inference, automatic
retries, external providers or review sessions ran during this hotfix; all
verification was offline/recorded with the real TeX/font/bwrap/Qt stack.

## Production hotfix (base 095a474)

### 1. Auxiliary AI request elimination

- `backends/opencode.py` now invokes OpenCode with a deterministic
  `--title "StudyForge lesson"` (verified against OpenCode v2.5.1 `run --help`)
  and writes `small_model = <configured model>` into the per-run sandbox
  `opencode.json`, pinning the OpenCode title utility to the exact configured
  DeepSeek model. The tool-free `studyforge` agent and deny permissions are
  unchanged. No global OpenCode development config was touched.
- v2.5.1 config transformation was verified offline with `opencode debug config`:
  `small_model` merges into `agents.title.model`; no unsupported keys were added.
- The adapter reports `requested_model`, event-reported `actual_model`/provider,
  `models_seen`, token/cost usage, `usage_reported`, `cost_reported`,
  `auxiliary_requests = None` (unknown), session id and elapsed time. Unreported
  values stay `None`/unknown.
- Live proof that exactly one billable provider request occurs remains pending an
  authorized live run; no such claim is made.

### 2. Strict structured output and offline recovery

- `pipeline/schema.py` `SCHEMA_TEXT` now requires strict literal JSON, explicitly
  forbids JavaScript expressions, `.map()`, functions, comments, executable code
  and trailing commas, and includes a concise valid table block example.
  `pipeline/stages.py` `PROMPT_VERSION = "3"`.
- `parse_blocks` remains strict `json.loads`; no eval/JavaScript execution or
  malformed-output acceptance was added. All existing provenance, verbatim code,
  terminal, language, asset and heading validators remain in force.
- Preserved captured response and error logs under `tests/fixtures/c_to_elf/`:
  `attempt0.raw.txt` (SHA-256
  `48d75edbf020a949e540387ffa955853017f33ef322d5f3408b6e603a06cba74`),
  `last_errors.txt` (`2e9036c563ddf1ad013f3bd918f445933c45482ed218090c31c3e4b260732c60`),
  `logs/run.log` (`3447f5c77a5be4b9a43cb707b130539dfc019cb8e49fc84c9c4f56c3e1313826`,
  unchanged from `/tmp/tmppa9xxdlr/...`), plus lesson source/assets for replay.
- Separate offline recovery artifact `attempt0.recovered.raw.txt` converts only
  block `b058`'s unambiguous literal pipe-delimited table rows into a JSON array
  of arrays using `json.JSONDecoder.raw_decode` (no eval). Replay results:
  176 blocks, 0 validator errors, 0 heading-order errors, 42-page PDF with 176
  manifest entries, 35 badged non-source blocks, no renderer warnings:
  `out/replay-c-to-elf/lesson.pdf`.

### 3. Production settings contamination

- Root cause: `QSettings("StudyForge","StudyForge")` resolves NativeFormat under
  `$XDG_CONFIG_HOME/StudyForge/StudyForge.conf`; the previous
  `setDefaultFormat`/`setPath(IniFormat)` did not isolate it, so QML-created test
  and screenshot controllers wrote temporary `/tmp/.../out` paths into production
  config (`outputRoot=/tmp/tmppa9xxdlr/out`).
- `tests/test_desktop.py` and `desktop/capture.py` now set temporary
  `XDG_CONFIG_HOME`, `XDG_DATA_HOME` and `XDG_CACHE_HOME` before Qt/QSettings
  initialization. New regression test proves default QSettings resolves inside
  the test XDG tree and that theme/output-root writes leave production config
  byte-for-byte unchanged.
- Production `~/.config/StudyForge/StudyForge.conf` backed up to
  `StudyForge.conf.bak-20261217` and repaired to the documented default
  `outputRoot=/home/thinkpadx13gen6/.local/share/StudyForge/out`; directory
  created without touching existing PDFs or the failed-run artifacts. New test
  verifies history discovery within the configured persistent output root;
  production config hash was unchanged by the full test suite.

### 4. Usage and error reporting

- `pipeline/run.py` writes partial `summary.json` for failed and cancelled runs
  with status/stage, requested/actual model, pipeline requests (`pipeline_requests`
  and legacy `ai_requests`), auxiliary requests unknown distinction, context
  window, correction/fix rounds, tokens (input/output/reasoning/cache), reported
  cost, elapsed time, warnings, validation errors and manifest; error events carry
  concrete `validation_errors` and partial `summary`.
- `desktop/controller.py` and QML SideRail display requested/actual model,
  pipeline vs auxiliary request counts, input/output/reasoning tokens, elapsed
  time, correction rounds and reported cost for success, failure and reopened
  history; concrete validation errors are shown in the failure overlay.
- Unreported usage fields are explicitly shown as `unknown`/missing, never
  simulated or defaulted to a fake zero.

### Verification this hotfix

- Focused: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest tests.test_backend
  tests.test_validation tests.test_replay tests.test_integration tests.test_desktop -q`
  — 58 tests passed.
- Full offline suite (run once before commit):
  `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q`
  — **74 tests passed** (includes real Qt engine/worker, recorded-provider real
  renderer/QtPdf, replay fixture real renderer).
- `compileall` over `pipeline backends render desktop`: passed.
- `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml`: clean.
- `pipeline.doctor`: 19/19 checks OK.
- Production config hash before/after full suite:
  `5cdced8a57fb27703c1ae614a0c3006820372c40b1b224226311800ae4109c02`.

## Remaining acceptance / limitations

- Physical Fedora KDE Wayland desktop interactions (native dialogs, OS drag/drop,
  launcher, fractional scaling) remain unverified on physical hardware.
- Authorized live OpenCode run is still required to confirm deterministic
  `--title` + sandbox title-model pinning produces exactly one billable request
  and to observe actual event-reported usage fields in production.
- RPM/local packaging artifacts from the previous delivery remain in
  `build/rpm/` and `packaging/`; the hotfix did not rebuild the RPM. System-wide
  RPM installation remains unverified (no root).
- Same-model review is not independent model verification; no review session was
  run in this hotfix per instructions.

## Run

```sh
.venv/bin/python -m pipeline.doctor
.venv/bin/python -m desktop
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md
PYTHON=.venv/bin/python packaging/install-local.sh
```
