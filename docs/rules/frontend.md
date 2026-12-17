# Desktop acceptance

Use docs/ui.md for the layout and threading contract. Run doctor and pipeline work off the GUI thread. Deliver ordered Qt signals to GUI-owned objects. Guard starts until cleanup finishes. Define close-while-busy behavior and test its bounded completion with a live event loop.

Use shared typography, color and spacing tokens across a compact resizable shell. Give the PDF the main reading area. Check light and dark themes, legible contrast, visible keyboard focus, logical tab order, accessible names and usable controls at narrow and wide sizes. Never rely on color alone for run status.

Show a useful empty state before input, clear stale content on a new run, and distinguish working, success, input error, doctor failure, generation failure and PDF load failure. Show first cause, log and available output paths. Keep the prompt selectable and copyable. Use native local path handling and QtPdf for reading.

For each visible feature launch the application, drive its controls with Qt tests, capture relevant runtime states, inspect clipping, alignment, scaling, resizing and keyboard use, then repair and recapture defects. Record display platform, screenshots and what was inspected. Headless tests and live desktop checks have separate evidence.
