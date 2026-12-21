# Live verification on StudyForge 0.4.0 (Summary mode)

Four approved live runs through the locally installed
`StudyForge_0.4.0_da3ebac4fa8c_amd64.AppImage` (built by `packaging/install-local.sh`
at commit `da3ebac4fa8ce8c9d95d295c5de13cd5420675d9`) with the real OpenCode CLI 2.5.1
and configured model `opencode-go/deepseek-v4.1-flash`, Summary mode (default), prompt
v21. Runs were driven through the native picker by `packaging/verify_live.py`
(offline `--fake` dry run first). **9 of the approved 10 provider requests were
used; one stays unspent.** All runs recorded the mode, and every sidecar was
stopped after close. At the time of these runs the app was at `da3ebac`, before
the source-fidelity token fixes that these runs helped trigger (see below).

## BAI_04_STARTUP.md

| Field | Value |
|---|---|
| Outcome | done (`Lesson ready`) |
| Profile / prompt | embedded / v21 |
| Wall time | 1062.9 s |
| Requests / retries | 2 / 1 (attempt 0 failed a schema-shape check: headings used `heading` objects instead of `title`; attempt 1 passed) |
| Tokens (reported) | input 57,386; output 10,910; reasoning 23,444; cache_read 1,536 |
| Blocks | 22 |
| Scenes | 2 kept, 0 dropped |
| Summary length | 1,215 / 6,162 source words = **19.7%** (target 15–20%) |
| Images | 2 source images reused (`h05-reset-handler-flow.svg`, `h04-linker-sections-symbol.svg`), 0 dropped |
| PSS (app+sidecar) | idle 368.6 MiB; reader 465.3 MiB; during run 882.6 MiB including the CLI at 304.1 MiB |
| Sidecar after close | stopped |

Reader screenshots in both themes: `startup-reader-light*.png`, `startup-reader-dark*.png`.

### Side-by-side with `EXPECTED_SUMMARY.md`

The approved reference (`samples/eval/embedded-startup/EXPECTED_SUMMARY.md`, never
in the runtime prompt) is ~1,000 words (15.2% of the 6,162-word source): a title,
"Bức tranh tổng thể", the main process as ordered steps, "Ý cốt lõi" grouped by
theme, "Bảng tra nhanh" with three tables (symbols/registers, worked-example
numbers, GDB commands), "Lỗi hay gặp" bullets, and "Tự kiểm tra" with numbered
questions and short answers. It contains no scene or image blocks because it is
the text shape/length target.

The live BAI_04 result matches that shape and order in Vietnamese with thematic
AI headings: a title with the big picture in its lead theory block, then seven
sections (main flow with ordered steps, memory/linker/symbols,
registers/instructions, GDB observation, GDB commands, common mistakes,
self-check), and 22 blocks (8 headings, 6 theory, 6 tables, 2 embedded
diagrams). It landed at 1,215 / 6,162 words = **19.7%**
(target 924–1,232 words, no length warning), about 20% longer than the
reference and near the top of the range. Differences are mostly heavier
lookup material: 6 tables instead of 3 (registers, instructions and GDB
observations were split into tables), common mistakes rendered as a table
instead of bullets, and the self-check as one numbered Q&A list. It passed
validation with 0 errors and 0 warnings, so all commands, addresses, numbers,
registers, symbols and code tokens are source-traceable. Visuals required by
the mode were met beyond the text-only reference: 2 valid scenes kept
(`s1` main startup process, 7 steps; `s2` Flash/SRAM linker structure, 8
steps), 0 scenes dropped, and both source images reused
(`h05-reset-handler-flow.svg`, `h04-linker-sections-symbol.svg`, 2/2 limit,
0 images dropped), each placed next to the matching idea. One live run is not
a prompt-tuning sample; no prompt change was made from it.

## BAI_02_C_TO_ELF.md

