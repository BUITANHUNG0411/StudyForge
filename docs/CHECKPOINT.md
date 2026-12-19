# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable.
- Versioned block/scene schemas and the core scene vocabulary schema live in `contracts/`; the coding parent map lives in `profiles/coding.scenes.v1.json` (`writes`→`flows_to`, `invokes`→`uses`, `maps_to`→`flows_to`).
- Prompt v16 requires a scene for clearly described ordered processes/structures with at least three steps and named participants, includes a short core-only worked example and scene-over-reference precedence, derives summary thresholds from `config.toml`, and enforces caption provenance; entity labels/values and technical tokens keep strict source matching while optional relation labels and captions may use ordinary lesson-language words with AI provenance. Scene drop warnings log every validation error.
- Command semantics live in `profiles/coding.rules.v1.json` (command words, silent-on-success commands and gcc-family flags), loaded through `stages.load_profile_rules` by the selected profile; subject-agnostic prompt layers contain no toolchain examples or hardcoded silent command lists.
- Explicit `stages.select_profile` selection (coding is the only shipped profile) loads the Markdown profile, scene vocabulary and profile rules; stages reject missing artifacts. Revalidation reads the recorded `scene_vocabulary` layer, warning only when an older run lacks it. Terminal validation no longer guesses expected-error prose: missing empty-output state defaults to `unknown`, and `known_empty` is gated by selected-profile silent rules (accepted limitation in `docs/BACKLOG.md`).
- Evaluation samples under `samples/eval/` (six lessons with one-line expected-outcome notes) passed a live prompt-v16 pass as six separate commands (six requests total).
- Invalid visuals become captioned placeholders; missing source ancestors are restored with stable IDs and warnings, in generation and saved-response revalidation.
- No API, viewer, drawing/layout or shell implementation in this task.

## Last verified implementation

- `512ded7` — Add subject-agnostic evaluation set and note coverage (final of four commits `6ca8f9d`, `5736012`, `9b1558a`, `512ded7`); verified with prompt v16.
- Compilation, 113 focused tests and all 132 offline tests passed (127 before).
- Fresh independent review: PASS on `512ded7`, reproducing profile-rule threading, prompt v16 size/term checks, removed prose regexes, behavior-change counts, eval coverage/leak checks and risk record.
- Details, prompt sizes and review evidence: `docs/contracts-verification.md`.

## Latest live prompt-v15 check

- The approved live run on `samples/vi-gpio/lesson.md` completed in `out/vi-gpio/20261219-231753-_hnsdqp8/` with 1 request, 0 fix rounds, no validation errors, 15 blocks, 1 warning (`assets/board-photo.png` missing), and 1 kept scene (`scene_gpio_sequence`, 4 steps, `ai-inferred`; 8 entities, 7 relations).
- Reported tokens: input 17,677 / output 2,483 / reasoning 8,398 / cache read 768; reported cost 0.0. Raw response recorded as `tests/fixtures/vi_gpio_v15_live/attempt0.raw.txt` with a regression test that validates and keeps the scene.

## Earlier live prompt-v14 check

- One approved live run on `samples/vi-gpio/lesson.md` completed in `out/vi-gpio/20261219-222436-heb85m7f/` with 1 request, 0 fix rounds, no validation errors, 15 blocks and 1 scene placeholder; reported tokens input 18,199 / output 2,903 / reasoning 7,139 / cache read 256, cost 0.0.
- The model attempted a 4-step sequence scene with core and coding kinds, but it was dropped (`label absent from source or contains markup`; relation labels and first step caption also had non-source wording) and replaced by a placeholder. The embedded SVG diagram remained intact; no usable-image diagram was degraded for caption provenance.
- The recorded scene from this run is now kept offline by the aligned prompt-v15 validator (`tests/fixtures/vi_gpio_v14_live/attempt0.raw.txt`); no live prompt-v15 run has been performed.

## Latest live evaluation pass (prompt v16, 6 separate commands)

