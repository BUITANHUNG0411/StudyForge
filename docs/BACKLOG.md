# Decisions and gaps

## Open gaps after the 17 December 2026 production frontend delivery

- **Physical desktop acceptance:** verify native file/folder dialogs, real OS
  drag-and-drop, KDE Wayland fractional scaling (125/150%), application launcher
  and close permutations on a physical Fedora KDE session.
- **RPM system install:** verify `dnf install` of the built RPM with all runtime
  packages available (notably `markdown-it-py`, `Pillow`, PySide6/QtPdf, TeX
  packages, fonts, bubblewrap, prlimit and OpenCode CLI). Local install launch was
  verified using the checkout `.venv` interpreter.
- **Live provider acceptance:** new-generation acceptance still requires an
  explicitly authorized live OpenCode run, including confirming that a
  deterministic `--title` plus sandbox `small_model` pinning yields exactly one
  billable provider request and reporting which auxiliary requests, if any, the
  provider still issues. Automated tests never call the live provider.
- **Usage metadata:** partial summaries are persisted for failed/cancelled runs;
  requested/actual model, pipeline requests, auxiliary requests (`unknown` when
  unreported), tokens, elapsed time and reported cost are displayed. Fields
  absent from OpenCode events remain `unknown` and are never simulated.
- **PDF prompt v9 follow-up / live prompt-v9 acceptance:** prompt v9 adds the
  knowledge-only summary bullet rule on top of v8 and the deterministic
  summary usefulness filters (`[flow].summary_min_source_words`,
  `[flow].summary_copy_overlap`, meta/near-copy bullet drops), summary-title
  heading suppression, recovered-list tail paragraphs, localized missing-image
  placeholder labels, and indented summary-box audit counts. Offline replays of
  the captured prompt-v7 C-to-ELF fixture and prompt-v8 vi-gpio live fixture
  (`out/replay-c-to-elf-v9/`, `out/replay-vi-gpio-v9/`) verify the deterministic
  behavior; C-to-ELF still has only the expected captured-v7 `dangling_lead_ins`
  fixture gap, and vi-gpio keeps 0/drops 6 summaries because its chapters are
  below the configured content threshold. No live prompt-v9 generation was
  requested or run; a separately authorized live run would be needed to recheck
  generated prompt-v9 responses.
- **Future product mode — condensed “Ôn tập” (review) edition:** add a
  separate opt-in mode later that produces a condensed review PDF from a
  lesson; Direction A's default faithful handbook + chapter summaries must not
  compress lab lessons. Not implemented in this slice.
- **Desktop physical acceptance:** offscreen Qt screenshots and real mouse-drag splitter tests cover layout/state; physical KDE Wayland dialog/drop/fractional-scaling checks remain open.
- **Deferred product features:** public GitHub input, automatic subject detection,
  additional subject profiles beyond `coding`, large-lesson splitting, caching,
  roadmap PDF typography and diagram verification refinements.
- **Future item — Pixel Engineer mascot:** add a Pixel Engineer mascot later as
  a future product/branding item only; not designed, implemented or referenced by
  the pipeline, renderer or skill now.
- **Prototype cleanup:** `prototype/` remains an isolated reference; do not import
  it into production.

## Mascot “Bit” follow-ups — 18 December 2026

- **Reserved mascot states:** `validating`, `diagram` and `imagegen` assets ship
  in `desktop/assets/mascot/` but are intentionally unwired. Wire them after
  the PDF-quality session merges, once pipeline lifecycle/event support exists
  (no synthetic events or UI-only inference).
- **Physical KDE Wayland mascot checks:** verify the 144×96 logical-pixel
  nearest-neighbor sprite at 125/150% fractional scaling (adjust integer scale
  if device-pixel mapping looks uneven), reduced-motion behavior, `QSettings`
  persistence and Workshop collapse on physical hardware; offscreen screenshots
  only prove layout at 1×.
- **Live acceptance:** no live StudyForge generation or AI request was run for
  this UI-only change; all verification used offline/mocked data.

## Three-state main view follow-ups — 18 December 2026

- **Phase B Run timeline:** add the step timeline (Đọc bài → Lắp master prompt →
  AI viết → Kiểm tra → Dàn trang) with real status/detail/duration, short event
  log and master prompt on the right; only after the PDF branch is merged and
  this branch is rebased. Add the smallest pipeline event if a step needs new
  data; no percentages or time estimates.
- **Phase C Read quality pane:** quality section from the `pdf_audit` report
  (pages, bookmarks, LaTeX errors, AI block count, prose ratio) with "Nhảy tới
  khối AI tiếp theo"; multiple PDF tabs only if they remain a small change.
- **Physical review:** verify Home/Read navigation, compact Model & usage,
  thumbnail cache, reading-progress restore and fractional scaling on physical
  Fedora KDE Wayland; offscreen screenshots prove layout only.

## Main-view Phase A.1 follow-ups — 18 December 2026

- **Physical hover/drop and scaling check:** verify dashed drop-zone hover/drop
  highlight, Vietnamese text rendering incl. combining marks, compact Workshop
  strip and 125/150% fractional scaling on physical Fedora KDE Wayland.
- **Later i18n:** `desktop/strings.py` holds the Vietnamese table and
  `Controller.tr` bridges QML; add a locale property/table when a second locale
  is requested (no second locale implemented now).
- **Phase B/C:** still deferred until the PDF branch merge and rebase, as above.
