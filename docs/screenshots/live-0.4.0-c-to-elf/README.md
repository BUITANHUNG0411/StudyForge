# BAI_02_C_TO_ELF Summary acceptance on StudyForge 0.4.0 (2026-12-22)

**Result: FAIL** — the single approved installed-app run completed with errors
and a placeholder; no further live requests were made.

## Setup and budget

| Field | Value |
|---|---|
| Installed app | `~/.local/opt/studyforge/StudyForge_0.4.0_a6fab7c1de68_amd64.AppImage` (0.4.0, commit `a6fab7c1de68`; linked by `~/.local/bin/studyforge`) |
| Driver | `packaging/verify_live.py --only c-to-elf --lesson ~/Github_Project/learning-stm32/Bai_02_C_To_ELF/BAI_02_C_TO_ELF.md` |
| CLI / model | OpenCode 2.5.1 / `opencode-go/deepseek-v4.1-flash` (configured default, no fallback) |
| Mode / profile / prompt | Summary / embedded / v21 |
| Lesson | `~/Github_Project/learning-stm32/Bai_02_C_To_ELF/BAI_02_C_TO_ELF.md`, SHA-256 `dc168dae2184107737b2163544616258f4629a6f23fdbe3e8778b846a66ed6ec` (byte-identical to `samples/eval/embedded-c-to-elf/BAI_02_C_TO_ELF.md`) |
| Approved budget | ≤ 2 live provider requests: 1 initial + at most 1 eligible validation/timeout retry |
| Budget enforcement | Summary mode builds one plan part; `run_part` makes at most `for attempt in range(2)` requests and retries only validation/timeout, while provider exits/errors abort immediately with 1 request; `verify_live.py` was invoked once |
| Pre-run checks | `compileall` OK; full offline Python suite 250 tests OK; `pipeline.doctor` OK without a live probe (Python 3.15.3, OpenCode present, login OK, configured model present; existing warning: global OpenCode instructions/config files found, generation may load them); no leftover app/WebDriver processes |

## Actual run

| Field | Value |
|---|---|
| Outcome | **done_with_errors** (`Completed with errors`, `1 blocks · 0 scenes`, `1 part not generated`) |
| Requests / retries | **2 / 1** (2 of 2 approved requests; attempt 0 failed validation, pipeline made its one approved validation retry; budget exhausted) |
| Wall time | 339.373 s (pipeline `elapsed_s` 339.225 s; generate step 338.952 s; attempt 0 elapsed 232.972 s, attempt 1 cumulative 338.947 s) |
| Tokens (reported, aggregate) | input 95,933; output 17,372; reasoning 25,098; cache_read 1,024; cache_write 0 |
| Reported cost / model | cost 0.0 (reported); requested model `opencode-go/deepseek-v4.1-flash`; actual model unreported (`null`); auxiliary requests unknown |
| Sidecar after close | stopped; `sidecar_stopped` true, no leftover processes |
| PSS (measured) | idle 382.8 MiB; reader 416.6 MiB; peak app+sidecar excluding CLI 517.4 MiB; OpenCode peak 324.4 MiB |

No provider 503, `inference_failure`, unexpected CLI exit, fallback, hidden
retry, or paid diagnostic request occurred. Per-attempt token usage is not
reported separately by the app and is not estimated here.

## Validation result

Both attempts failed the same Summary required-scene gate:

```text
summary mode requires at least one valid scene for the described process or
structure (command-like caption must be verbatim from source; label absent
from source or contains markup; label absent from source or contains markup;
relation label markup/control characters rejected)
```

Both saved raw responses produced the same block-level result when replayed
offline against the current repository validator (no provider call):

- 32 blocks (9 headings, 9 theory, 12 tables, 2 embedded diagrams), 0
  block-level errors or warnings;
- summary length 2,271 / 12,271 source words = **18.5%** (target
  1,841–2,454 words);
- 2 source images embedded and kept (`assets/svg/h01-chuoi-bien-dich.svg`,
  `assets/svg/h03-bo-tri-flash-ram.svg`), 0 images dropped;
- provenance: 30 `ai-generated` blocks and 2 `source` embedded diagrams with
  exact source captions;
- all 3 scenes were dropped in each attempt:
  - `scene[0]`: `command-like caption must be verbatim from source` (a step
    caption contains the command word `objcopy`);
  - `scene[1]`: `label absent from source or contains markup` for
    `__data_start__`, `__data_end__`, `__data_load__`;
  - `scene[2]`: `label absent from source or contains markup; relation label
    markup/control characters rejected` for `__data_load__`, `__data_start__`,
    `__data_end__`, `__bss_start__`, `__bss_end__` in entity and relation
    labels.

Because Summary mode requires at least one valid scene when the lesson
describes a process/structure, the failed part was replaced by its placeholder
on the final attempt: `blocks.json` is 1 `ai-generated` note block (50 words =
0.4% warning), 0 scenes kept. Reader inspection: 1 article (placeholder),
0 TOC entries, 0 scene viewers, 1 failed-parts placeholder, `missingMarkers`
empty, no embedded images, no horizontal overflow.

Root cause recorded in `docs/BACKLOG.md`: `pipeline/visuals.py` `MARKUP`
treated any `__` substring as Markdown bold, so verbatim C/linker symbols with
double underscores were rejected as markup. This acceptance task did not
change the validator, prompt, contracts, architecture or UI.

**Fix follow-up (2026-12-22):** commits `348415a` and `2b43e8f` fixed the
plain-text check to accept source-grounded double-underscore identifiers while
keeping Markdown emphasis rejected. Offline replay of both saved raw attempts
now yields 0 errors, 32 blocks, 2,271 words, 2 source images and 2 scenes kept
(1 scene placeholder remains for the unchanged command-like caption policy);
no new live provider run was made (zero-request budget).

## Evidence screenshots

Captured from the installed AppImage by `verify_live.py` into this directory:

- `c-to-elf-picked.png` — native picker selection and detected
  `opencode · 2.5.1` (the configured model is recorded in the acceptance
  result JSON and was verified by the harness before the run);
- `c-to-elf-generation-1.png` … `c-to-elf-generation-5.png` — live progress
  snapshots (`generation-5.png` shows the part on attempt 2);
  `c-to-elf-running.png` is the same image as generation-1;
- `c-to-elf-done.png` — `Completed with errors`, `1 blocks · 0 scenes`,
  `1 part not generated`, profile Embedded, mode Summary;
- `c-to-elf-reader.png` — reader showing the AI-marked `Section not generated`
  placeholder and `Re-run failed parts` action.

No scene screenshots exist because no scene was kept.

## Acceptance checklist

| Criterion | Result |
|---|---|
| Successful completion without placeholders | **FAIL** — done_with_errors, 1 placeholder note, 0 real blocks |
| Source-token fidelity | **FAIL** for deliverable (placeholder); raw attempts passed block-level token checks with 0 token errors |
| Summary length and readability | **FAIL** for deliverable (50-word placeholder, 0.4%); raw attempts were 18.5% and readable |
| Valid scenes and useful source images | **FAIL** — 0 scenes, 0 images in final lesson; raw attempts had 2 valid source images but all 3 scenes dropped |
| Technical correctness and provenance | **FAIL** for deliverable (only placeholder); raw blocks were source-accurate with correct AI/source provenance |
| Clean sidecar shutdown | **PASS** — sidecar stopped, no leftover processes |
| Request budget | **PASS** — 2/2 requests, 1 validation retry, stopped without further runs |