- All six runs completed with 1 request, 0 fix rounds, no validation errors and reported cost 0.0/actual model unreported:
  - `01-pure-theory.md`: 3 source blocks, tokens 17,296/250/234/768, no scenes/summaries/warnings — matches no-scene/no-summary expectation.
  - `02-python-web.md`: 10 source blocks (3 code), tokens 17,960/530/209/256, no scenes/summaries/warnings — matches.
  - `03-git-linux.md`: 12 source blocks, tokens 17,435/1,516/6,610/768, summaries 0/0, no kept scenes; 1 dropped scene (`scene schema rejected`: raw scene missing required `kind`) replaced by placeholder; warning logged. Expected-error `cp` kept its source error text (`cp: cannot stat ...`) with no `known_empty` label. Final no-scene outcome matches; no summaries match.
  - `04-maths-formulas.md`: 13 blocks (12 source + 1 summary), tokens 18,104/1,431/2,543/256, summaries kept 1/dropped 0; scene dropped (`command-like caption must be verbatim from source`, triggered by a minus sign in the formula caption) and placeholder used. Summary/no-extra-summary matches; scene expectation fails due validator false positive.
  - `05-very-short-note.md`: 2 source blocks, tokens 17,216/139/306/768, no scenes/summaries/warnings — matches.
  - `06-long-lab.md`: 9 blocks (8 source + 1 summary) plus kept 6-step `scene-procedure`, tokens 18,384/1,494/5,953/0, summaries kept 1/dropped 0; warning restored missing parent heading `Procedure` (`sf-heading-2`) after the chapter summary note, so summary precedes its heading. Scene/summary outcomes match; heading restoration ordering needs attention.

## Fixes after the eval pass

- `613de5b` and `26bc1ad` fixed the three observed validator issues: profile command-word-only caption detection (maths minus isn't a flag), path-bearing safe schema errors logging every error without payload/property-key echo, and restored chapter headings inserted before matching summary notes. Prompt contract/example already show every required scene field including `kind`; `PROMPT_VERSION` stays 16. Recorded 03/04/06 fixtures and 7 eval-regression tests added; `samples/eval/NOTES.txt` marks 03 scene optional.
- Compilation and all 139 offline tests pass (132 before); independent review PASS on `26bc1ad` after payload-echo fix.

## Latest live eval reruns (prompt v16, 3 separate commands)

- All three completed with 1 request, 0 fix rounds, no validation errors, reported cost 0.0 and unreported actual model:
  - `03-git-linux.md`: 16 source blocks (4 heading, 6 theory, 6 terminal), tokens 17,435/627/2,144/768, no scenes kept/dropped, summaries 0/0, no warnings — matches NOTES (scene optional; no scene emitted). Expected-error `cp missing.txt backup.txt` kept its source error output and had no `output_state`, not `known_empty`.
  - `04-maths-formulas.md`: 13 blocks (7 heading, 5 theory, 1 summary note; 12 source + 1 AI), tokens 8,731/793/1,446/9,600, no scenes kept/dropped (model emitted no scene), summaries 1/0, no warnings — summary expectation met, but expected scene is not kept because none was produced.
  - `06-long-lab.md`: 15 blocks (8 heading, 5 theory, 1 note, 1 table; 14 source + 1 AI), tokens 17,641/2,556/11,335/768, summaries 1/0 (one near-copy bullet trimmed), no scene kept and 1 dropped: `scene_procedure` was schema-valid but dropped for `restructured relation requires AI provenance; restructured step requires AI provenance` (eight relations and one step labelled `source`); placeholder inserted. Explicit `h2_procedure` heading sits before summary `b_summary_procedure`; no heading restoration occurred live.

## Next task / open blockers

- No remaining implementation blocker. Live rerun observations to review: 04 produced no scene despite the expected-scene note; 06 marked restructured relations and a step with `source` provenance (correctly dropped) and trimmed one near-copy summary bullet; 03 split one source command fence into separate terminal blocks.
- Accepted limitation: expected-error terminal prose is no longer inferred (`docs/BACKLOG.md`).
- Broader multi-subject live quality and provider billing acceptance remain unverified.
- WebKitGTK spike, API and viewer work remain separate tasks.
