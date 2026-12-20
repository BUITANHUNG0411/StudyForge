# Live BAI_02_C_TO_ELF verification on StudyForge 0.2.0

One approved live run (1 request, retries disabled: `[flow].review_rounds = 0`,
`pipeline_requests = 1`, `ai_requests = 1`) through the locally installed
`StudyForge_0.2.0_1b5c040ad926_amd64.AppImage` (built by
`packaging/install-local.sh` at commit `1b5c040ad926938ccdee7aec29c35b5fbc7882bd`)
with the real OpenCode CLI 2.5.1 and configured model
`opencode-go/deepseek-v4.1-flash`.

The lesson was the reporter's real local file
`Bai_02_C_To_ELF/BAI_02_C_TO_ELF.md` from the external `learning-stm32` checkout
(content identical to `tests/fixtures/c_to_elf/lesson/BAI_02_C_TO_ELF.md`; the
only difference in the folder is `.gitignore`). Prompt version 20 selected the
`embedded` profile (`embedded toolchain`).

## Result

| Field | Value |
|---|---|
| Outcome | error (generation idle timeout) |
| Wall time / pipeline elapsed | 304.8 s / 304.6 s |
| Error cause | `OpenCode generation timed out: no output for 300s.` |
| Tokens | unknown (`tokens_reported: false`; no provider usage event arrived) |
| Blocks / scenes | run stopped in Stage 2 before any model output; 0 scenes kept or dropped, no validation errors |
| Sidecar after close | stopped |
| Requests | 1 (retries disabled) |

This live run used the initial 300 s idle limit and produced no CLI stdout for
300 s while the model request was active. OpenCode's `--format json` stream can
remain silent until a model step finishes, so the 300 s idle limit aborted a
generation longer than 300 s. After observing this, the default
`stage2_idle_timeout_s` in `config.toml` was raised to 1200 s with the 45-minute
maximum unchanged. No second live request was made because this task approved
only one request; the live run outcome above is recorded honestly as a timeout
failure.

## Screenshots

- `c-to-elf-picked.png` — installed app after choosing the lesson with the
  signed-in model picker showing the configured default `opencode-go/deepseek-v4.1-flash`.
- `c-to-elf-error.png` — error card showing the idle-timeout cause.

The live harness captured no generation-progress snapshots before the timeout
(error was the terminal state; `progress_snapshots` was empty). The progress
display itself is covered by the refreshed run-screen screenshots
(`docs/screenshots/run-screen/{light,dark}-running.png`: generate step running
with elapsed time and received characters), Vitest/Playwright tests, and an
offline installed-app slow-fake run showing `Call model · Running · 1.5 s ·
0 chars received` while generation was active.

## Offline installed verification

`packaging/verify_installed.py` on the 0.2.0 AppImage with a fake OpenCode CLI
passed: native picker, 15 blocks / 1 scene, reader and scene stepping, recent
lesson reopened, sidecar stopped, cold-start median 1334.2 ms, peak RSS
632.8 MiB. Refreshed installed screenshots are under
`docs/screenshots/installed/`.
