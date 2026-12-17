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
- **PDF v8 live teaching-quality / dangling-lead-in / summary acceptance:**
  Direction A (`PROMPT_VERSION = "8"`) drops the hard prose budget and rigid
  step template, keeps lab-style lessons nearly complete and adds per-chapter
  `Tóm tắt nhanh` summary notes, real list rendering/recovery, Markdown link
  and visible source-URL handling, and lead-in adjacency warnings/checks. The
  captured prompt-v7 live run (committed under
  `tests/fixtures/c_to_elf_v7_live/`) and its offline replay
  (`out/replay-c-to-elf-v8/`, 43 pages, 409,970 bytes) verify the deterministic
  fixes offline; the remaining audit failure `dangling_lead_ins` is the
  expected captured-v7 fixture gap (5.2 `b50`, A.3 `b114`), and that fixture has
  no AI summary boxes because it predates prompt v8. The renderer does not
  rewrite prose; an authorized live generation must verify prompt v8 produces
  valid chapter summaries, removes dangling lead-ins, and keeps lab content
  complete.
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