| Field | Value |
|---|---|
| Outcome | **done with errors** — both attempts failed the source-token check, the part became a clearly marked placeholder and the run completed (`Tóm tắt chưa kiểm chứng` block, re-runnable from the reader) |
| Profile / prompt | embedded / v21 |
| Wall time | 1127.3 s |
| Requests / retries | 2 / 2 |
| Tokens (reported) | input 164,583; output 55,490; reasoning 63,989; cache_read 238,976 |
| Blocks | 1 (placeholder note) |
| Scenes | 0 kept, 3 dropped (markup in labels/captions) |
| Sidecar after close | stopped |

Attempt 0 failed with eight token errors later confirmed to be **validator false
positives** (Vietnamese diacritics sliced into `m/bi`, `u/c`, `/ph`, `vector/m`;
the leading dot stripped from verbatim `.isr_vector`). Attempt 1 failed on a true
positive (`OPT` invented). The false-positive family was fixed offline afterwards
(commits `6c2c048`, `98e28d1`): replaying the recorded attempt 0 through the fixed
validator drops it from 9 errors to the single true required-scene error.

A re-run to obtain a clean Summary result for this lesson was attempted twice and
both failed at the **provider**, not the app: at 21:05 the request stalled
(DeepSeek 503 `inference_failure`), and after the doctor still reported a healthy
login/model the 21:14 re-run failed again with `OpenCode generation failed (exit 1)`
after 761 s (1 request, tokens unreported; `c-to-elf-error.png`). Per the approval
rules no further live requests were spent; a clean live c-to-elf Summary re-run
remained pending at that point.

**Follow-up (2026-12-22):** under a new approved budget of ≤2 live requests,
the installed 0.4.0 app at `a6fab7c` drove the lesson once more (2/2 requests,
1 validation retry, 339.2 s). It again ended `done_with_errors`: both attempts
produced 32-block, 2,271-word (18.5%) summaries with 2 source images, but all
3 scenes were dropped each time (a `plain_text` false positive on `__...__`
linker symbols plus a command-like step caption), so the part became a
placeholder. Evidence: `docs/screenshots/live-0.4.0-c-to-elf/README.md`.

## samples/vi-gpio/lesson.md

| Field | Value |
|---|---|
| Outcome | done |
| Profile / prompt | embedded / v21 |
| Wall time | 121.7 s |
| Requests / retries | 2 / 1 (attempt 0 tripped the same diacritic-slice false positive `o/ra`; fixed offline afterwards) |
| Tokens (reported) | input 25,658; output 2,752; reasoning 8,625; cache_read 1,280 |
| Blocks | 13 |
| Scenes | 2 kept (wiring and program-flow scenes, stepped in `vi-gpio-scene-*.png`) |
| Diagram | 1 emitted diagram dropped to a captioned placeholder (heading metadata does not match source) |
| Summary length | 132 / 205 words = 64.4% (quality warning: the lesson is very short) |
| Sidecar after close | stopped |

## samples/eval/lessons/04-maths-formulas.md

| Field | Value |
|---|---|
| Outcome | done |
| Profile / prompt | general / v21 |
| Wall time | 139.0 s |
| Requests / retries | 1 / 0 |
| Tokens (reported) | input 5,010; output 1,361; reasoning 14,616; cache_read 6,272 |
| Blocks | 10 |
| Scenes | 2 kept (quadratic-formula flow, Δ sign decision; stepped in `maths-scene-*.png`) |
| Summary length | 150 / 212 words = 70.8% (quality warning: the lesson is very short) |
| Sidecar after close | stopped |

## Accounting

- Provider requests: startup 2, c-to-elf 2, vi-gpio 2, maths 1, c-to-elf re-run
  1 (failed) = **9 of the approved 10**; one unspent.
- Retries were the product's single approved validation retry per part; no
  request was made outside `verify_live.py` driving the installed app.
- Offline PSS measurement at the same AppImage
  (`packaging/measure_pss.py`, fake CLI): idle 313.1 MiB, reader 388.3 MiB,
  peak run app PSS 374.3 MiB — within the `tokens.ui.budgets` PSS budgets
  (360/460/440); the real CLI process peaked at 304–324 MiB during live runs
  (budget 600).
