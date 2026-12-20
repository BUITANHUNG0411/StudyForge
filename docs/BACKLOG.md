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
- **Deferred product features:** public GitHub input, further subject profiles and
  detection refinements beyond `embedded`/`coding`/`general`, large-lesson splitting, caching
  and diagram verification refinements.

## Features to rebuild in the new UI/API

- Bounded multi-lesson job queue (`max_parallel_generate`), enqueue while jobs run, skip duplicates with a notice, cancel one job or all.
- Run history scanned from `out/` (recent, library, reading).
- Re-check a failed run from the saved response without an AI request, including the source-changed guard. The backend `revalidate()` remains available; rebuild its UI/API entry point.
- Safe deletion of one run or a whole lesson to the system Trash, with the path guard.
- Quality panel: count of AI-generated sections, heading/outline match, “needs attention” versus “info” classification, jump to the next AI section; rebuild from `blocks.json`.
- A new diagram/scene format will come with the web viewer contract; current text-described diagrams use captioned reference placeholders.
- Adapters for more CLIs (Claude Code, Codex, others) once each can run a tool-free, shell-free generation session.

## Live run observations (Task 1, installed AppImage, prompt v18)

- **BAI_04_STARTUP:** live run completed (188 blocks, 12 summaries kept with 3
  trims); only 1 of 7 emitted scenes was kept. Scene drops: command-like
  captions not verbatim from source (indices 0, 5, 6), duplicate declared IDs
  with relation endpoints not active before introduction / target already
  active (1, 2, 3), caption tokens absent from source `firmware.elf`,
  `firmware.map`, `firmware.bin` (6); one block language check skipped
  (`b046`). Content/prompt quality, not an app bug.
- **BAI_02_C_TO_ELF:** live run failed validation with `code is not verbatim`
  (`c_startup_ldr`) and `block titles/levels do not match any source heading`.
  All four scenes were dropped partly because the model wrote paired profile
  kinds such as `tool:actor` as entity `kind` values instead of `tool`; the
  prompt contract's `profile_entity.kind=file:item|...` notation can be
  misread as literal kind values.
- **vi-gpio:** live run completed (15 blocks, no sums); its scene was dropped
  with `caption is not plain text` (model used Markdown/markup in the caption).

## Doc consistency

- Do not run further broad documentation contradiction sweeps. Record any other
  inconsistency noticed during later work here instead of fixing it incidentally.

## Known limitations

- **Expected-error terminal prose is not inferred by the validator:** the
  deterministic gate validates `known_empty` only against the selected
  profile's silent-on-success rules and defaults missing empty-output state to
  `unknown`; it no longer guesses from source or neighbouring prose whether a
  silent command is a negative test expecting an error/warning. The prompt tells
  the model to use `unknown` and keep source error text for expected errors, but
  a model that mislabels such a command as `known_empty` can pass validation.
  This risk is accepted. The evaluation set includes a command lesson with an
  expected error (`samples/eval/03-git-linux.md`) to watch for wrong
  `known_empty` labels.
- **Scene emission and validation vary between runs:** repeated runs of the same
  lesson and prompt can emit a scene in one run, omit it, or produce a scene
  that validation drops (observed on `04-maths-formulas` and `06-long-lab`
  across prompt-v16 and prompt-v18 runs). Judge prompt scene changes with
  repeated runs per lesson, not a single run.
- **Prompt v19 candidate remains unmerged (`prompt-v19-candidate`):** the
  same-session 40-request Task 2 comparison (v18 main vs candidate worktree,
  5 lessons x 4 runs x 2 versions, retries disabled, trees unchanged) kept
  v18. v18 had 20/20 done, 0 parse/validation errors, NOTES expectations
  11/16, expected scenes 3/8, expected summaries 8/8, trims 1/1 bullet; v19
  had 18/20 done, 1 parse error (`04` run 3 `Extra data`), 1 validation-error run
  (`04` run 4; 14 schema error entries across 7 heading blocks with
  additional property `heading`), NOTES 10/16, expected scenes 2/8
  (vi-gpio scenes 3/4 vs 0/4), expected summaries 6/8, trims 3/4 bullets.
  v19 is worse on fidelity and expected scenes; the branch is kept for
  reference and not merged. Note that general-profile lessons still receive
  v18 universal rules that mention technical examples (boot/compile/register).
- **Prompt contract paired kind notation can be misread by the model:** the v18 scene contract lists profile kinds as `file:item|register:data|...`; models sometimes copy the paired string into an entity `kind` (for example `register:data`), so scenes drop with `kind is not available to the selected profile`. Observed under coding in Task 1 c-to-elf and under the embedded profile in Task 3 (startup runs 2/3, c-to-elf all runs, vi-gpio all runs). The embedded vocabulary itself includes those kinds; a fix needs an approved prompt-contract wording change and repeated runs.
- **Embedded profile content quality needs monitoring:** in Task 3 embedded live runs `c-to-elf` had a 1/3 heading title/level validation error, and near-copy summary trims occurred in 5/6 BAI fixture runs (10 bullets), so scene/summary fidelity on embedded lessons is still noisy and should be watched in future evaluations.
- **Related shell commands can split into separate terminal blocks:** a single
  source shell fence in `samples/eval/03-git-linux.md` was emitted as separate
  terminal blocks across runs. In prompt-v18 run 2, the same lesson emitted its
  shell command fences as `code` blocks instead of `terminal` blocks while
  preserving the text and expected-error output; block-type choice can vary.
- **Summary near-copy trimming still occurs occasionally:** the deterministic
  near-copy filter still trims an occasional summary bullet (observed in a
  `06-long-lab` prompt-v16 rerun and `04-maths-formulas` prompt-v18 run 1).
- **Proper maths rendering needs a source maths syntax first:** the reader currently renders formulas only as inline code spans (short spans stay on one line; long spans wrap at spaces/operators). Fractions, radicals, matrices, display equations and semantic math markup need a maths syntax in the source Markdown (for example LaTeX or MathML) and a bundled local renderer before the viewer can typeset them; plain text will not be guessed into math.
- **Viewer memory use needs watching:** the throwaway Tauri/WebKitGTK spike
  measured about 430 MiB peak RSS for the app process tree on the reference
  machine (`spikes/webkitgtk/REPORT.md`); the installed AppImage sample measured
  about 631 MiB peak RSS including the bundled Python sidecar. Set and check a
  real viewer memory budget before release.
- **Scene viewer polish — vi-gpio:** the `chân 17` → `đèn` relation takes a long
  detour through the lower plane, and some relation labels sit noticeably away
  from their own edges (for example “chân lên mức cao” and “đèn sáng”).
- **Scene viewer polish — 06-long-lab:** the “warm cup” container tile shows an
  inner double outline, and a relation arrow runs along the plane edge.
- **Scene viewer language mixing:** scene cards mix UI-language controls
  (Scene/Steps/Previous/Next) with lesson-language captions and AI markers.
- **Scene relation-label `change` actions:** `stateAtStep` updates changed
  relation labels, but placement/labels are computed from the original relation
  definition, so labels added by a later `change` action are not shown and
  longer changed labels keep their old collision box.
- **Very long node labels:** labels near `[scene].max_label_length = 160` wrap
  past the fixed tile height and can collide with other tiles or labels.
- **Product-screen memory and first-render not yet re-measured under budgets:**
  the installed AppImage smoke records single cold-start (~1.44 s median over 3
  launches) and peak RSS (~628 MiB) samples, but the product viewer still lacks
  repeatable first-render and memory budget checks on the reference machine.
