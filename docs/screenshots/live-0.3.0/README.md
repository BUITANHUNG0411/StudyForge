# Live verification on StudyForge 0.3.0

Two approved live runs through the locally installed
`StudyForge_0.3.0_9b2316611a01_amd64.AppImage` (built by
`packaging/install-local.sh` at commit
`9b2316611a0190278222140be4e768f4203fa0c5`) with the real OpenCode CLI 2.5.1 and
configured model `opencode-go/deepseek-v4.1-flash`. Each lesson was run once
through the native picker, using the approved budget of at most 12 provider
requests including retries; **6 requests total** were used (4 + 2), with **0
retries** and **0 failed parts**. Both runs selected the `embedded` profile and
prompt version **20** (master prompt wording unchanged; same v20 prompt for
every part, lesson title/outline context and only that part's source/assets).

## BAI_02_C_TO_ELF.md

| Field | Value |
|---|---|
| Outcome | done (`Lesson ready`) |
| Parts | 4/4 done (`1. Chuẩn bị Terminal và thư mục`, `4. Compile: chuyển C thành assembly`, `7. Link: tạo ELF và MAP từ ba object`, `11. Bài tập và tự kiểm tra`) |
| Wall time / pipeline elapsed | 726.4 s / 726.2 s |
| Per-part times | 146.4 s, 391.9 s, 447.4 s, 333.4 s |
| Per-part prompt sizes | 47,747, 40,557, 42,645, 33,890 chars |
| Retries / failed parts | 0 / none |
| Requests | 4 |
| Tokens (reported) | input 83,005; output 36,274; reasoning 122,049; cache_read 7,552; cache_write 0 (requested model `opencode-go/deepseek-v4.1-flash`; actual model unreported) |
| Blocks | 288 |
| Scenes | 3 kept, 3 dropped to captioned placeholders |
| Sidecar after close | stopped |

Scene reasons: part 2 dropped its two emitted scenes for `label absent from
source or contains markup` (one also `caption markup/control characters
rejected`); part 3 dropped one scene for `label absent from source or contains
markup` + `caption markup/control characters rejected` (3 scenes filled missing
`kind: "scene"`). Three valid scenes were kept (entities counts 11, 9 and 8).
One missing parent source heading was restored (`h0`) with source provenance.
Progress snapshots during the run showed `0 of 4 parts` initially and
`1 of 4 parts` with part 1 done, parts 2–3 running and part 4 waiting in
`c-to-elf-generation-4.png` / `c-to-elf-generation-5.png`.

## BAI_04_STARTUP.md

| Field | Value |
|---|---|
| Outcome | done (`Lesson ready`) |
| Parts | 2/2 done (`1. Chuẩn bị và thư mục làm việc`, `6. Terminal A — build thủ công và đọc ELF`) |
| Wall time / pipeline elapsed | 444.9 s / 444.8 s |
| Per-part times | 394.2 s, 444.2 s |
| Per-part prompt sizes | 34,079, 32,563 chars |
| Retries / failed parts | 0 / none |
| Requests | 2 |
| Tokens (reported) | input 32,327; output 27,694; reasoning 72,442; cache_read 7,040; cache_write 0 (requested model `opencode-go/deepseek-v4.1-flash`; actual model unreported) |
| Blocks | 202 |
| Scenes | 5 kept, 2 dropped to captioned placeholders |
| Sidecar after close | stopped |

Scene reasons: part 2 dropped one scene for `caption token absent from source:
MAP; caption token absent from source: objcopy; command-like caption must be
verbatim from source` and one for `changed value absent from source or contains
markup`. Five valid scenes were kept (entities counts 8, 12, 7, 10 and 10).
Deterministic warnings: two summary near-copy bullets trimmed (`b94`, `b180`)
and one language check skipped (`b47`). The progress snapshot
`startup-generation-1.png` shows `0 of 2 parts` with both parts running.

## Screenshots

- Progress display: `c-to-elf-generation-1..5.png` (`-running.png` is the first
  snapshot), `startup-generation-1.png` (`startup-running.png`).
- Reader: `c-to-elf-reader.png`, `startup-reader.png`.
- Picked/done states: `c-to-elf-picked.png`, `c-to-elf-done.png`,
  `startup-picked.png`, `startup-done.png`.

## Offline installed verification

`packaging/verify_installed.py` on the same 0.3.0 AppImage with a fake recorded
CLI passed: 15 blocks / 1 scene, native picker, recent lesson reopened, reader
and scene stepping, sidecar stopped, cold-start median 1,092.8 ms and peak RSS
628.5 MiB; refreshed screenshots are under `docs/screenshots/installed/`.
