# StudyForge checkpoint

## Current state

- **0.4.0 (in progress): Summary mode is the default**, with Full mode kept and its v20 master-prompt bytes byte-identical for the same inputs. Summary mode sends the whole lesson as one fresh tool-free request (synthetic single-part pipeline path; oversized lessons stop at the pre-generation context-budget check), writes a short visual study summary (config `[summary]`: target 15–20% of source words, `max_images = 2`), and uses prompt v21 (`profiles/universal.md` Summary mode rules + optional `<profile>.summary.md` overlay). The approved golden reference `samples/eval/embedded-startup/EXPECTED_SUMMARY.md` is used in tests/docs only, never in the runtime prompt.
- Summary-mode validation keeps schema, provenance (AI wording `ai-generated`/`ai-inferred`, headings included), source-token fidelity, verbatim code/terminal, language, scene/image safety and source limits; it skips source-heading requirement/restoration and near-copy wording penalties. Visuals are required: a response with no valid kept scene when the deterministic process/structure signal fires is rejected for its one retry with drop reasons; extra embedded images beyond `max_images` degrade to placeholders with warnings. Validate facts report summary/source words, fraction, target range, scenes/images kept/dropped. Full mode remains byte-identical for the same inputs (recorded fixture tests pass).
- API/contracts/UI: `run_request` accepts optional `mode` (default `summary`) and `parallel_parts` (1|2); runs/results carry `mode`; new `POST /runs/<id>/generate-other`; old persisted runs default `full`. Run screen selects Summary/Full (Summary default, remembered) and parallel parts (remembered); reader shows mode badge + "Generate full version"/"Generate summary", marks non-source headings; history/recent runs show mode. OpenCode exits promptly after each part/request (lingering process-group children reaped). WebKit cache minimized and off-screen scenes/images unloaded/released; PSS measurement scripts and budgets added (`tokens.ui.budgets`).
- Verification so far: compileall OK; 236 Python tests OK; 58 Vitest OK; 21 Playwright Chromium e2e OK (full run after final test additions pending); cargo test 3 OK; AppImage 0.4.0 built once for PSS measurement. Pending: fresh independent T2 review, final install-local at reviewed commit, offline installed verification, approved live Summary verification (≤10 requests, 4 lessons) and evidence record.

## Last verified commit and result

- Baseline `2b6aa5af3e5ad227d1f071df4e33898d7e002668` (0.3.0, clean before this task). Current 0.4.0 implementation is uncommitted; review/install/live results will be recorded after commits.

## Open blockers

- No implementation blockers. Old system RPM line removed at maintainer's request (maintainer already removed it).

## Decisions taken without the maintainer

- Summary generation uses one fresh whole-lesson request when the lesson fits the context budget; oversized lessons fail before generation instead of chaining extraction+final requests (advisor pick: matches "see the whole lesson", keeps 4 live lessons within 10 requests even with one retry each, simplest/reversible). Undo: restore split-part summary orchestration.
- Summary length target is a quality warning + recorded facts, not a hard validation failure; schema/provenance/source-token/verbatim/safety checks stay hard. Config names: `[summary].min_word_fraction`, `max_word_fraction`, `max_images`.
- Required-scene check is a Summary-mode validation error (one retry with drop reasons) when the deterministic process/structure signal fires, per the maintainer's explicit "Visuals are required, not optional" instruction; individual invalid scenes still degrade to placeholders.
- App version bumped to 0.4.0 (minor), `PROMPT_VERSION` to 21, blocks v2 heading provenance enum extended (same contract major version) so AI summary headings carry AI provenance/marker in both Full validation (still source-only) and Summary validation.

## Next task

- Run full test suites, commit implementation, fresh T2 review, fix findings, `packaging/install-local.sh`, approved live Summary verification, update docs/evidence and finish autonomous loop.
