# UI testing

How the desktop UI is verified offline. Live desktop checks keep separate evidence (see `workflow.md`).

## Offline, no provider

- UI tests never call a live AI provider. Drive generation with recorded fixtures or a mock controller; the one real-PDF path uses a recorded block list through the real renderer.
- Run headless with `QT_QPA_PLATFORM=offscreen` (software Qt Quick backend where needed). Tests must pass without a display, without network and without secrets.
- Lint QML (`qmllint`) and keep tests independent of wall-clock timing: advance simulated progress deterministically, do not `sleep`.

## What to cover

- For each visible feature, drive its control with a Qt test and assert the resulting state: import (path/picker/drop), Run/Cancel, lifecycle state transitions, prompt inspector toggle, history selection, PDF load and page/zoom/fit, settings, theme switch.
- For resizable panels, perform actual mouse press/move/release drags on the
  visible `SplitView` handle items (not property writes) and assert the panel
  width/height changed, minimum sizes hold, collapse/reopen restores sizes,
  layout values persist across a fresh QML engine/window, reset restores
  defaults, and the reader keeps its current page across resizes.
- Assert the failure paths: input error, doctor failure, generation/validation failure with first cause and log path, PDF load failure, and that a new Run clears stale content. Assert no second provider request is issued automatically.
- Assert the non-blocking contract: the GUI thread stays responsive during a run; events arrive ordered with exactly one terminal outcome.

## Screenshot evidence

- Before visual implementation, verify the installed OpenCode model metadata reports image input (`modalities.input` includes `image`/`attachment`) and the CLI documents local file attachment (`opencode run --file/-f`), without issuing a live provider request. Then confirm the current model actually receives image inputs through the installed environment before claiming native-vision inspection.
- After every meaningful visual change: generate the real PDF from captured lesson data (no live provider), render every PDF page to PNG, and capture relevant offscreen Qt/QML screenshots for desktop changes (light, dark, narrow, wide, outline, resized panels, splitters after real drags). Store visual evidence under a fixed location outside `out/` and preserve before/after images.
- Directly inspect the actual images with the current model's native vision capabilities: use contact sheets for overall consistency across all pages and full-resolution images for detailed page review. Do not claim visual inspection unless the images were received and analyzed.
- Inspect typography, colours, heading hierarchy, spacing, tables, code, terminal presentation, diagrams, pagination, cover, running headers, clipping, alignment, contrast and scaling; fix the implementation, rerender/recapture and visually verify. Use at most three focused correction rounds per visual phase and report remaining defects honestly. Unit tests and zero compiler warnings do not establish visual quality. Record the display platform, theme, window size and what was inspected. Headless screenshots prove layout, not live-desktop behavior.

## Performance checks

- Watch startup time and idle memory; a regression in either is a defect. Verify large-document PDF scroll/zoom stays smooth and that refit on resize does not stutter. Record the numbers alongside the evidence.
