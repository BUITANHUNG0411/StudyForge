# Decisions and gaps

## Backend follow-ups

- **Live provider acceptance:** requires an explicitly authorized live OpenCode
  run to confirm that deterministic `--title` and `small_model` pinning yield
  exactly one billable request and identify any auxiliary provider requests.
  Automated tests never call the live provider.
- **Usage metadata:** partial summaries persist for failed/cancelled runs,
  including requested/actual model, pipeline requests, auxiliary requests,
  tokens, elapsed time and reported cost. Missing provider fields remain
  unknown and are never simulated; future consumers must preserve that distinction.
- **Prompt v9 follow-up / live prompt-v9 acceptance:** knowledge-only summary
  bullets and deterministic usefulness filters are covered by recorded-response
  replays, including meta/near-copy bullet removal and chapter content thresholds
  in `config.toml`. The captured C-to-ELF response retains its expected
  dangling-lead-in advisory; the vi-gpio response loses six summaries below the
  content threshold. Live generated-response quality remains unverified and
  requires separate authorization for the current prompt version.
- **Future product mode — condensed “Ôn tập” (review) edition:** add a separate
  opt-in condensed review edition. The default faithful lesson with chapter
  summaries must not compress lab lessons.
- **Deferred product features:** public GitHub input, automatic subject detection,
  additional profiles beyond `coding`, large-lesson splitting, caching and
  diagram verification refinements.

## Features to rebuild in the new UI/API

- Bounded multi-lesson job queue (`max_parallel_generate`), enqueue while jobs run, skip duplicates with a notice, cancel one job or all.
- Run history scanned from `out/` (recent, library, reading).
- Re-check a failed run from the saved response without an AI request, including the source-changed guard. The backend `revalidate()` remains available; rebuild its UI/API entry point.
- Safe deletion of one run or a whole lesson to the system Trash, with the path guard.
- Quality panel: count of AI-generated sections, heading/outline match, “needs attention” versus “info” classification, jump to the next AI section; rebuild from `blocks.json`.
- A new diagram/scene format will come with the web viewer contract; current text-described diagrams use captioned reference placeholders.
- Adapters for more CLIs (Claude Code, Codex, others) once each can run a tool-free, shell-free generation session.
- The prompt framing in `pipeline/stages.py` still asks for a “technical handbook”; revise it with the scene contract.

## Doc consistency

- Visual failure policy is not fully implemented. `CLAUDE.md` and
  `docs/rules/scene.md` require invalid visuals to degrade without failing the
  lesson. `schema.normalize_lesson_blocks` only converts legacy diagrams to
  reference placeholders; `schema.validate` still rejects invalid diagram
  fields, provenance and asset paths, and scenes are not implemented. Resolve
  this in a separately scoped functional task, preserving input/process security
  failures and mandatory checks on the remaining block list.
- Heading restoration is not implemented in either new runs or revalidation:
  both use `stages.validate_response`, which checks titles/order without adding
  missing parents. CLAUDE.md now describes this behavior; its unchanged universal
  rules remain instructions to the model to emit the complete hierarchy.
- Do not run further broad documentation contradiction sweeps. Record any other
  inconsistency noticed during later work here instead of fixing it incidentally.
