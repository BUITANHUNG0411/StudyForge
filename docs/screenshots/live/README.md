# Live end-to-end runs in the installed AppImage

Three live provider runs on the built AppImage (`StudyForge_0.1.0_amd64.AppImage`
rebuilt at the task commit), driven through WebDriver and the native GTK file
picker with the real OpenCode CLI 2.5.1 and configured model
`opencode-go/deepseek-v4.1-flash` (one request per lesson, retries disabled).
The sender used the real user CLI login; app data was isolated with a temporary
`XDG_DATA_HOME` symlinking the existing OpenCode data directory.

| Lesson | Outcome | Profile | Wall / reported | Tokens in/out (reasoning) | Blocks | Scenes kept | Summaries kept | Peak RSS tree (before fix) |
|---|---|---|---|---|---|---|---|---|
| `startup` — `tests/fixtures/startup_v9_live/lesson/BAI_04_STARTUP.md` | done | coding (code fences) | 498.6 s / 497.2 s | 24,555 / 24,950 (37,968) | 188 | 1 of 7 (3 steps) | 12 kept, 0 dropped, 3 trimmed | 4325.6 MiB |
| `c-to-elf` — `tests/fixtures/c_to_elf/lesson/BAI_02_C_TO_ELF.md` | error (validation) | coding (code fences) | 463.0 s / 461.3 s | 41,200 / 38,109 (11,769) | not written | 0 of 4 | not written | 4335.1 MiB |
| `vi-gpio` — `samples/vi-gpio/lesson.md` | done | coding (code fences) | 76.5 s / 74.9 s | 11,287 / 1,470 (7,307) | 15 | 0 of 1 | 0 | 4299.6 MiB |

Per lesson details:

- **startup**: reader opened with 188 blocks (all 7 block types present),
  8/8 embedded diagrams loaded, TOC 50 headings, 138 rendered block articles,
  no non-source block missing its AI marker, no horizontal overflow. Scene
  `s5` stepped 0→1→2 with Vietnamese marker. Scene drops: index 0 and 5
  `command-like caption must be verbatim from source`; 1 and 2 `duplicate
  declared ID; relation endpoints must be active before introduction; target
  already active`; 3 `duplicate declared ID; relation endpoints must be active
  before introduction`; 6 `command-like caption must be verbatim from source;
  caption token absent from source: firmware.elf; firmware.map; firmware.bin`.
  Warnings:
  summary `b007` meta trim, `b044` and `b129` near-copy trims, `block[45]
  id='b046' language check skipped: only 1 natural-language word(s)` plus the
  scene drops above. Sidecar exited after close.
- **c-to-elf**: error card first cause `block[165] id='c_startup_ldr': code is
  not verbatim from BAI_02_C_TO_ELF.md`; second validation error `block
  titles/levels do not match any source heading`. All four scenes dropped with
  `kind is not available to the selected profile` (model emitted paired strings
  such as `tool:actor` as `kind` values) and caption/source errors; summary
  `sum1` near-copy trim and `sum8` dropped after filtering. Reader was not
  opened because no validated result was written. Sidecar exited after close.
- **vi-gpio**: 15 blocks, 1 embedded diagram loaded, 1 reference placeholder for
  the missing `assets/board-photo.png`, 7 TOC headings, markers complete, no
  horizontal overflow. One scene emitted and dropped with `caption is not plain
  text`; warning for missing `assets/board-photo.png`. Sidecar exited after
  close.

UI problems found and fixed in this task (not prompt changes):

1. The default model selection was the first alphabetically sorted cached model
   (`beeknoee/...`) instead of the configured `[backend]` adapter/model. The API
   now orders the configured adapter and model first, with a regression test.
2. Long live runs grew the WebKit process to ~4.3 GiB RSS. The cached OpenCode
   model file exposes 10,101 models; the run screen rebuilt a React Select item
   per model every 100 ms elapsed tick. The elapsed badge now owns its timer and
   the model list renders a bounded, searchable subset (200 visible + current
   selection). Offline slow-fake verification with the real models cache after
   the fix peaked at 253.2 MiB WebKit / 601.5 MiB whole app tree, stable over
   time; installed AppImage fake-flow verification passed (15 blocks / 1 scene,
   sidecar stopped, peak 630.9 MiB).

The screenshots in this directory were captured during the live runs on the
build before the model-picker filter UI was added (`*-picked.png` shows the
picker before the filter field appeared); they are kept as evidence of the runs.
