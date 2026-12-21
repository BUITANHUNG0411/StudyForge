# Adding a subject profile

StudyForge is subject-agnostic. A lesson type under `profiles/` is one
self-contained subject profile named `<name>` matching `^[a-z][a-z0-9_]*$`.
Adding one needs no changes to `profiles/universal.md`, the block contracts or
the viewer. Do not translate lessons: profile rules are written in English like
the rest of the code and docs, and generated content follows the lesson
language.

## The three files per profile

Each `<name>` has three required files plus an optional Summary overlay in `profiles/`:

1. **`<name>.md`** — the subject-specific content rules. It is loaded verbatim
   as the `=== SUBJECT PROFILE: <NAME> ===` prompt layer. Keep it
   self-contained, state rules only for subject content that is actually
   present, and do not repeat or contradict the universal content rules in
   `profiles/universal.md` or the contract in `contracts/`. Good profile rules
   cover subject-specific fidelity, syntax/reference preservation, terminal or
   command behavior only if the subject uses it, tables or notation, and output
   edge cases. `profiles/coding.md` is the worked example; `profiles/general.md`
   is the minimal profile.
   **`<name>.summary.md`** (optional fourth file) is the Summary-mode overlay
   loaded as `=== SUMMARY PROFILE: <NAME> ===` in the v21 Summary master prompt.
   It holds only subject-specific Summary-mode rules (fidelity of subject
   tokens and quick-reference tables, concrete scene/structure opportunities,
   source-image reuse). When absent, `profiles/general.summary.md` is used.
   Full-mode prompt bytes are unaffected by this file.
2. **`<name>.scenes.v1.json`** — the scene vocabulary extensions. It must have
   `schema_version: 1`, `profile: "<name>"`, and `entity_kinds` /
   `relation_kinds` maps from each profile kind to exactly one core parent from
   `contracts/scene-vocabulary.v1.schema.json` (entities: `item`, `container`,
   `actor`, `data`, `location`, `event`; relations: `produces`, `transforms`,
   `contains`, `flows_to`, `uses`, `depends_on`, `configures`). Profile kinds
   cannot redefine core kinds. The viewer draws every profile kind with its
   declared core parent whenever it has no dedicated component. After editing
   this file run `cd ui && npm run generate:types` so
   `ui/src/generated/vocabulary.ts` includes the new parent mappings; do not
   hand-edit generated files. Empty maps are valid and mean core kinds only.
3. **`<name>.rules.v1.json`** — machine-readable command and silence rules. It
   must have exactly `schema_version: 1`, `profile`, `command_words`,
   `scene_command_words`, and `silent_on_success` with `executables` and
   `with_any_flag`. `command_words` are the subject executables used by that
   profile's deterministic selection signal and command-caption detection
   (each selector reads its own profile's words; embedded uses
   `embedded.rules.v1.json`); `scene_command_words` are command-like words
   rejected in scene captions;
   `silent_on_success` lists commands (or executable + flag combinations) whose
   successful empty output may become `output_state: "known_empty"`. Use empty
   lists/objects when the subject has none.

The pipeline loads these files by name through `pipeline.stages`; missing,
malformed or mismatched-profile required files fail clearly instead of falling
back. The selected profile name, reason and `scene_vocabulary:<name>` prompt
layer are recorded in the prompt step and `summary.json`; revalidation reuses the
recorded profile (old runs without one fall back to `coding` with a warning).
Summary mode adds the `summary_rules` and `summary_profile:<name>` layers with
the same selected profile and overlay.

## Deterministic selection signals

`pipeline.stages.select_profile(lesson)` selects exactly one profile with no
AI call, in this order:

- **`embedded`** when the loaded Markdown has either (a) a toolchain command
  from `profiles/embedded.rules.v1.json` `command_words` in an inline code span
  or `$ ` line, or an `arm-none-eabi-*` token, reason `embedded toolchain`; or
  (b) at least two of the low-level signal categories, reason
  `embedded low-level signals`: register/address signals (a register term such
  as `register`, `thanh ghi`, `bitfield`, `bit field`, `trường bit`, `GPFSEL*`,
  `GPSET*`, `GPCLR*`, or two or more `0x..` values), memory/linker signals
  (`linker`, `trình liên kết`, `.ld`, `.bss`/`.data`/`.text`/`.rodata`,
  `memory region`, `vùng nhớ`, `memory map`, `SRAM`, `Flash`, `section`,
  `phân đoạn`, `symbol`, `ký hiệu`, `Reset_Handler`, `startup`, `vector table`,
  `bảng vector`), and microcontroller/peripheral signals (`GPIO`, `vi điều
  khiển`, `MCU`, `microcontroller`, `STM32`, `pinout`, `sơ đồ chân`, `chân`,
  `peripheral`, `UART`, `SPI`, `I2C`, `ADC`, `DMA`, `timer`, `ngắt`,
  `interrupt`). Generic `gcc`/`ld` commands stay in the coding profile so
  general programming is not classified as embedded; embedded toolchain words
  are the `arm-none-eabi-*`, debug-probe and binary-inspection commands. Existing lessons keep their profile
  unless clearly embedded; the recorded change is `samples/vi-gpio/lesson.md`
  (`coding` → `embedded`, reason `embedded low-level signals`).
- **`coding`** when not embedded and the loaded lesson has a fenced code line
  (three or more backticks or tildes), a shell command (an inline code span
  whose first token after an optional `$` and stripping trailing `;`, `|`, `&`
  is in `profiles/coding.rules.v1.json` `command_words`, or a Markdown line
  beginning with `$ `), or a non-`.md` source file beside the lesson.
- **`general`** otherwise. `general` adds no subject rules, no scene kinds and
  no command words.

Selection is deterministic and rule-based, not a classifier. Adding another
subject means adding its three files and a deterministic selection signal in
`pipeline/stages.py` (and a test in `tests/test_profiles.py`); the product
pipeline currently selects `embedded`, `coding` and `general` and has no
user-facing profile override, and there is no hidden model call. Keep the order and reasons stable
so recorded runs and tests remain reproducible.

## Eval lessons and expected outcomes

Any new profile or rule change must be exercised by committed lessons in
`samples/eval/`. Each eval lesson needs one line in `samples/eval/NOTES.txt`
with the format:

```
file.md — profile: <name>; language; what the lesson tests; expected scene/summary/validation outcome
```

The suite in `tests/test_eval_samples.py` checks that every lesson has a note,
that each note declares `profile: <name>`, that the deterministic selector
chooses that profile for the lesson, and that the master prompt passes the
leak check. The approved Summary-mode reference shape and length is
`samples/eval/embedded-startup/EXPECTED_SUMMARY.md` (~1,000 words from the
6,160-word startup lesson, 15.2%); tests and docs use it as the reference, the
runtime prompt never contains it, and eval loading ignores it as a lesson file
(see `tests/test_summary.py`). Include positive cases (a lesson that should
trigger the profile's rules/scenes/summaries) and negative cases (no scene or no
summaries expected) so over-triggering is caught. Record every expected outcome in `NOTES.txt`
before running live comparisons; update the eval test if the fixed eval set
changes deliberately. Never run a live provider request from tests or CI.

## Offline checks

Run these before any live comparison:

```sh
.venv/bin/python -m compileall -q pipeline backends api
.venv/bin/python -m unittest tests.test_profiles tests.test_eval_samples tests.test_generality tests.test_prompt_layers -v
.venv/bin/python -m unittest discover -s tests -v
cd ui && npm run generate:types && npm run typecheck && npm run test:unit
```

`tests/test_profiles.py` exercises a fake second profile end to end, including
prompt layers, scene-vocabulary parent mapping and rejection of unselected
kinds. `tests/test_generality.py` keeps subject-specific examples out of the
subject-agnostic layers, and `tests/test_prompt_layers.py` guards one-rule-per-
layer prompt structure. All of these are offline and use recorded/fake
responses only.

## Live comparison

Follow `docs/rules/workflow.md`: a prompt, content-rule or profile change must
first pass the offline eval and generality checks, then be judged live only by
repeated runs per lesson. State the number of runs per lesson and the total
request count in the plan and get the maintainer's explicit approval before
running anything live. Run the same session's baseline and candidate lessons
(with retries disabled and the tree unchanged during the comparison), compare
outcomes by rates rather than a single run, and inspect every kept/dropped
scene, summary and validation error. Record the results and any known
limitations in `docs/BACKLOG.md` / `TASKS.md`; do not tune a profile from one
run.
