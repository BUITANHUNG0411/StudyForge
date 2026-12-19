# Contract implementation verification

Work began on clean `main` at `54fed65`. Baseline compilation and all 88
offline tests passed. No live provider requests or pushes were performed.

## Commands and results

Static checks: `.venv/bin/python -m compileall -q pipeline backends` and
`git diff --check` before each commit. Focused modules preceded full discovery:
`.venv/bin/python -m unittest discover -s tests -v`.

| Commit | Focused tests | Full suite before / after commit |
|---|---:|---:|
| A, `1e387ee` | 42 (`test_contracts`, `test_validation`) | 93 / 93 |
| B, `7b8c749` | 46 (plus `test_visuals`) | 97 / 97 |
| C, `d889aeb` | 58 (`test_headings`, `test_validation`, `test_replay`, `test_revalidate`) | 101 / 101 |
| D, `323b607` | 21 (`test_scenes`, `test_visuals`, `test_headings`, `test_contracts`) | 109 / 109 |
| Boundary fixes, `e3d1dbd` | 22 (same modules) | 110 / 110 |
| Ordering fix, `de107dd` | 23 (same modules) | 111 / 111 |

All counts above are unittest totals, including recorded-response and mocked
integration tests; none are live-provider tests. Historical raw fixtures remain
unchanged, including the expected malformed-response rejection. The recovered
C-to-ELF output gains eight explicit source ancestors; its test asserts their
exact IDs. The GPIO golden gains only the version field, source lesson title
and a final newline; existing block content and IDs are unchanged.

Backend end-to-end: called `run.revalidate` on `tests/fixtures/vi_gpio_v8_live`
with the fixture's lesson path and an assertion that the provider must not run.
Inspected the v2 output's 16 blocks, all seven source titles in order, verbatim
code checks, provenance, logs and summary. Nine warnings comprise old missing
source-hash evidence, one missing photo, legacy diagram conversion and six
filtered summaries. `pipeline_requests` and `ai_requests` both equal zero.
Artifacts are under ignored `out/contracts-e2e/`, not committed.

UI/layout/screenshot tests: not run; the viewer does not exist and drawing is
out of scope. Each vocabulary kind has a fixture in `tests/fixtures/scenes/`.
Independent review of `323b607`: FAIL, with two reproduced boundary findings:
legacy extension fields could survive an unchecked v2 upgrade, and invalid
diagram title/level metadata could survive degradation. Compilation, 21 focused
and 109 full tests plus recorded GPIO revalidation passed in that session.
Follow-up fixes project validated v1 extensions onto known v2 fields with a
warning, validate the actual emitted document, and preserve only independently
matched source headings in visual placeholders. Added regression assertions,
including whitespace-only visual IDs and placeholder exclusion from drawable
scene limits. Follow-up verification: compilation, 22 focused and 110 full
unit tests passed; the same independent session re-checked `e3d1dbd` and
returned PASS with both reproductions fixed and 110 full tests passing.
A final combined-case check then found invalid diagram heading metadata could
prevent ancestor restoration because normalization ran in the wrong order.
Visual degradation now precedes heading restoration. Its regression passes;
compilation, 23 focused and 111 full tests pass before the ordering-fix commit.
The same independent reviewer returned final PASS on exact commit
`de107dd17084da0ce7a7da58477fa423908d29b2`, independently reproducing the combined
case with both ancestors restored, the invalid visual replaced, and no gate or
emitted-schema errors. Compilation, 23 focused tests and all 111 offline tests
passed in that review. All findings are resolved. The final documentation commit
records this evidence without changing runtime behavior.

## Prompt size

Measured `stages.master_prompt` with the unchanged universal rules and coding
profile. Estimated tokens use `ceil(characters / 4)` consistently for comparison;
these are rough estimates, not provider usage or model-specific tokenization.

| Prompt | Characters | Estimated tokens |
|---|---:|---:|
| v10 at `54fed65` | 21,338 | 5,335 |
| v11 | 23,406 | 5,852 |
| v11 scene section only | 1,943 | 486 |
| v12 | 23,792 | 5,948 |
| v12 scene section only | 2,329 | 583 |

The scene section derives field shapes and enums from the schema and includes
configured limits. It uses compact notation instead of embedding full JSON
Schemas. Prompt v12 emits the core vocabulary plus only the selected profile's
extensions and their core parents. Universal content rules were not modified.

### Scene vocabulary split (`8aced05`, fixes `20ec23d`)

