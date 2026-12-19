# Decisions

## Headless backend and planned UI

The repository contains a headless Python backend whose final output is the validated `blocks.json`. Retain structured blocks, prompts, logs and source metadata for reproducibility and debugging. A React + shadcn/ui web UI, packaged as a desktop app, is planned for a later task; no UI or local API is implemented here.

## Automation vs human review (finding 39)

The pipeline is fully automated. AI-generated content (terminal output, TikZ, inferred text) carries a clear "AI-generated, unverified" marker. Human verification is an OPTIONAL post-run step, never a blocking stage.

## Samples and golden output (finding 36)

`samples/` holds: a tiny coding lesson, a Vietnamese lesson, and a lesson with images. Check in the golden `blocks.json` for each; "verify by running a sample" uses these.

## Caching (finding 37)

Cache `blocks.json` keyed by a hash of (input files, profile, master prompt, backend). Re-runs with an unchanged key skip Stages 1-4 to save harness quota.

## Source attribution (finding 38)

Record source URL and commit in `meta`, for consumers to display. Fetched repos keep their own licenses; the output is a derived summary.

## Chrome-string localization (finding 40)

Future consumers should keep fixed UI strings (e.g. "AI-generated, unverified", labels) in one strings file. Vietnamese output carries fully localized Vietnamese provenance labels (`Do AI tạo, chưa kiểm chứng`). Lesson content is never translated.
