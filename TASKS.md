# Development task graph

Complete M0 during initialization. Start M1 only after explicit user approval, then execute its rows in listed order. Each row is one task. The two tables join by stable ID. The shared contract below supplies fields and gates for every row. M0 establishes the engineering baseline. M1 delivers the first desktop application. M0-G and M1-G are their dedicated integration/regression tasks.

## Shared task contract

The implementation GOAL column defines the expected behavior and in-scope deliverables. Each verification GOAL is a standalone assignment to reproduce that behavior from the diff. Scope excludes other rows, backlog features, new orchestration infrastructure and specification rewrites. Dependencies must be DONE before starting. Specification filenames below refer to docs/ unless otherwise indicated. All rows inherit AGENTS.md and docs/rules/*.md.

Start the automated suite in M1-A. For each implementation row, add task-specific automated tests from its checks column under tests/, using unittest discovery and temporary files. Begin with syntax and import checks, run the focused test module, then run the cumulative suite with `python3 -m unittest discover -s tests -v`. Use `python3 -m compileall -q pipeline backends render` and include the desktop package when created. Exercise the CLI sample for pipeline changes. Use actual Qt event loops, QtTest signals/interaction and runtime screenshots for frontend work. For M0 rows use the documentation checks specified in their rows. Record the actual commands, counts, outcomes, artifact references and reviewer IDs as evidence. A zero-test run does not pass a product test gate.

For every row, apply the relevant security checks below and the mandatory trust boundaries in rules/security.md. Run all earlier regression checks in addition to its own. Follow rules/workflow.md for separate fresh review and regression sessions, debugging and recheck. Update README or record its review, TASKS and CHECKPOINT before DONE. Status vocabulary is TODO, IN_PROGRESS, IMPLEMENTED, REVIEWING, REGRESSION, DEBUGGING, BLOCKED and DONE. Use IMPLEMENTED → REVIEWING → REGRESSION before DONE. Pending rows have no completion evidence.

| ID / title | Parent | Depends on | Problem | Implementation GOAL and deliverables | Specs |
|---|---|---|---|---|---|
| M0-A Baseline and rules | M0 | — | Migration lacks a current operating contract | Inventory tracked code, specs, outputs and dependencies. Publish rules, README, task graph, conflict register, checkpoint and ignore policy. | All product specs, config.toml, CLAUDE.md |
| M0-G Initialization audit | M0 | M0-A | A plausible plan can contradict the code | Audit the complete working diff, correct discrepancies and issue a reproducible initialization report. Stop for approval. | All initialization files |
| M1-A Pipeline events and doctor | M1 | M0-G + explicit approval | CLI prints progress and importing doctor exits | Expose a minimal Qt-free event/result interface on the existing run path. Emit doctor rows, checked prompt, stages, review rounds, warnings, first error, logs, output directory and final PDF. Return doctor checks in-process, preserve CLI output and exit behavior, handle missing tools and close run resources. | flow.md, ui.md, render.md |
| M1-B Local input boundary | M1 | M1-A | Unbounded reads and unconfined asset paths precede AI | Build a shared bounded input loader with deterministic folder ordering, separate per-lesson outputs, UTF-8 handling, local sibling code and staged relative assets. Reject unsafe SVG before conversion. | input.md, flow.md, schema.md |
| M1-C Validation and provider boundary | M1 | M1-B | Model output and retries can violate integrity | Bound Stage 1 hints, verify prompt leakage and session/tool policy, enforce typed schema, heading order, provenance and verbatim checks. Preserve failure diagnostics, stop repeated error sets and enforce mandatory gate on retry. Bound provider execution and protect credentials. | flow.md, schema.md, CLAUDE.md, profiles/coding.md |
| M1-D Renderer containment and integrity | M1 | M1-C | Asset conversion, generated names and raw TikZ reach native tools | Render validated blocks and staged images in bounded child processes with confined reads/writes and no shell escape. Handle converter selection, decode failure, TikZ retry/fallback, exact listings, verified visible markers and collision-free outputs. | render.md, schema.md, input.md |
| M1-E Desktop shell and worker | M1 | M1-D | No desktop entry point or lifetime owner | Ship a PySide6/QML entry point, compact themed shell and one QThread run controller. Preflight, generate and render off the GUI thread. Signal result/failure and clean up safely on repeat and close. | ui.md, decisions.md |
| M1-F Local input controls | M1 | M1-E | A learner needs to select a lesson or folder | Connect typed paths, native file/folder pickers and drops to the shared loader. Run lessons serially with their relative assets. Explain invalid selections and disable concurrent starts. | input.md, ui.md |
| M1-H Master prompt panel | M1 | M1-F | Prompt is only available in a run file | Display the checked prompt as soon as Stage 1 finishes. Support keyboard selection and copying, loading/error states and reset between lessons. | flow.md, ui.md |
| M1-J Progress and diagnostics | M1 | M1-H | Stage failures and rounds are only visible in CLI logs | Consume signals for doctor, stages, rounds, warnings, errors, logs, output paths and completion. Implement safe retry. Enforce documented warning policy. | ui.md, flow.md |
| M1-K Inline PDF reader | M1 | M1-J | Learners must leave the application to read | Load the result via QtPdf. Provide page navigation, zoom, fit, open PDF and open output folder, with accessible controls and explicit load errors. | ui.md, decisions.md |
| M1-G Desktop integration and regression | M1 | M1-K | Component tests cannot confirm a complete learning workflow | Verify all controls and failure paths, compare CLI and UI contracts, run the real Vietnamese lesson, inspect PDF and desktop screenshots, finalize usage and troubleshooting. | All product specs, README.md |

## Verification assignments and acceptance gates

All checks in each row must pass. The state and evidence ledger follows.

| ID | Independent verification GOAL | Required automated, regression and security checks |
|---|---|---|
| M0-A | Reconstruct the baseline and verify that every claim and assigned responsibility has a source. | Inspect git ls-files/status/log, read specs and source, run doctor, syntax/imports and test discovery, inspect sample logs/PDF. Check README commands, Markdown links, ignored paths and staged scope. Compare renderer package declarations to the install prerequisites, including geometry outside the doctor trial. |
| M0-G | Independently reproduce documentation checks and trace every initialization requirement to a deliverable. | Check task IDs, references, prerequisites, status transitions, implementation/verification goals, conflicts, no-tools and SVG policies. Assert M0 precedes approval and M1-A explicitly depends on approval. Recheck prior audit fixes and confirm a documentation-only diff. |
| M1-A | Demonstrate a caller can observe each stage in order without Qt or process exit. | Test silent doctor import, missing binary/login, trial timeout, CLI exit codes, CLI without callback, ordered fake-provider success, validation rounds and failed runs. Confirm one terminal event, closed files, secret-free diagnostics and immediately available prompt/log path. |
| M1-B | Verify CLI and shared loader preserve deterministic lesson boundaries and reject unsafe input before AI. | Cover several Markdown files, relative assets with identical names, sibling source, Vietnamese and converted encodings, binary, missing image, symlinks, escape, aggregate/count/byte limits, safe and rejected SVG and no URL fetch. Check distinct runs for same-folder inputs. |
| M1-C | Verify malformed or unsafe provider output cannot advance to rendering. | Test types, empty and duplicate IDs, valid old blocks, unchanged indentation/blank lines, terminal input/output provenance, order and unknown titles, language fidelity, leak threshold, bounded excerpt, no-tools fresh calls including retries, unchanged/exhausted errors and no PDF. Verify timeout/reap and redacted failures. |
| M1-D | Prove the PDF contains every validated block in order with verbatim code and visible badges. | Extract PDF text and inspect actual pages for Vietnamese/combining marks and non-source markers, compare manifests, test escaping across fields, invalid images, unsafe IDs and rejected diagrams, isolated compile failure/retry, missing converter and child timeout/cleanup. Check failed builds never publish success. |
| M1-E | Show a real QML shell remains interactive throughout success, failure and shutdown. | Test QML load, queued signal order/thread affinity, event-loop responsiveness, double start, failed doctor skipping generation, worker exception, close at each stage, released descendants and repeat runs. Inspect runtime screenshots in both themes and resized windows. |
| M1-F | Drive each input control through the actual shell and verify the resulting lesson set. | Exercise keyboard edit, both pickers including cancel, file/folder drop, invalid/remote drops, run state, folder order and per-lesson output paths. Repeat boundary fixtures through the UI. Inspect success and invalid-input screenshots. |
| M1-H | Observe and copy the exact checked prompt while Stage 2 is still waiting. | Hold Stage 2 with a deterministic signal barrier, test selectable read-only text and Unicode clipboard, empty/loading/leak failure and second-run reset. Inspect runtime screenshots with a long prompt. |
| M1-J | Reproduce correct stage and retry behavior through UI signals for each terminal outcome. | Test doctor, rounds 0–3, repeated errors, missing assets, render failure, log/output paths, success and retry reset. Verify mandatory failures cannot render and progress needs no polling. Inspect runtime screenshots of each state. |
| M1-K | Open and navigate a real multipage PDF in the running application. | Test page bounds, zoom, fit after resizing, keyboard controls, path with spaces, both external actions via captured local URLs, missing/corrupt PDFs and repeated load. Verify only current validated output can launch. Inspect actual reader at multiple scales. |
| M1-G | Independently complete the sample in the desktop and CLI and reproduce the cumulative suite. | Execute all prior checks, real doctor and real provider with separate sessions, compare schema/order/source/badges and inspect logs, Vietnamese glyphs, warning placeholder and visible pages. Re-run after failure. Exercise all controls and inspect screenshots. Record desktop platform, commands and run paths. |

## State and completion evidence

| ID | Status | Evidence |
|---|---|---|
| M0-A | DONE | Review /root/audit passed on 5bb4adf. Regression /root/baseline_regression found the missing geometry dependency. Fresh /root/prereq_recheck passed on 737c29f after correction, including comparison of all nine renderer packages, doctor, imports, links and PDF. README reviewed. |
| M0-G | DONE | Review /root/audit found the circular approval instruction. Fresh /root/recheck passed the corrected approval-order check on 8346940. Final /root/graph_regression passed on 737c29f (12 IDs, all dependencies, 18 links, ignore rules, prerequisites and diff scope). README and handoff reviewed. |
| M1-A | DONE | Exact tree f6f4859. /root/review_a_final and /root/a_regression passed after warning fixes. Nine tests, 17 doctor rows, two-page real CLI sample, nine ordered blocks, source listings and visible badge. See CHECKPOINT. |
| M1-B | BLOCKED (paused by owner 17:16) | Implementation da1fcd2 (tree e99a163). /root/b_hint_recheck passed source review. /root/b_regression passed 19 tests, 17 doctor checks, compilation/imports, recorded-response CLI and real PDF inspection. Live Stage 2 hit Claude quota during development. Final-revision live sample remains open. Resume from docs/CHECKPOINT.md. |
| M1-C | PAUSED, IN REVIEW (live gate pending) | Deterministic work on top of da1fcd2, HEAD after commit 140f7aa: typed fields, exact indentation/blank-line verbatim, language fidelity, bounded excerpt, early stop on repeated errors, process-group reap on timeout, redacted logs/artifacts/events/errors, untracked pyc. 36 tests, 17 doctor rows pass, historical blocks.json replay clean. Fresh review (c621a18e) failed 5 items; fixed; fresh recheck (40fc3435) passed all with no regression. Not yet done: live-provider run on the integrated revision, which also closes M1-B (BLOCKED). |
| M1-D | TODO | — |
| M1-E | TODO | — |
| M1-F | TODO | — |
| M1-H | TODO | — |
| M1-J | TODO | — |
| M1-K | TODO | — |
| M1-G | TODO | — |

Takeover verification update (17 December 2026): M1-C remains IMPLEMENTED with
acceptance incomplete. Self-reviewed whitespace/type corrections and mocked
provider cleanup regression tests pass in the cumulative 40-test suite.
See CHECKPOINT.md; no additional milestone is declared DONE.

## Autonomous takeover delivery — 17 December 2026

This update supersedes the pause and provider-blocked statuses above. Owner
instructions replace independent-agent review with a separate self-review pass.

| Task | Current status | Evidence / remaining acceptance |
|---|---|---|
| M1-B | DONE | Live sample completed through desktop worker; final PDF inspected. |
| M1-C | IMPLEMENTED | Typed/whitespace/language checks, retry and cleanup regression tests pass; language fidelity remains heuristic. Live validation passed. |
| M1-D | IMPLEMENTED | Native sandbox, limits, generated names, image recheck, SVG converter fallback, TikZ retry/fallback, markers and exact listings implemented. Real PDF and containment tests pass; exhaustive converter cases remain unverified. |
| M1-E | IMPLEMENTED | QML/QThread shell, preflight, repeat/double-start/cancel tests and runtime screenshots. Physical-desktop shutdown permutations unverified. |
| M1-F | IMPLEMENTED | Typed path, native pickers, drops, shared folder loader. Native dialog/drop interaction acceptance remains unverified. |
| M1-H | IMPLEMENTED | Immediate selectable prompt and Unicode clipboard tested. |
| M1-J | IMPLEMENTED | Progress, rounds, diagnostics, retry and cancellation connected; failure/recovery tests pass. |
| M1-K | IMPLEMENTED | QtPdf reader, navigation/zoom/fit/open actions; dynamic PDF load and page navigation tested. Corrupt-PDF acceptance remains unverified. |
| M1-G | IMPLEMENTED | Live desktop pipeline PDF and recorded-response real-render regression pass. Exhaustive platform interaction matrix remains open; see CHECKPOINT. |

## OpenCode / DeepSeek runtime migration — 17 December 2026

Supersedes the Claude Code runtime above. The single AI runtime is now the
OpenCode CLI running the configured paid model (`config.toml`
`[backend].model = "opencode-go/deepseek-v4.1-flash"`, verified via
`opencode models` / `~/.local/state/opencode/model.json`). No AI leader,
planner, reviewer, hidden AI call, or automatic model fallback.

| Area | Status | Evidence / remaining acceptance |
|---|---|---|
| Deterministic Stage 1 | DONE | `prompt-master`/AI planner removed; `stages.master_prompt()` composes framing + core rules + profile + contract once each (`PROMPT_VERSION`). `leak_check` kept as assertion. |
| Teaching prompt + supplementary channel | DONE | Badged `ai-generated` `theory`/`note` explanation channel sanctioned in contract, `CLAUDE.md`, `profiles/coding.md`; `check_heading_order` pins only source titles; anti-fabrication rule added. |
| OpenCode adapter | DONE | `backends/opencode.py` (tool-free agent + permission deny, archived session, stdin prompt, tolerant JSON parse, process-group reap, cancellation, `context_window`/`request_count`). `backends/claude_code.py` removed. |
| Usage limits | DONE | `flow.review_rounds = 0` → one request, no live retries; optional user-set rounds. Summary records model, `ai_requests`, context window, prompt version. |
| Offline tests | DONE | Full suite 55 tests pass (`QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests`), mocked provider only. |
| Live acceptance | PENDING (user-authorized only) | No live OpenCode/Claude inference or PDF acceptance run during implementation. Pending: one `opencode run` live Stage 2 to confirm `--format json` output shape and the tool-free agent config against the real CLI. |

### NDJSON adapter parse fix — 17 December 2026

The one live run at 133eb3f returned valid model output but failed the review
gate: `opencode run --format json` emits a newline-delimited stream of event
objects, and `_extract_text` assumed a single JSON object. Fixed
`backends/opencode.py:_extract_text` to parse the NDJSON stream and concatenate
the ordered `text` events' `.part.text` (malformed/incomplete lines skipped,
raw fallback and single-object shapes kept). Error handling, model restriction,
usage accounting, process isolation and cancellation unchanged. Focused offline
tests added (single/multiple text events, malformed+truncated streams, replay of
the captured response). Replaying the captured live response
(`out/vi-gpio/20261217-193922-3sm7wgly/attempt0.raw.txt`) through the normal
parse → validate → LaTeX stages passes the review gate with zero errors and
renders a PDF. The live-acceptance parsing item is now closed; a fresh live run
remains the only unverified step.

### Frontend foundation + interactive prototype — 17 December 2026

Research-approved frontend work (no production UI/backend change). All offline.

| Area | Status | Evidence |
|---|---|---|
| Frontend rules | DONE | Slimmed `docs/rules/frontend.md` to an index + frontend/backend boundary + AI-usage protection + error/recovery; **fixed the stale "3 rounds / offer retry" rule → one request, user-initiated retry only**. Added `ui-architecture.md`, `ui-design-system.md`, `ui-testing.md`. Updated `docs/ui.md` and `AGENTS.md` for discoverability. |
| Design spec | DONE | `docs/ui-design.md`: three directions (A native / B academic / C studio) evaluated; selected **B — minimal academic document workspace**; full token set (light/dark), typography (Noto, Vietnamese), spacing/radius/elevation, components, states, responsive behavior, and the import→read→history journey. |
| Interactive prototype | DONE | `prototype/` — isolated Qt Quick/QML, mocked data, no provider, no pipeline import. Components: Theme singleton + AppButton/IconButton/StatusChip/Panel + shell. Deterministic PDF fixture via QtGui (`assets/sample.pdf`). |
| Offline verification | DONE | Headless QML load (no errors) + mock lifecycle smoke; 5 screenshots (light/dark reading, dark failure, light progress, empty) inspected and defect-free. `qmllint` unavailable (noted). |

Launch: `.venv/bin/python prototype/main.py`. Screenshots: `prototype/screenshots/`.
Not integrated into production; awaiting user approval.

## Production frontend delivery — 17 December 2026

Production desktop integrated from the approved prototype direction, with
recorded/mocked-provider verification only. The isolated `prototype/` remains as
reference. Full evidence and limitations are in `docs/CHECKPOINT.md`.

| Phase | Status | Evidence / remaining acceptance |
|---|---|---|
| 1 — Production frontend foundation | IMPLEMENTED | Typed `@QmlElement` Controller, explicit Lifecycle enum, QThread worker with queued events, semantic QML token module and components, light/dark themes, responsive rail/drawer. `qmllint` clean via module entrypoint. |
| 2 — Generation workspace | IMPLEMENTED | File/folder pickers, typed path, drop, doctor preflight, honest stage strip, cancellation, close-while-busy, collapsible selectable prompt inspector, structured error kinds, user-initiated retry, real summary metadata. |
| 3 — PDF reading and document management | IMPLEMENTED | QtPdf reader with navigation/zoom/fit, history from output root, persistent QSettings theme/output root, validated external open actions, empty/loading/success/failure/corrupt-PDF states. |
| 4 — Visual quality and performance | IMPLEMENTED | Offscreen light/dark wide/narrow screenshots inspected and defects fixed (prompt text rendering, reader toolbar overlap, elision/focus); 64 offline tests pass including keyboard shortcuts, zoom/resize and history click. Physical Wayland/fractional scaling unverified. |
| 5 — Final acceptance and Fedora release | IMPLEMENTED (v0.1.0 RC) | Local install/launch/uninstall verified in temp prefix; `noarch` RPM + SRPM built and inspected; desktop entry and SVG icon validated; README updated. System RPM install, physical desktop dialogs/drop and live provider run remain unverified/blocked by environment and policy. |

## PDF Design System V3 — Minimal Engineering Handbook — 18 December 2026

| Area | Status | Evidence |
|---|---|---|
| Schema + deterministic outline | DONE | Optional source `title`/`level` and `heading` block; `stages.source_outline()`; prompt v4 teaching/structure contract; validators/tests pass. |
| V3 renderer and doctor | DONE | Minimal slate/blue/teal design, typographic cover, grouped clickable TOC/bookmarks, coherent terminal component with compact provenance, light tables with repeated headers, non-breaking short boxes, package dependency doctor checks (20 checks OK). |
| Offline replay + visual review | DONE | `out/replay-c-to-elf-v3/lesson.pdf` 45 pages, 176 blocks, 60 unique bookmarks, 9 external links, 0 LaTeX errors/overfull/missing; screenshots under `docs/screenshots/pdf-v3/`; 80 tests pass. |
| Live prompt-quality acceptance | PENDING (authorized only) | No live provider request during this phase; teaching-quality improvement requires a separately authorized run. |

## Acceptance rework V4 — 18 December 2026 (base 4ae3541)

| Area | Status | Evidence |
|---|---|---|
| Canonical Markdown heading tree | DONE | `source_outline()` index/key/parent (duplicates distinct, fences excluded); renderer restores omitted parents and emits body/TOC/68 unique bookmarks from one plan with clickable destinations; older blocks without `level` supported. |
| Editorial runtime prompt v5 | DONE (runtime); live quality pending | Updated preamble/universal rules/coding profile/contract; deterministic assembly; no schema change; teaching-quality acceptance requires authorized live generation. |
| Balanced PDF V4 design | DONE | Exact palette, blue-gray code + dark terminals, localized markers, strong tables, Needspace orphan control, balanced cover, running headers, diagram frame; 47-page replay 0 LaTeX errors/overfull/missing; visual rounds 1–3 evidence under `docs/screenshots/v4/`. |
| Resizable desktop workspace | DONE | Native SplitViews + visible SplitterHandle; collapse/reopen, QSettings persistence, reset layout; dark/outline contrast; actual mouse-drag test + real-drag screenshots; reader page preserved on resize. |
| Rules + visual review | DONE | Existing rule/docs files consolidated; native vision path verified offline; every PDF page rendered + contact sheets/full-res inspected; desktop before/after screenshots saved; 83 tests pass; doctor 20/20; qmllint clean. |

## V4 focused hotfix — 18 December 2026 (base f183368)

| Area | Status | Evidence |
|---|---|---|
| Terminal colour/padding and orphan heading fixes | DONE | Per-line `.col` verbatim preserves readable colours across page breaks while `.txt` artifacts stay byte-identical; `vspace=0pt` + compact terminal spacing; heading-chain Needspace keeps 4/6/7 with 4.1/6.1/7.1 and body content. |
| Localized provenance + diagram palette | DONE | Vietnamese marker `Do AI tạo, chưa kiểm chứng` (English unchanged); render-time SVG copy maps generic fills/strokes to V4 tokens; source assets and technical labels untouched. |
| Offline replay + verification | DONE | `out/replay-c-to-elf-v4/lesson.pdf` 44 pages, 176 manifest entries, 68 bookmarks, 37 localized markers, 0 LaTeX errors/overfull/missing; evidence `docs/screenshots/v4-hotfix/`; 86 offline tests pass; doctor 20/20; baseline V4 and v1–v3 preserved. |

## Three-state main view — Phase B.1 run-view polish (base 59e28ad)

| Area | Status | Evidence |
|---|---|---|
| Run action/title/chip polish | DONE | Top bar keeps the lesson path and pickers without its own Run/Cancel/Retry during Run; Cancel/Retry live only in the run header. Header title follows state (`Đang rèn tài liệu`, `Rèn chưa thành công`, `Đã huỷ`, `Đã xong`); internal `Giai đoạn 2` chip removed. |
| Plain failure copy | DONE | `Controller.plainError` maps failure kinds to plain Vietnamese messages (format, validation, render, OpenCode login, cancelled, fallbacks) with the one-new-AI-request retry note; drives Run step detail, Workshop/bottom status and Home diagnostics while technical messages/validation errors stay in **Chi tiết** and the event log. |
| Step detail, prompt label, live usage | DONE | Step detail wraps to two lines with full tooltip (no mid-word count ellipsis); right label is `PROMPT GỐC`; compact **Model & sử dụng** shows request count, tokens and elapsed time as soon as step events report them and sizes to content. |
| Verification + visual evidence | DONE | `compileall` passed; `qmllint` clean; full offline suite once: **138 tests OK**; recaptured `docs/screenshots/run-view/*-v2.png` (v1 kept) and `contact-sheet-v2.png`, inspected natively in 2 rounds (round 2 clean). No pipeline changes or AI requests. |

## Three-state main view — Phase B run timeline (base bd5272e)

| Area | Status | Evidence |
|---|---|---|
| Pipeline step events | DONE | `pipeline.run` emits structured `step` events for read/prompt/generate/validate/diagrams/render with `started_at`/`ended_at`/`duration_s` and only measured facts; `generate` reports request sent + receiving (from `on_start`) and provider-reported tokens when present; failure/cancellation finalizes the active step with a short message; finalized events persist in `summary.json` `events`; `Renderer.prepare_diagrams`, `page_count` and `latex_errors` supply diagram/render facts. Tests use the recorded `c_to_elf_v7_live` and `vi_gpio_v8_live` fixtures (offline, no AI). |
| Run timeline UI | DONE | `RunView.qml` replaces the Phase A shell with the five-step vertical timeline (Đọc bài → Lắp master prompt → AI viết → Kiểm tra → Dàn trang): status icons, one event-derived detail line, observed duration, Cancel/Retry, collapsible short event log and read-only master prompt on the right; no percentages/time estimates; all strings through `desktop/strings.py`; pipeline failure/cancellation keeps the failed/cancelled step visible until Trang chủ. Bít `validating`/`diagram` wired from validate/diagram steps; `imagegen` remains reserved. |
| Read leftovers | DONE | Read bottom status shows `Đang đọc trang x/y`; long Read header titles stay one line, elided with `…`, full title in tooltip; `test_thumbnail_cache_rendered_off_ui_thread_and_reused` is mtime/timing-free (patched render counter + loader-finished waits) and passed 20 consecutive runs. |
| Verification + visual evidence | DONE | `compileall` passed; `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml` clean; full offline suite run once: **137 tests OK**. Offscreen light/dark screenshots `docs/screenshots/run-view/{run-generate,run-validate,run-failed,run-cancelled,read-status}-{light,dark}.png` plus `contact-sheet.png` (mocked step events; recorded real renderer for Read) inspected natively in 2 rounds (round 1 fixed cancelled capture; round 2 clean). |

## Three-state main view — Phase A.2 polish (base d67426f, branch ui-mascot)

| Area | Status | Evidence |
|---|---|---|
| Lesson title resolution | DONE | Shared resolver picks manifest/summary title, else PDF metadata title (`QPdfDocument.metaData(Title)`), else lesson/PDF file name; history cards, open-history status and Read header show the lesson title (e.g. "Bài 1: Điều khiển LED bằng GPIO" instead of "lesson"). History thumbnail/crop runs in the loader thread; run completion resolves title in the worker thread. |
| Cover-crop thumbnails | DONE | `_pdf_preview` renders page 1 off the UI thread and crops a 2.65:1 band around the cover title area (detected dark text band ignoring the accent strip), falls back to the first content page when the cover crop is mostly blank, saves under the v3 cache key and reuses cached files. |
| Read surface + outline | DONE | Reader area uses `surfaceSunken` neutral backdrop with subtle frame border so the white page edge is visible in light and dark; outline highlights only one current row (accent + bold) while all other entries use normal text style/weight. |
| State consistency + small items | DONE | Workshop and bottom status line both return to the idle message when Mascot settles done/cancelled→idle; drop-zone content group is centred; labels renamed "Số request AI" and "Vòng sửa"; Home left column left empty under Xưởng (simpler option — recent history already in centre). |
| Tests + visual evidence | DONE | Added tests for title priority (summary/manifest/PDF metadata/file name), cover crop + blank-cover content-page fallback, outline single highlight, Workshop status settle, and updated Read field/surface assertions. `compileall` passed, `qmllint` clean; full offline suite once: **101 tests OK (1 pre-existing skip)**. Recaptured `docs/screenshots/main-view/{home,read}-{light,dark}-v3.png` (v1/v2 kept) and rebuilt `contact-sheet-v3.png`; inspected natively in 2 rounds (round 1 fixed Read title wrapping; round 2 clean). |

## Three-state main view — Phase A.1 polish (base 62b0f02, branch ui-mascot)

| Area | Status | Evidence |
|---|---|---|
| Vietnamese UI + centralized strings | DONE | Added `desktop/strings.py` Vietnamese table (locale-selectable) and `Controller.tr(key)`; QML components, dialogs, Workshop/status labels, settings, details and prompt bar read from the table; model ids, paths, code and pipeline content stay as data. |
| Home polish | DONE | Top bar shows only brand + theme + settings until a lesson is selected (path/Run/file row then appears); heading "Rèn bài học thành giáo trình"; dashed primary-tinted drop zone with upload icon and hover highlight; left column is nav + Workshop only with no Model & usage; library list moved to the **Thư viện** tab (`LibraryView.qml`); recent-card thumbnail crop-top fills its frame. |
| Read polish | DONE | Left column is outline-first with compact Workshop strip (small Bit + state label) and no Model & usage; right pane keeps Lần chạy and gains collapsible Prompt gốc; second Bit and Read bottom master-prompt bar removed; document title replaces the generic reading label; context field labeled "Giới hạn ngữ cảnh" with grouped digits (`1.000.000`); fit-width default retained. |
| Workshop padding | DONE | Workshop content uses `Theme.s3` outer padding and `Theme.s3`/`Theme.s2` spacing; compact strip variant uses the same padded container so sprite, tone dot and text never touch edges or each other. |
| Tests + visual evidence | DONE | Updated tests for Vietnamese strings/visibility rules and added Read layout assertions; `compileall` passed, `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml` clean; full offline suite run once: `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q` → **98 tests OK (1 pre-existing skip)**. Recaptured `docs/screenshots/main-view/{home,read}-{light,dark}-v2.png` (old `*.png` kept) and rebuilt `contact-sheet-v2.png`; inspected natively (2 rounds, round 2 clean). |

## Three-state main view — Phase A (base 436538b, branch ui-mascot)

| Area | Status | Evidence |
|---|---|---|
| Navigation + Home state | DONE | Left nav Trang chủ / Thư viện / Đang đọc above constant Workshop; Home heading/actions, large drop zone reusing window DropArea, three step cards, and Gần đây grid with QtPdf cached first-page thumbnails (rendered in HistoryLoader QThread under `$XDG_CACHE_HOME/StudyForge/thumbnails`), page count, date and per-PDF QSettings progress; conditional warning/validation/LaTeX chips only when data exists. |
| Automatic Home / Run / Read states | DONE | Controller `mainView` priority Run > Read > Home; `showHome`/`showRead`; Run state shell with lifecycle chip, status, Cancel; failure/cancellation Home diagnostics preserve prompt, log path and validation errors. |
| Read shell | DONE | Existing QtPdf reader + outline moved to left column; right context pane with collapsible Lần chạy (existing fields only) and Xưởng (compact Bit); bottom bar page x/y, progress bar, zoom/fit; last page saved per PDF and restored across a fresh QML engine. |
| Idle Model & usage | DONE | Compact panel shows model (and environment status only when doctor events supplied it); no `—` placeholder rows when idle; full details in Read pane. |
| Tests + visual evidence | DONE | 5 new desktop tests cover state switching/nav, last-page persistence/restore, thumbnail cache off-UI-thread/reuse, idle placeholder absence + token-only QML, doctor environment status; contrast pair test retained. `.venv/bin/python -m compileall -q pipeline backends render desktop tests` passed, `qmllint -I desktop/qml desktop/qml/StudyForge/Main.qml` clean, full offline suite `QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -q` → **97 tests OK (1 pre-existing skip)**. Offscreen 1180×760 screenshots `docs/screenshots/main-view/{home,read}-{light,dark}.png` captured from a recorded real PDF and inspected via native image input in 2 rounds (round 1 fixed transparent dark thumbnail + hidden Home prompt panel; round 2 clean). |
| Phase B Run timeline | DONE | Implemented in the Phase B section above; supersedes the Phase A Run shell. |
| Phase C Read quality pane | DONE | Implemented in the Phase C section below (`quality.json`, **Chất lượng** section, plain-language warnings, report-only prose ratio and AI-part navigation); multiple PDF tabs skipped to `docs/BACKLOG.md`. |

## UI mascot and Forge Workshop palette — 18 December 2026 (base fd6fdef)

| Area | Status | Evidence |
|---|---|---|
| Forge Workshop palette | DONE | Theme tokens (`canvas`, `teal`, `ember`, `stateTone`) wired; window uses canvas and panels surface; computed light/dark text-background contrast test ≥ 4.5:1; token tables updated in `docs/ui-design.md`. |
| Bit mascot + Workshop panel | DONE | `Mascot.qml` manifest-driven `AnimatedSprite` (6× integer, no smoothing/interpolation), lifecycle mapping, done/cancelled return, failed hold, 5-minute resting + wake, reduced-motion frame 0, persisted Show mascot; compact collapsible Workshop panel in left rail with indeterminate busy bar and decorative accessibility. |
| Verification + evidence | DONE | `compileall desktop`, `qmllint` clean, 6 focused desktop tests pass, full offline suite 92 tests OK (1 pre-existing skip); 8 offscreen screenshots under `docs/screenshots/mascot/` inspected in 2 vision rounds; older desktop evidence preserved. |
| Reserved states / physical checks | PARTIAL | `validating` and `diagram` wired in Phase B; `imagegen` remains unwired. Physical KDE Wayland fractional scaling (125/150%) and dialog/drop checks remain unverified. |

## PDF quality skill and prompt v6 hardening — 18 December 2026 (base fd6fdef)

| Area | Status | Evidence |
|---|---|---|
| Evidence audit and project skill | DONE | `out/replay-c-to-elf-v4-before/lesson.pdf` (47 pages) audited; `.opencode/skills/studyforge-pdf-quality/` created with `SKILL.md`, `references/checklist.md`, `references/defects.md`, `scripts/pdf_audit.py`; installed-skill audit in `docs/skills-audit.md`. |
| Prompt v6 + validation sanitization | DONE (runtime); live quality pending | `PROMPT_VERSION = "6"`, `[flow].prose_ratio_max = 0.75`, placeholder-only/Linux-only rules; `schema.sanitize_blocks` strips 25 placeholder-only AI outputs and drops 1 non-Linux variant; live v6/D1 length requires separately authorized generation (command prepared, not executed). |
| Renderer V5 fixes | DONE | Single localized marker from `LABELS`, output-part terminal badge, dash/quote ligature escaping, `_ . /`-only identifier breaks with column-width floors, one table family, consistent panel spacing, top-level heading Needspace 12, redundant source labels omitted; SVG assets untouched. |
| Replay, audit and visual verification | DONE | `out/replay-c-to-elf-v5/lesson.pdf` 43 pages, 407,189 bytes, 175 blocks, 68 bookmarks, 9 non-source markers, 0 errors/overfull/missing; before/after audit reports saved (`out/pdf-audit-v4-before.json`, `out/replay-c-to-elf-v5/pdf-audit.json`) — only D1 length 0.933 remains; visual evidence `docs/screenshots/pdf-quality-v5/`; 98 offline tests pass, doctor 20/20, compileall/qmllint clean. |

## PDF quality V5 follow-up — truthful output states and prose break repair — 18 December 2026 (base 5fc4062)

| Area | Status | Evidence |
|---|---|---|
| Terminal output states + mixed outputs | DONE | `output_state` contract (`known_empty` allowlist vs `unknown` neutral line); `sanitize_blocks` drops placeholder lines keeping real values, empty remainder becomes `unknown`; prompt/schema/profile/CLAUDE updated. |
| Label pagination + prose identifier breaks | DONE | `\sflabel` Needspace keeps labels with 2 following lines; `_ . /` breaks restricted to narrow table cells, no `__`/extension splits, prose no splits, `\emergencystretch=8em` avoids overfull. |
| Audit/skill + replay v6 | DONE (offline); live gaps open | `pdf_audit.py` adds no-output/orphan-label/prose-split/dangling-OS-prose checks; `out/replay-c-to-elf-v6/lesson.pdf` 43 pages, 407,128 bytes, 175 blocks, 0 false no-output claims, 0 orphan labels, 0 prose splits, 0 placeholders, 0 errors/overfull/missing; audit fails only length 0.933 and `dangling_os_prose` (both captured pre-v6 fixture gaps); visual `docs/screenshots/pdf-quality-v6/`; 103 offline tests pass, doctor 20/20, compileall/qmllint clean. Prepared live command not executed. |

## PDF quality V6 follow-up — prompt v7 and negative-test output context — 18 December 2026 (base 02e31ef)

| Area | Status | Evidence |
|---|---|---|
| Prompt v7 / editorial layer | DONE | `PROMPT_VERSION = "7"`, `[flow].prose_ratio_max = 0.60`, practical-step what/command/observe/why pattern, one "Hay nhầm" note and one "Đạt:" checklist per chapter, appendix reference detail; tests updated. |
| Negative-test allowlist fix | DONE | `_context_expects_failure` downgrades exercise 7 (b139), 11.3 cp (b149) and 11.3 link (b151) to `unknown`; validator rejects failure-context `known_empty`; replay v7 has 9 known-empty / 27 unknown, 0 error-context no-output panels. |
| Replay v7, audit and verification | DONE (offline); live pending | `out/replay-c-to-elf-v7/lesson.pdf` 43 pages, 407,115 bytes, 175 blocks, 0 false no-output panels, 0 error-context panels, 0 placeholders, 0 orphan labels, 0 prose splits, 0 errors/overfull/missing; audit fails only length 0.933 and `dangling_os_prose`; focused tests + full 104 offline tests pass, doctor 20/20, compileall/qmllint clean. |
| Authorized live acceptance | PENDING EXECUTION | Exactly one authorized request with `review_rounds = 0`, no retries/fallback; result reported after commit, no prompt/code changes afterward. |

## PDF quality prompt v8 — Direction A faithful handbook + chapter summaries — 18 December 2026 (base aa681a9)

| Area | Status | Evidence |
|---|---|---|
| Prompt v8 / policy + docs | DONE | `PROMPT_VERSION = "8"`; removed `[flow].prose_ratio_max` and step-template/"Hay nhầm"/merged-"Đạt:" instructions; added one `role: "summary"` `ai-generated` chapter note per top-level `##` chapter, real lists, links/visible source URLs and lead-in adjacency; updated `CLAUDE.md`, `profiles/coding.md`, `docs/flow.md`, `docs/schema.md`, `docs/render.md`, `docs/rules/pdf-design.md`, `README.md`, skill checklist/defects; `check_length` report-only. |
| Deterministic validation + renderer fixes | DONE | `schema.normalize_lesson_blocks` summary sanitizer/warnings, source-URL fallback reference table, `lead_in_warnings`; renderer Markdown links/visible reference URLs, real `itemize`/`enumerate` + collapsed sequence recovery, compact non-breaking summary box, grouped <2-line output labels; committed v7 live fixture `tests/fixtures/c_to_elf_v7_live/`. |
| Replay v8, audit and visual verification | DONE (offline); live pending | `out/replay-c-to-elf-v8/lesson.pdf` 43 pages, 409,970 bytes, 302 blocks/manifest parity, 0 normalize warnings, 0 placeholders, 0 false no-output, 0 orphan labels/headings, 0 prose splits, 9/9 source URLs visible, 3 recovered list blocks, 0 summary boxes (pre-v8 fixture); audit only expected `dangling_lead_ins` fixture gap (b50/b114), length report-only 0.960; contact sheet + native full-res review of required pages; focused 62 tests pass, full 110 offline tests pass, doctor 20/20, compileall/qmllint clean. |
| Authorized live acceptance | AUTHORIZED, RUN AFTER COMMIT | Exactly one request `.venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md` with `review_rounds = 0`, no retries/fallback; result reported without further code changes. |

## Fedora RPM dependencies and clean-system verification — 18 December 2026 (base 74a4949)

| Area | Status | Evidence |
|---|---|---|
| RPM runtime Requires | DONE | `packaging/studyforge.spec` stays `noarch`; Fedora 45 `dnf repoquery` verified providers: `python3`, `python3-pyside6`, `qt6-qtdeclarative`, `qt6-qtpdf`, `python3-markdown-it-py`, `python3-pillow`, `texlive-xetex`, `latexmk`, 21 `tex(_*.sty)` provides for every doctor-checked LaTeX package, Noto/DejaVu serif/sans/mono fonts, `librsvg2-tools`, `bubblewrap`, `util-linux`. OpenCode CLI not required. |
| Clean fedora:45 container test | DONE | `packaging/build_rpm.sh` built `studyforge-0.1.0-1.fc45.noarch.rpm`; `dnf install` pulled 1089 packages with 1 GiB inbound/download and 3 GiB extra disk; installed `pipeline.doctor` OK except `[MISSING] opencode` / OpenCode login (intentional absence); recorded `c_to_elf_v7_live` (406,326 bytes) and `vi_gpio_v8_live` (80,347 bytes) replayed without AI to PDFs; installed desktop launched offscreen and produced an inspected 1180x760 screenshot; `dnf remove` removed package+deps and packaged files. Nested bwrap used narrow podman options `--security-opt label=disable --security-opt unmask=all --cap-add=SYS_ADMIN` (app sandbox unchanged). |
| README/docs | DONE | README `Cài đặt` uses RPM download/build, one `sudo dnf install` command, 1 GiB download/3 GiB disk note, official OpenCode install link/sign-in and menu launch; manual dependency list removed, user-level installer remains only in `docs/DEVELOPMENT.md`; DEVELOPMENT RPM notes updated. |
| Verification | DONE | `compileall` passed; full offline suite once: **138 tests OK**; final `packaging/build_rpm.sh` rebuild succeeded; no AI requests. |

## PDF quality prompt v9 follow-up — summary filtering/suppression, list tail, audit indentation and placeholder localization — 18 December 2026 (base 5c7037d)

| Area | Status | Evidence |
|---|---|---|
| Fixture + prompt/validator policy | DONE | Committed `tests/fixtures/vi_gpio_v8_live/`; `PROMPT_VERSION = "9"` knowledge-only summary bullet rule; config `[flow].summary_min_source_words = 150`, `summary_copy_overlap = 0.70`; `sanitize_summaries` keeps summaries only for chapters meeting content threshold, drops meta/near-copy bullets, drops summaries with <3 remaining bullets with warnings. |
| Renderer + audit + localization fixes | DONE | Summary titles never become headings/TOC/bookmarks/running headers (box label only); inline bullet recovery renders trailing 9.4 non-item sentence as own paragraph after list; missing-image reference placeholder localizes through `LABELS` vi/en; `pdf_audit.py` summary-box regex tolerates leading indentation and reports kept/dropped counts/reasons from `summary.json` warnings. |
| Replay v9, audit, native review | DONE | `out/replay-c-to-elf-v9/lesson.pdf` 43 pages, 409,969 bytes, 302 blocks, 68/68 outline, only expected `dangling_lead_ins` audit failure (b50/b114), 0 summary boxes; `out/replay-vi-gpio-v9/lesson.pdf` 4 pages, 80,347 bytes, 16 blocks, 7/7 outline, 0 summary kept/6 dropped, audit passed, localized placeholder; native review p.34/9.4 + vi-gpio contact/full pages + summary smoke. |
| Verification | DONE | Focused 67 tests pass; full 115 offline tests pass; doctor 20/20 OK; compileall/qmllint clean; no AI requests made. |

## Three-state main view — Phase C Read quality panel (base ac4d3cf)

| Area | Status | Evidence |
|---|---|---|
| Quality report, audit module and cache | DONE | Audit logic moved to `pipeline/pdf_audit.py` (skill script remains a working wrapper); `pipeline/quality.py` writes `quality.json` next to the PDF after render with pages, TOC entries/match, LaTeX errors, AI-marker count + 1-based page numbers, warnings and report-only prose ratio; history/local PDFs compute once off the UI thread via `QualityLoader` and reuse the signature-validated cache; no Qt in `pipeline/`. |
| Chất lượng panel + AI navigation | DONE | Collapsible **Chất lượng** section above **Lần chạy** in `ReadContextPane.qml`: plain Vietnamese rows, red LaTeX errors when > 0, expandable plain-language warnings, muted report-only prose ratio, `Đang kiểm tra…` state; **Nhảy tới phần AI viết tiếp theo** jumps/wraps across AI-marker pages, shows `x/y`, disabled with a clear note when none, never modifies the PDF; strings centralized in `desktop/strings.py`. |
| Verification + visual evidence | DONE | Offline fixture replays through the real pipeline: c-to-elf 43 pages, 0 AI parts, 2 warnings, prose ratio 0.96; vi-gpio 4 pages, 1 AI part on page 4, 9 warnings, prose ratio 1.00. Captured `docs/screenshots/quality/{c-to-elf,vi-gpio}-{light,dark}.png` and `vi-gpio-warnings-light.png`, inspected natively in 2 rounds (clean). `compileall` passed; `qmllint` clean; focused tests passed; full offline suite once: **143 tests OK**; README/CHECKPOINT/UI docs updated; no AI request made. |
| Multiple PDF tabs | DEFERRED | Skipped and recorded in one line in `docs/BACKLOG.md` (single-document controller/reader/quality state makes tabs a larger cross-cutting change). |

## Three-state main view — Phase C.1 meaningful warnings (base c9e6116)

| Area | Status | Evidence |
|---|---|---|
| Warning classification + naming | DONE | `pipeline/quality.py` (report version 2) classifies `attention` (missing source files, diagram placeholders, LaTeX errors, outline mismatch, dangling lead-ins) vs `info` (summaries skipped collapsed into one line, report-only prose ratio). Diagram placeholders dedupe original/`blockNNNN` warnings and are named by caption + chapter with no internal ids; UI wording lives in `desktop/strings.py`. |
| Attention/info UI | DONE | `ReadContextPane.qml` shows chip count **Cần chú ý** for attention only with expandable plain list, and muted collapsed **Thông tin** sub-list; prose ratio moved into info. Shared `IconButton.qml` now repaints on glyph changes so expanded chevrons update. |
| Verification + visual evidence | DONE | Offline replays: c-to-elf attention 2 / info 1; vi-gpio attention 2 (missing `assets/board-photo.png`; `Ảnh bảng mạch thực tế` in `Sơ đồ mạch`) / info 2 (`Không tạo tóm tắt cho 6 chương ngắn`, prose ratio 1.00). Captured and natively reviewed `docs/screenshots/quality/*-v2.png` (v1 kept); chevron repaint fixed and rechecked. `compileall` passed; `qmllint` clean; full offline suite once: **143 tests OK**; README/CHECKPOINT/UI docs updated; no AI requests. |

## Validator language false positive and Startup v9 replay — 18 December 2026 (base fa313cb)

| Area | Status | Evidence |
|---|---|---|
| Diagnosis and validator fix | DONE | Startup `b46`/`b52` (`Mở project/linker/stm32f103c8.ld:`) measured 1 VI char / 7 raw words = 0.143 < 0.15 on both block and source span; after technical-token exclusion only 1 natural word remains → false positive. `pipeline/schema.py` strips code/URLs/technical/quoted-source tokens, measures against the block source span (skip when non-Vietnamese prose), and warns below 8 natural words; `stages.py` logs/persists skip warnings; real translated Vietnamese prose still fails. `render/latex.py` also shows visible URLs for theory/list links after replay audit flagged missing URLs. |
| Fixture + tests | DONE | Committed `tests/fixtures/startup_v9_live/` from the latest failed run; tests cover fixture validation (196 blocks, 12 summaries, `b46` skip warning), translated prose still fatal, command-heavy block warns, non-Vietnamese source span allowed. Focused 68 tests OK; full offline suite **147 tests OK**; `compileall` passed; `pipeline.doctor` 20/20 OK. |
| Replay + audit + visual review | DONE | Offline full pipeline replay → `out/replay-startup-v9/lesson.pdf` (33 pages, 196 blocks, 50/50 bookmarks, 12 summaries kept/2 dropped, 26 unknown panels showing `Chạy lệnh để xem đầu ra`, 0 raw Markdown, 0 orphan headings, 0 LaTeX errors); `pdf-audit.json` passed all checks including 5/5 visible URLs; `quality.json` attention 1 (b46 skip warning), info skipped/trimmed summaries + prose ratio 1.361. Contact sheet + pages 1/2/4/5/18/30/33 reviewed and saved under `docs/screenshots/pdf-quality-v9/`; no AI request made. |

## Safe lesson/run deletion to system Trash — 18 December 2026 (base c1cfdce)

| Area | Status | Evidence |
|---|---|---|
| Path guard + Trash controller | DONE | History scan lists failed runs with evidence and `lessonDir`/`runCount`; `trashRun`/`trashLesson` resolve paths strictly inside configured output root (symlink escapes, fixtures, repo `out/`, source lesson and busy runs refused), move atomically via `QFile.moveToTrash`, clear open Read to Home, refresh history, and expose success/error Vietnamese notice. Failure deletes nothing. |
| Home delete UI + strings | DONE | Each recent card has themed **Xóa**; confirmation Popup defaults focus to **Huỷ**, states lesson title/run count/Thùng rác/restore, offers one-run vs whole-lesson scope, disables while busy; failed entries display error chip and no PDF open. All strings in `desktop/strings.py`. |
| Tests + screenshots + docs | DONE | `TrashDeletion` covers guard inside/outside/symlink/fixtures, Trash failure untouched, one failed run vs whole lesson, busy refusal, open-Read deletion returns Home, dialog default focus/scope/refresh. Full offline suite **153 tests OK**; `compileall` passed; `pipeline.doctor` 20/20 OK; `qmllint` clean. Screenshots `docs/screenshots/trash/{home-delete,confirm-dialog,home-after-delete}-{light,dark}.png`; README and `docs/ui.md` updated; no AI requests. |

## Saved-response re-check, source metadata, whitespace repair and layout polish — 18 December 2026 (base c47005c)

| Area | Status | Evidence |
|---|---|---|
| Shared validation + source metadata + revalidate | DONE | `stages.validate_response` shared by live gate and `run.revalidate`; new runs write absolute `source_path`/`source_sha256` (folder mapping of every source file + `source_root`, file sibling code in `source_files_sha256`). `run.revalidate` verifies latest raw/hash, refuses mismatch/missing raw/source in Vietnamese, copies raw to a new run dir leaving old evidence untouched, renders/quality with 0 requests, `revalidated_from` + original `prompt_version` + `source_verified`, reused/skipped generate step without tokens; old runs without hashes work only with existing known source + unverified warning. |
| Whitespace repair + fixture | DONE | Schema normalization restores exact source fenced text + warning `code block <id> restored from source (whitespace)` for horizontal-whitespace-only drift; other changes still fail `code is not verbatim`. Committed `tests/fixtures/startup_v9_live_ws/` from `20261218-154830-wvccmcrw`; exact b11 diff one extra space before `Kiểm tra kết quả khởi tạo`; raw validation fails b11, after repair passes and equals source. |
| Desktop UI + quality/layout | DONE | Failed-run RunView/Home diagnostics show primary **Kiểm tra lại (không tốn lượt AI)** + relabelled **Viết lại bằng AI (1 lượt)**; failed Home history offers re-check; old-run unverified source note visible; quality classifies language-skip/code-restore/source-unverified as info while keeping `other_warning`; summary boxes and inline-code list items use `\RaggedRight` (body paragraphs stay justified). Strings in `desktop/strings.py`. |
| Tests + replay + visual evidence | DONE | 9 new revalidate/meta/repair tests, quality/renderer and 3 desktop UI tests; full offline suite **166 tests OK**; `compileall` passed; `pipeline.doctor` 20/20 OK; `qmllint` clean. Offline revalidate replay `out/revalidate-startup-v9/lesson.pdf`: 33 pages, 196 blocks, 0 requests, audit passed, quality attention empty, info includes skipped/trimmed summaries + source_unverified + language_check_skipped + prose ratio 1.361. Screenshots `docs/screenshots/revalidate/failed-run-buttons-{light,dark}.png`, `summary-before-light.png`, `summary-after-light.png`; README/docs updated; no AI requests. |

## Multi-lesson job queue, folder checklist and batch Run view — 18 December 2026 (base 4019037)

| Area | Status | Evidence |
|---|---|---|
| Job queue + parallel limits | DONE | `desktop/controller.py` replaces one worker with per-lesson jobs (`generate`/`revalidate`, status, run dir, events, summary) and per-job workers; `[flow]` `max_parallel_generate` (2) / `max_parallel_render` (1) semaphores wrap existing pipeline steps; duplicate active paths rejected; per-job failure isolation and cancel/cancel-all; one generate job = 1 request, revalidate = 0; `tests/test_jobs.py` proves bounds/overlap, isolation, cancellation, duplicates, real recorded-pipeline request counts and distinct run dirs. OpenCode concurrency checked read-only (shared SQLite WAL/service, unique temp cwd/config + fresh archived session per job, no conflicting project state); no live requests made. |
| Choosing many lessons | DONE | Multi-select `.md` file dialog, multi-file drag-drop, and folder picker detect nested lessons and open an all-checked modal checklist (title + path, toggle/select all/clear all, start selected); single-lesson folder mode preserved. Strings centralized in `desktop/strings.py`. |
| Batch Run view + mascot | DONE | `RunView.qml` adds compact job list (title, step, `Theme.stateTone` tone, elapsed, per-job cancel), selected-job detailed timeline, overall progress line, cancel-all copy, all-finished summary with PDF links and failed-job re-check/rewrite actions, and no auto-open for batches; mascot uses aggregate lifecycle/step; single runs keep old behavior. |
| Failed copy + neutral delete control | DONE | Failure text explains **Kiểm tra lại** (after app update, no AI request) vs **Viết lại bằng AI** (one new request); first validation error shown in plain Vietnamese (`plainValidationError`) beside the buttons; Home card delete is a small neutral trash glyph while red stays in the confirm dialog; all strings in `desktop/strings.py`, Theme tokens only. |
| Verification + screenshots + docs | DONE | `compileall` passed; `pipeline.doctor` 20/20 OK; `qmllint -I desktop/qml ...` clean; full offline suite once: **175 tests OK**. Offscreen light/dark screenshots under `docs/screenshots/batch/` (3-job Run view, folder checklist, all-finished summary, failed-run buttons, Home delete control), inspected natively. README (non-technical Vietnamese), `docs/ui.md`, `docs/DEVELOPMENT.md`, UI rules/design and CHECKPOINT updated. Remaining unverified: real concurrent OpenCode/provider rate limits and physical KDE Wayland dialog/drop/scaling. |

## Batch Run header/counts and Home card layout copy fixes — 18 December 2026 (base 5510e95)

| Area | Status | Evidence |
|---|---|---|
| Batch Run header + progress copy | DONE | `RunView.qml`/`controller.py`/`strings.py`: batch headings aggregate (`Đang rèn N bài`, `Xong D/T bài · F lỗi`, `Đã rèn xong N bài`, `Rèn chưa thành công` only when every job failed); single-job wording unchanged; progress counts separate non-zero `xong`/`lỗi`/`đã huỷ`/`đang chạy` without counting failures as done and hidden for single jobs; batch subtitle `Mỗi bài một yêu cầu AI, không tự động thử lại.`; header cancel reads `Huỷ tất cả` for batches. |
| Batch actions and selected-job detail | DONE | Batch mode hides header-level **Kiểm tra lại** / **Viết lại bằng AI** buttons and header error line; per-job summary rows and selected job detail row keep plain-Vietnamese validation error and actions. Single-job failed runs keep header buttons/error line. |
| Home cards | DONE | `HomeView.qml` computes per-row heights so cards in a row share the taller height and the failed card's **Kiểm tra lại** button stays inside the card; successful cards show `N mục cần chú ý`, failed cards keep `lỗi kiểm tra`/`lỗi LaTeX`. |
| Verification + screenshots | DONE | Added/updated desktop tests for new strings/counts/headings/cancel-all/actions/card heights/quality labels. `compileall` passed; `pipeline.doctor` 20/20 OK; `qmllint` clean; full offline suite once: **177 tests OK**. Recaptured `docs/screenshots/batch/*.png` in light/dark and inspected natively; README/UI docs/CHECKPOINT updated; no AI requests made. |

## Enqueue more lessons while jobs run — 18 December 2026 (base d1ac346)

| Area | Status | Evidence |
|---|---|---|
| Queue append while busy | DONE | Lesson pickers, folder checklist, drag-drop and `Ctrl+O` validate and append selected lessons to the active batch without cancelling/restarting; shared generate/render semaphores and one-request-per-job behavior preserved; duplicate active path rejected with short Vietnamese `queueNotice`/status notice; invalid input while busy no longer clobbers batch state. |
| Run view + controls | DONE | Appended jobs appear at the end as `Đang chờ` until their first worker event and count separately (`N đang chờ`); single running batch heading/counters switch to batch wording on add (`Đang rèn 2 bài`, `1 đang chạy · 1 đang chờ`); output-folder change and `Ctrl+Enter` re-run stay disabled while busy. |
| Verification + evidence | DONE | Added 3 `JobQueueTests` (enqueue while running, duplicate notice, parallel limits after adding) and 1 `BatchDesktop` QML test (single→batch heading/counters); `compileall` passed; `pipeline.doctor` 20/20 OK; `qmllint` clean; full offline suite **181 tests OK**; committed and natively inspected `docs/screenshots/batch/running-plus-queued-{light,dark}.png`; README one-line update; no AI requests. |

## File picker QUrl selection fix — 19 December 2026 (base e467c22)

| Area | Status | Evidence |
|---|---|---|
| QUrl selection boundary fix | DONE | `Controller._normalize_local` accepts `QUrl` objects directly without `str(QUrl)` parsing; `setPath`, `selectFolder`, `selectPaths` and `run()` work with real QUrl values. `selectPaths`/`selectFolder` show the existing Vietnamese input-error notice when nothing usable is selected instead of failing silently. |
| QML URL conversion | DONE | `Main.qml` `selectLessonUrls` maps `selectedFiles` and multi-file drop URLs to strings; folder/pdf pickers and output-folder picker already pass `toString()`, and checklist passes indices/controller paths. |
| Tests + verification | DONE | Added controller tests for single-file QUrl (`lessonPath` + `run()` job), multi-file QUrl checklist, folder QUrl checklist/single-lesson mode, and non-.md/missing/empty selection notices; added QML-level test invoking `selectLessonUrls` with QUrl values. `compileall` passed; `qmllint` clean; `pipeline.doctor` 20/20 OK; full offline suite **183 tests OK**. Physical KDE file dialog check remains open. No AI requests. |