Offline checks passed for compilation, 60 focused contract/scene/visual/validation/event
tests and all 112 tests. An independent review of `8aced05` returned FAIL with three
findings: the profile schema accepted core-kind redefinition directly, validation/gate
hardcoded coding instead of the selected profile, and core enum constants were
duplicated in Python. `20ec23d` makes the schema and Python wrapper reject core
redefinition (including cross-namespace), threads the selected scene profile through
`stage1`, `stage2_and_gate`, `validate_response` and `run._generate` with dynamic
`scene_vocabulary:<profile>` layers, and derives core kind sets from the vocabulary
schema. A fresh independent review of `20ec23d` returned PASS, reproducing those
boundaries, prompt v12 determinism/size (2,329-char coding section),
generic-profile gate rejection/degradation, source leak check and the full suite.
Recorded GPIO revalidation produced 16 schema-valid blocks with zero AI requests. The
existing vocabulary fixture was intentionally unchanged. No live provider request or
push was performed.

### Explicit profile selection and revalidation (`27794e7`)

Baseline on `94a9c58` was 112 passing offline tests. Compilation and the
focused modules (`test_profiles`, `test_scenes`, `test_revalidate`,
`test_validation`, `test_events`, `test_replay`, `test_contracts`,
`test_visuals`, `test_headings`) passed 87 tests; the full offline suite then
passed 117 tests (`Ran 117 tests ... OK`). Prompt version is 13 because the
coding relation parent remapping (`writes`→`flows_to`, `invokes`→`uses`,
`maps_to`→`flows_to`) changes the scene vocabulary text in the assembled prompt
(`contracts.scene_prompt` coding section 2,319 chars).

The implementation adds `stages.select_profile(lesson)` (coding only),
`stages.load_profile`, explicit profile arguments in `master_prompt`, `stage1`,
`stage2_and_gate` and `validate_response`, and dynamic `profile:<name>` /
`scene_vocabulary:<name>` layers. Revalidation reads the recorded
`scene_vocabulary:<name>` prompt layer and logs
`old run has no recorded scene profile; using coding` only when an older run
has none. Test-only fixtures `tests/fixtures/profiles/science.md` and
`tests/fixtures/profiles/science.scenes.v1.json` prove a second profile is
selected for the prompt and scene vocabulary, accepts its own kinds, rejects an
unselected coding kind through the gate, and is preserved by revalidation.
Existing vocabulary/response fixtures are unchanged.

Recorded-response revalidation of the `samples/vi-gpio` lesson through
`tests/fixtures/vi_gpio_v8_live` with the provider patched to fail produced 16
blocks, all seven source headings in order, verbatim Python code, provenance
`source` except the legacy diagram placeholder (`ai-generated`), zero
`pipeline_requests`/`ai_requests`, the fallback coding-profile warning logged,
and a passing review gate. A fresh independent review returned PASS on exact
commit `27794e72d368fa911b8f7df361f7ffc6776014ac`, independently reproducing
compilation, 87 focused tests, 117 full tests, explicit-profile/no-fallback
grep checks, mapping and v13 checks, fake-second-profile enforcement, and
zero-request revalidation. No live provider request or push was performed.

### Prompt v14 scene triggers, summaries and captions (`326cb83`)

Baseline on `932cfe2` was 117 passing offline tests. Compilation and the
focused modules (`test_scenes`, `test_validation`, `test_visuals`,
`test_contracts`, `test_backend`, `test_events`, `test_replay`,
`test_profiles`, `test_revalidate`, `test_headings`) passed 102 tests; the full
offline suite then passed 121 tests (`Ran 121 tests ... OK`). Prompt version is
14. Measured master prompt with the real universal rules and coding profile:
v13 was 23,782 characters (~5,946 estimated tokens at ceil(chars/4)) with a
2,319-character scene section; v14 is 26,318 characters (~6,580 estimated
tokens) with a 3,420-character scene section.

Prompt v14 adds the positive scene trigger (clearly described ordered
processes/structures with at least three steps and named participants MUST get
a scene; emit no scene when unclear), a short core-kind Git branch-and-merge
worked example checked against the leak test, scene-over-reference-diagram
precedence, config-derived chapter-summary thresholds (`[flow].summary_min_source_words`
and two subsections) with own-words synthesis, and caption provenance (only an
exact source sentence is `source`; restatement/combination prose is `ai-inferred`;
new wording is `ai-generated`). Static summary/diagram instructions in
`CLAUDE.md`, `profiles/coding.md` and `contracts/blocks.v2.schema.json` were
aligned. The validator now rejects a source-provenance diagram caption that is
not an exact source sentence and allows `ai-inferred` source-traceable scene
caption restatements; the historical vi-gpio fixture's non-exact source caption
consequently degrades to a placeholder, with its assertions tightened rather
than loosened. No fixture files were changed.

