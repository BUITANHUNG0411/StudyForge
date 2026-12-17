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
- **PDF v7 live teaching-quality / length / dangling-OS-prose acceptance:**
  prompt v7 (`PROMPT_VERSION = "7"`), editorial budget threshold
  (`[flow].prose_ratio_max = 0.60`, practical-step what/command/observe/why
  pattern, one "Hay nhầm" note and one "Đạt:" checklist per chapter, appendix
  for reference detail), negative-test output-state rule, validation
  sanitization and renderer fixes are verified offline against the captured
  C-to-ELF fixture (`out/replay-c-to-elf-v7/`, 43 pages, 407,115 bytes; audit
  passes all checks except length 0.933 because captured pre-v7 blocks are
  still near-transcription, and `dangling_os_prose` because source prose
  "Hai đường dẫn trên…" still refers to the dropped MSYS2 variant). The renderer
  does not rewrite prose; an authorized live generation must verify prompt v7
  removes both the editorial excess and dangling sibling-variant references.
- **Desktop physical acceptance:** offscreen Qt screenshots and real mouse-drag splitter tests cover layout/state; physical KDE Wayland dialog/drop/fractional-scaling checks remain open.
- **Deferred product features:** public GitHub input, automatic subject detection,
  additional subject profiles beyond `coding`, large-lesson splitting, caching,
  roadmap PDF typography and diagram verification refinements.
- **Future item — Pixel Engineer mascot:** add a Pixel Engineer mascot later as
  a future product/branding item only; not designed, implemented or referenced by
  the pipeline, renderer or skill now.
- **Prototype cleanup:** `prototype/` remains an isolated reference; do not import
  it into production.
