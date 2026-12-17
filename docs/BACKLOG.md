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
- **PDF V4 live teaching-quality acceptance:** prompt v5, V4 renderer and
  deterministic heading restoration are verified offline against the captured
  C-to-ELF fixture (omitted parent headings are restored from the original
  Markdown tree; no extra AI request). Prompt editorial teaching-quality gains
  still require a separately authorized live generation and review.
- **Desktop physical acceptance:** offscreen Qt screenshots and real mouse-drag splitter tests cover layout/state; physical KDE Wayland dialog/drop/fractional-scaling checks remain open.
- **Deferred product features:** public GitHub input, automatic subject detection,
  additional subject profiles beyond `coding`, large-lesson splitting, caching,
  roadmap PDF typography and diagram verification refinements.
- **Prototype cleanup:** `prototype/` remains an isolated reference; do not import
  it into production.