Cost reporting was checked against the two prior live runs: OpenCode's
`step_finish`/session metadata explicitly reported numeric `cost: 0` for this
model, so `0.0` is a CLI-reported zero, not an adapter default. Missing cost
already stays `None`/`cost_reported: false`; a recorded-response regression test
now verifies adapter parsing and run aggregation for a response without cost.
A fresh independent review returned PASS on exact commit
`326cb83a856d82334023b6dd6c516a66f834c803`, independently reproducing
compilation, 102 focused tests, 121 full tests, prompt trigger/example/leak
checks, config-override summary thresholds, caption provenance behavior, and
unknown-cost handling. No live provider request or push was performed.

### Scene fidelity rule alignment (`ca2cc8b`, fix `14d103f`)

Baseline on `3853ddb` was 121 passing offline tests. Compilation and the
focused modules passed 107 tests; the full offline suite passed 126 tests
(`Ran 126 tests ... OK`). Prompt version is 15. Measured master prompt with the
real universal rules and coding profile: v14 was 26,318 characters (~6,580
estimated tokens at ceil(chars/4)) with a 3,420-character scene section; v15 is
26,394 characters (~6,599 estimated tokens) with a 3,496-character scene
section (+76 characters, +19 estimated tokens). The short clarification states
that relation labels are optional, ordinary lesson-language words in captions
and relation labels need not appear in the source while every technical token
must, and non-verbatim step/relation wording uses AI provenance rather than
`source`.

Validator alignment: entity labels/values and entity changes keep strict source
substring matching; scene captions, step captions, declared relation labels and
changed relation labels accept ordinary explanatory words while rejecting any
absent technical token (number, hex value, register, file name, command, code
identifier); relation labels remain optional; non-verbatim source provenance is
still rejected. `visuals.degrade_scenes` now logs every validation error in the
drop warning rather than only the first. `docs/rules/scene.md` and
`docs/schema.md` were clarified for the fact/explanation split and changed
relation labels.

A recorded response from `out/vi-gpio/20261219-222436-heb85m7f/attempt0.raw.txt`
is committed as `tests/fixtures/vi_gpio_v14_live/attempt0.raw.txt` (only that
file copied outside `out/`). Its 4-step `s-seq` scene now validates and is kept;
variants with `GPIO99`, `0x1FF` or `missing_ident` in a relation label or step
caption are dropped with every error logged; a non-verbatim source-labelled
step caption is dropped. Plain changed relation labels are accepted while
absent technical tokens are rejected; entity label/value changes remain strict.

An independent review of `ca2cc8b` returned FAIL for two findings: Python 3.12+
f-string quote reuse in `pipeline/visuals.py` (breaking the documented Python
3.11+ minimum) and changed relation labels still being forced to source
substrings. `14d103f` computes the joined warning detail before the f-string and
applies the technical-token-only rule to changed relation labels while keeping
entity changes strict; a regression test was added. The same independent
reviewer returned PASS on exact commit
`14d103f127a6d38b3f4e44959e882d1db6e547e0`, independently reproducing
compilation, 107 focused tests, 126 full tests, clean worktree, both fixes and
the recorded-scene behaviors. No live provider request or push was performed.

### Live prompt-v15 GPIO check

One approved live run on `samples/vi-gpio/lesson.md` completed in
`out/vi-gpio/20261219-231753-_hnsdqp8/` with one request, zero fix rounds, no
validation errors, and 15 source blocks plus two diagrams (embedded SVG kept,
missing board photo reference). Reported tokens: input 17,677 / output 2,483 /
reasoning 8,398 / cache read 768 / cache write 0; reported cost 0.0. The model
produced `scene_gpio_sequence` (4 ordered steps, 8 entities, 7 relations,
provenance `ai-inferred`), which validated and was kept with no scene drop
warnings; only the existing missing `assets/board-photo.png` warning remained.
The raw response is committed as `tests/fixtures/vi_gpio_v15_live/attempt0.raw.txt`
with a regression test verifying validation keeps the scene. Full offline suite
passed 127 tests.

### Generality fixes and evaluation set (`6ca8f9d`, `5736012`, `9b1558a`, `512ded7`)

