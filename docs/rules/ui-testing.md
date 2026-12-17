# UI testing

How the desktop UI is verified offline. Live desktop checks keep separate evidence (see `workflow.md`).

## Offline, no provider

- UI tests never call a live AI provider. Drive generation with recorded fixtures or a mock controller; the one real-PDF path uses a recorded block list through the real renderer.
- Run headless with `QT_QPA_PLATFORM=offscreen` (software Qt Quick backend where needed). Tests must pass without a display, without network and without secrets.
- Lint QML (`qmllint`) and keep tests independent of wall-clock timing: advance simulated progress deterministically, do not `sleep`.

## What to cover

- For each visible feature, drive its control with a Qt test and assert the resulting state: import (path/picker/drop), Run/Cancel, lifecycle state transitions, prompt inspector toggle, history selection, PDF load and page/zoom/fit, settings, theme switch.
- Assert the failure paths: input error, doctor failure, generation/validation failure with first cause and log path, PDF load failure, and that a new Run clears stale content. Assert no second provider request is issued automatically.
- Assert the non-blocking contract: the GUI thread stays responsive during a run; events arrive ordered with exactly one terminal outcome.

## Screenshot evidence

- Capture representative screenshots in both light and dark themes for each major surface, from the offscreen app, and store them under a fixed location outside `out/`.
- Inspect captures for clipping, alignment, contrast, scaling and spacing defects; fix and recapture. Record the display platform, theme, window size and what was inspected. Headless screenshots are evidence of layout, not of live-desktop behavior.

## Performance checks

- Watch startup time and idle memory; a regression in either is a defect. Verify large-document PDF scroll/zoom stays smooth and that refit on resize does not stutter. Record the numbers alongside the evidence.
