# Decisions

## UI: PySide6 + QML desktop app, Plan A

The UI is a local single-user PySide6 + QML desktop app that runs the pipeline in-process on a `QThread` and displays the generated PDF in-app (QtPdf). The PDF is the primary reading deliverable. Retain structured blocks, prompts, logs and manifests for reproducibility and debugging; there is no HTML/web renderer. This supersedes the earlier FastAPI + vanilla JS + `/status` polling choice (and the `dvisvgm` TikZ->SVG web path). Details: `ui.md`.

## Automation vs human review (finding 39)

The pipeline is fully automated. AI-generated content (terminal output, TikZ, inferred text) carries a clear "AI-generated, unverified" marker. Human verification is an OPTIONAL post-run step, never a blocking stage.

## Samples and golden output (finding 36)

`samples/` holds: a tiny coding lesson, a Vietnamese lesson, and a lesson with images. Check in the golden `blocks.json` for each; "verify by running a sample" uses these.

## Caching (finding 37)

Cache `blocks.json` keyed by a hash of (input files, profile, master prompt, backend). Re-runs with an unchanged key skip Stages 1-4 to save harness quota.

## Source attribution (finding 38)

Record source URL and commit in `meta`, and show them in the PDF footer. Fetched repos keep their own licenses; the output is a derived summary.

## Chrome-string localization (finding 40)

Fixed UI/PDF strings (e.g. "AI-generated, unverified", labels) live in one strings file. Vietnamese output carries fully localized Vietnamese provenance labels (`Do AI tạo, chưa kiểm chứng`). Lesson content is never translated.