Baseline on `6573e2b` was 127 passing offline tests. Compilation and the
focused modules passed 113 tests; the full offline suite passed 132 tests
(`Ran 132 tests ... OK`). The four commits are: profile rules data and
threading (`6ca8f9d`), subject-agnostic prompt cleanup with generality test and
prompt v16 (`5736012`), general profile-driven silent-on-success rule replacing
prose/regex guessing (`9b1558a`), and the evaluation set with tests
(`512ded7`). Prompt version is 16; master size changed from 26,394 characters
(~6,599 estimated tokens at ceil(chars/4)) at v15 to 26,431 (~6,608 tokens) at
v16 (+37 characters, +9 estimated tokens), with the 3,496-character scene
section unchanged. The toolchain silent-on-success example now appears only in
`profiles/coding.md`.

Command semantics live in `profiles/coding.rules.v1.json` (command words,
scene command words, silent-on-success executables and gcc-family flags),
loaded through `stages.load_profile_rules` and threaded explicitly through
generation, recorded-profile revalidation, validation and scenes; a test-only
`tests/fixtures/profiles/science.rules.v1.json` covers the second profile.
Subject-agnostic prompt layers (`TEACHING_PREAMBLE`, `editorial_guidance`,
`CLAUDE.md` universal rules, `SCHEMA_TEXT`) contain none of the banned
subject-specific terms checked by `tests/test_generality.py`.

`pipeline/schema.py` no longer contains `_FAILURE_CONTEXT`,
`_context_expects_failure`, hardcoded silent command lists or gcc flags.
Missing empty-output state defaults to `unknown`; explicit `known_empty` is kept
only for selected-profile silent-on-success commands with source provenance.
Existing assertion changes: V7 `c_to_elf_v7_live` output states are now
`known_empty 10 / unknown 35` (previously 9/36), and the recovered `c_to_elf`
fixture is now `known_empty 0 / unknown 36` (previously 9/27); the validation
negative-test unit test now exercises profile silent rules and a
non-coding profile. The accepted limitation that expected-error prose is no
longer inferred is documented in `docs/BACKLOG.md` under Known limitations, and
the evaluation set includes an expected-error command lesson.

`tests/test_eval_samples.py` covers six self-written lessons under
`samples/eval/` (3 English, 3 Vietnamese; pure theory, Python/web, Git/Linux
commands including an expected-error `cp`, Vietnamese maths ordered process
expecting a scene, a very short note expecting no scene, and a long lab
expecting a scene and qualifying-chapter summaries). `samples/eval/NOTES.txt`
records each lesson's expected scene/summary outcome without being treated as a
Markdown lesson by folder discovery, and each lesson passes `stages.stage1`
plus the master-prompt leak check offline. A later approved live pass runs each
lesson as a separate command, expecting 6 generation requests total (one per
lesson; folder mode is not used).

A fresh independent review returned PASS on exact final commit
`512ded728a0c435480b98afa6bf76380fb9f27e4`, independently reproducing
compilation, 113 focused tests, 132 full tests, profile-rule threading, prompt
v16 size and banned-term checks, removed prose regexes, behavior-change counts,
evaluation coverage/leak checks, and the risk record. Follow-up comments fixed
the stale `sanitize_blocks` docstring and the `validate_response` signature
wording in `docs/flow.md`. No live provider request or push was performed.

### Evaluation-run fixes (`613de5b`, `26bc1ad`)

Baseline on `61467d9` was 132 passing offline tests. Compilation and the full
offline suite passed 139 tests (`Ran 139 tests ... OK`). Changes are in
`pipeline/scenes.py` (command-like captions now only trigger on case-normalized
command words from the selected profile's rules; standalone `-`/`+` are not
technical flags; science rules remain unaffected), `pipeline/contracts.py` and
`pipeline/visuals.py` (new `scene_errors` reports every schema error with a
`scenes[index]` path while scrubbing payload values and unexpected property
keys; warnings join all errors), and `pipeline/headings.py` (a restored parent
heading is inserted immediately before a matching chapter summary note).

Prompt checks confirmed the scene contract row and `SCENE_EXAMPLE` already show
every required field including top-level `kind:"scene"`, the example validates,
and `PROMPT_VERSION` stays 16 with no prompt-text change. `samples/eval/NOTES.txt`
now marks `03-git-linux.md` as scene optional. Raw responses from the earlier
live evaluation runs were copied to `tests/fixtures/eval_v16_live/` (03, 04,
06 only; hashes match `out/`). `tests/test_eval_regressions.py` covers the
recorded 04 math scene being kept, coding absent-command-with-flags caption
rejection, fake science rules independence, every schema error path and
payload-key scrubbing, recorded 03 expected-error `cp` output, and recorded 06
restored heading immediately before its Procedure summary.

