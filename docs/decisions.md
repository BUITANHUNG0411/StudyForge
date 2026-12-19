# Decisions

## Headless backend and planned UI

The repository contains a headless Python backend whose final output is the validated `blocks.json`. Retain structured blocks, prompts, logs and source metadata for reproducibility and debugging.

## Desktop direction (19 December 2026)

- **Shell:** Tauri on Linux, with a React + TypeScript viewer. The viewer stays independent of the shell so Electron remains a fallback if WebKitGTK proves too limited.
- **Visual form:** lessons become step-by-step isometric (2.5D) scenes drawn with SVG and CSS transforms. No WebGL or true 3D for now, because WebKitGTK’s WebGL support on Linux is unreliable.
- **Scene split:** the AI describes steps, entities and relations from a fixed vocabulary; the viewer lays them out and draws them deterministically. See `docs/rules/scene.md`.
- **CLIs:** users pick any detected, supported CLI and model; each CLI is an adapter. Still one generation request and no automatic fallback.
- **Backend link:** a local Python HTTP API on 127.0.0.1 with a per-launch token, launched as a sidecar by the shell, so the same viewer also runs in a browser during development.
- **Workflow:** tasks are tiered (T0–T2); only T2 needs plan approval and an independent review. See `docs/rules/workflow.md`.

## Automation vs human review (finding 39)

The pipeline is fully automated. AI-generated content (terminal output, inferred text) carries a clear "AI-generated, unverified" marker. Human verification is an OPTIONAL post-run step, never a blocking stage.

## Samples and golden output (finding 36)

`samples/` holds: a tiny coding lesson, a Vietnamese lesson, and a lesson with images. Check in the golden `blocks.json` for each; "verify by running a sample" uses these.

## Caching (finding 37)

Caching is deferred (see `BACKLOG.md`). A future cache can key validated `blocks.json` by a hash of input files, profile, master prompt and backend, avoiding repeated provider requests for unchanged inputs.

## Source attribution (finding 38)

When deferred repository fetching is implemented, record source URL and commit in `meta` for consumers to display and retain source licenses. Current local inputs retain source paths and hashes; the output is a derived summary.

## Chrome-string localization (finding 40)

Future consumers should keep fixed UI strings (e.g. "AI-generated, unverified", labels) in one strings file. Vietnamese output carries fully localized Vietnamese provenance labels (`Do AI tạo, chưa kiểm chứng`). Lesson content is never translated.

## WebKitGTK scene rendering spike (accepted)

- **Decision:** Proceed with Tauri v2 + React/TypeScript and SVG/CSS-transform scenes for the step-by-step isometric viewer on Linux; do not switch to Electron for this scene approach. Accepted from the proposed spike decision, citing `spikes/webkitgtk/REPORT.md`.
- **Evidence:** `spikes/webkitgtk/REPORT.md` and `spikes/webkitgtk/results/measurements.json` (three fresh runs per engine on the reference ThinkPad X13 Gen 6, Fedora 45, KDE Wayland): after the layout and visual-language redesign, Tauri v2 on WebKitGTK 2.54.3 stepped all three recorded scenes with 17 ms median and 18 ms p95 frame intervals, 1–3 frames over the 25.5 ms idle threshold per 239–241-frame run, 105 ms median in-page first render (292–304 ms cold launch to first render), and ~455 MiB median peak RSS (original spike: 17–18 ms p95, 92 ms first render, ~429 MiB); the system WebKitGTK comparison matched median frame pacing (17 ms, p95 17–19 ms) and no Wayland or Vietnamese glyph failures appeared. Playwright's bundled WebKit could not launch on Fedora 45 and was replaced by system WebKitGTK via `WebKitWebDriver` with maintainer approval.
- **Constraints/caveats:** keep animation to `transform` and `opacity` with simple SVG components and bounded scene layout, bundle a Vietnamese-capable font instead of relying on system fonts, and run WebKit integration tests via a Fedora-compatible path (system WebKitGTK/WebDriver or a supported OS/container) rather than Playwright's bundled Linux WebKit. The spike is throwaway evidence, not production UI.
- **Review/status:** independent T2 review PASS on exact spike commit `2fc0d5d90b5781e89f32848b172cefe8792d0ef7`; accepted by the maintainer on the evidence in `spikes/webkitgtk/REPORT.md`.
