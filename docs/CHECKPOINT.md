# StudyForge checkpoint — 17 December 2026

Baseline for this takeover was clean `main` at `e8ede1e`. The owner authorized
implementation directly and Codex-only self-review. No independent review is
claimed. No development work was delegated to another provider. Claude was used
only through the application's existing runtime adapter.

## Delivered

- Mandatory Linux bubblewrap native-tool sandbox: private filesystem/network,
  only system runtime data and the render working directory mounted, minimal
  environment, disabled TeX shell escape, CPU/memory/file limits, timeout and
  process-group cleanup. Renderer uses generated filenames instead of model IDs.
- Source listings retain whitespace. Provenance is checked before publication.
  Image decoding is checked again at rendering; Inkscape fallback is supported.
  TikZ compiles twice before a captioned fallback; common libraries are loaded.
  Native diagnostics survive failure and timeout.
- Vietnamese checks normalize combining marks and require more than one token
  accent in long prose. This remains a heuristic, not semantic proof.
- `python -m desktop`: real QML shell, local file/folder pickers, typed paths,
  single local URL drop, one QThread worker, doctor, immediate copyable prompt,
  progress/errors/logs, retry, cancellation, light/dark palettes and QtPdf reader
  with navigation, zoom, responsive fit, keyboard shortcuts and external actions.
  Closing while busy is deferred until cleanup; cancel is available.
- Golden provider blocks retained in `samples/vi-gpio/blocks.golden.json`.

## Verified evidence

- `.venv/bin/python -B -m unittest discover -s tests -q`: 53 tests passed on the final implementation, including the dynamic reader-fit
  regression and real page navigation.
- `.venv/bin/python -B -m pipeline.doctor`: 19/19 passed, including authentication.
- External-cache compileall, `pip check` and `git diff --check` passed.
- Live desktop worker → doctor → provider → validation → sandboxed PDF succeeded:
  `out/vi-gpio/20261217-174622-nq2di9kt/lesson.pdf`. Both provider stages used fresh
  sessions and validation passed without fixes. Nine manifest blocks, including
  the rendered generated diagram. The deliberately missing photo is the only
  diagram placeholder. Both A4 pages were visually inspected for Vietnamese,
  code indentation, SVG, table, diagram and visible provenance marker.
- Qt offscreen runtime screenshots inspected at 1200×850 and 800×650 in light
  and dark themes. `out/desktop-reader.png` shows the final live-generated PDF;
  `out/desktop-dark-narrow.png` shows the narrow dark reader. A live-run screenshot
  exposed a dynamic-load fit race; fixed by calculating scale directly from the
  PDF page size, then reproduced dynamic loading and checked its screenshot.
- Automated desktop tests cover real QML loading, queued worker events, double
  starts, repeat runs, clipboard, preflight failure, cancellation, remote-path
  rejection, recorded-provider through real pipeline/rendering, page navigation,
  bounded scale and captured external local URLs.

## Acceptance limitations

A usable Linux desktop application is delivered. Do not equate this with every
exhaustive task-table acceptance scenario having been exercised. Native operating
system file/folder dialogs and actual OS drag/drop interactions were implemented
but not driven on a physical desktop; all Qt runtime evidence uses offscreen Qt.
Every close-stage permutation, corrupt-PDF case and converter-fallback scenario
has not received dedicated end-to-end coverage. Desktop milestone statuses remain
IMPLEMENTED while these acceptance items are open. Other platforms are unsupported.
Provider access remains required for new AI generation; no quota timers exist.
The roadmap's explicitly deferred features remain deferred.

## Run

Follow README system prerequisites, then:

```sh
python3 -m venv --system-site-packages .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pipeline.doctor
.venv/bin/python -m desktop
# CLI alternative:
.venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md
```