An independent review of `613de5b` returned FAIL for one in-scope payload-echo
finding: unexpected scene property keys could appear in `additionalProperties`
schema error messages. `26bc1ad` emits safe messages for
`additionalProperties`/`propertyNames`, dedupes errors, and adds a regression
test asserting a markup/Windows-path key is absent from the warning. The same
reviewer returned PASS on exact commit
`26bc1ad2075f63dc30bef3582fffc8da1d16854c`, reproducing 7 eval-regression tests,
all 139 offline tests, clean worktree, safe schema errors, caption behavior,
heading ordering and fixture checks. No live provider request or push was
performed during the fixes.

### Scene provenance simplification (prompt v17; `85bccea`, `fa34e66`)

Baseline on `3d65781` was 139 passing offline tests. Compilation and the full
offline suite passed 140 tests (`Ran 140 tests ... OK`); the focused scene and
contract modules passed. Changes: `contracts/scene.v2.schema.json` removes
`provenance` from scene, relation and step definitions while entities keep
required provenance; `contracts/blocks.v2.schema.json` references scene v2;
`contracts.upgrade_scene` projects legacy v1 scenes onto v2 while ignoring
scene/relation/step provenance (and placeholder v1 scenes become v2
placeholders); `scenes.validate` drops only the scene/relation/step provenance
checks and keeps entity source matching, technical-token checks, command-like
verbatim captions, plain-text/markup rejection, lifecycle and limits; new runs
and placeholders emit scene schema version 2. `stages.PROMPT_VERSION` is 17;
the scene prompt rows and `SCENE_EXAMPLE` omit scene/relation/step provenance
and state that only entities carry provenance while consumers treat the scene,
relations and steps as `ai-inferred` with the AI marker. The strict-int
follow-up makes `schema_version: true` fail instead of projecting as legacy 1.

The recorded prompt-v16 06-long-lab rerun raw response from
`out/eval/20261220-010112-r9aik23g/attempt0.raw.txt` was copied byte-identically
to `tests/fixtures/eval_v16_live/06-long-lab-rerun.attempt0.raw.txt`. Its legacy
scene has eight `source` relations and one `source` step; the regression test
asserts that raw provenance exists, validation reports no errors, and the
normalized document keeps `scene_procedure` as schema version 2 with
scene/relation/step provenance stripped, entity provenance retained and no drop
warning. `docs/BACKLOG.md` records the three requested observations (scene
emission varies between runs; split shell terminal blocks in `03-git-linux`;
occasional summary near-copy trimming). Existing legacy scenes (v14/v15/v16)
remain accepted and valid.

Measured prompt sizes with unchanged universal rules and coding profile
(ceil(characters / 4) rough estimates): v16 master 26,431 chars (~6,608 tokens),
scene section 3,496 chars (~874 tokens); v17 master 26,141 chars (~6,536
tokens), scene section 3,206 chars (~802 tokens), a reduction of 290 chars
(~72 estimated tokens) from removing scene/relation/step provenance fields and
old caption provenance wording.

Recorded-response revalidation of the prompt-v15 vi-gpio run in
`out/vi-gpio/20261219-231753-_hnsdqp8` (provider patched to fail; output under
`/tmp/opencode/studyforge-e2e`, not committed) completed with status done,
`prompt_version: 15`, 0 pipeline/AI requests, `source_verified: true`, 15
blocks, one kept v2 scene `scene_gpio_sequence`, and the existing warning
`missing or unusable asset: assets/board-photo.png`. With the source lesson
directory, semantic schema validation and `contracts.document_errors` both
returned `[]`. No live provider request was made.

A fresh independent review returned PASS on exact commit
`85bccea431096dffabf24fc257f6e63a8905d2b1`, reproducing compilation, 140
offline tests, 35 focused contract/scene/eval/visual tests, schema and legacy
projection behavior, exact-command caption behavior, prompt v17 size/example,
fixture byte identity/regression assertions, docs/backlog updates and
cleanliness. Its minor observation that boolean `schema_version: true` projected
as legacy 1 was fixed in `fa34e66` (strict int check and regression assertion);
the same fresh reviewer returned PASS on
`fa34e6642ba81f5c06d1bc5409253fd2b0609ecf`, confirming 140 offline tests,
clean worktree and no secrets/out artifacts in the diff range. No push was
performed during the review.

## Remaining acceptance

Offline checks verify deterministic contracts, source matching and failure
handling, not pedagogical quality or all inferred relationships. After D,
propose exactly one generation attempt (configured OpenCode model, no retries)
of `tests/fixtures/startup_v9_live/lesson/BAI_04_STARTUP.md` for explicit user approval;
review scene selection, captions, register/value fidelity and complete text.
No live generation is included in this verification.
