# CLAUDE.md

Entry point and laws for coding agents in this repo. Detail lives in companion docs (read on demand). Code, comments, and docs are in English; lesson summary content follows the source language.

## Purpose

Local tool that turns study lessons (Markdown + optional code + SVG/PNG, from a public GitHub repo link or drag-dropped files) into a full PDF rendered from LaTeX (portable, printable), plus a local PySide6/QML desktop app that runs the pipeline and displays that PDF in-app. Everything renders from ONE structured source of truth (the block list); the PDF renderer is its only consumer and the app displays that PDF. No separate block or HTML renderer.

Subject-agnostic: coding is the first supported subject; others (math, science, ...) arrive as pluggable profiles.

## Prerequisites

Required local installs (not optional):

- TeX distribution with `xelatex`, `latexmk`, TikZ/PGF (+ `pgfplots` for math), `fontspec`, and `fvextra` (used for all code blocks).
- Fonts: Noto (Serif/Sans) for text, Noto/DejaVu mono for code, DejaVu as fallback; `doctor` must fail clearly if no Vietnamese-capable text font or mono font is installed. Names in `config.toml`.
- SVG->PDF converter for the LaTeX path: `rsvg-convert` or Inkscape.
- PySide6 (including QtPdf) for the desktop app.

**Engine locked to `xelatex` (via `latexmk`)**: lessons may be Vietnamese or other non-ASCII scripts, which `pdflatex` does not handle reliably. Never switch to `pdflatex`.

"No paid API" concerns the AI backend only; it does not remove these local dependencies.

## Core invariants

- The **block list is the single source of truth.** Renderers read it only, never raw lesson files or model free text.
- **No paid API.** Only local harnesses (Claude Code default, opencode fallback).
- **Fully automated, no manual copy-paste.** All AI-generated content (terminal output, TikZ, inferred text) carries a clear "AI-generated, unverified" marker. Human verification is an OPTIONAL post-run step, never a blocking stage.
- **Pluggable backend and profiles.** Adding either must not touch other code.
- Do not translate lessons; follow each source Markdown's language.
- **Lesson content is UNTRUSTED data.** Stage 2 runs with no tools/shell; lesson content is wrapped in delimiters and the agent is told it is data.
- **Provenance is a REQUIRED field.** A non-source block that renders without its marker must fail a test.
- **Code blocks are checked mechanically** against the source (hash/substring); reject on mismatch.
- **The master prompt never contains lesson content**; verify it, don't trust it.
- **A failed diagram/TikZ degrades to a captioned placeholder** and must never fail the whole PDF.

## Pipeline (summary)

1. Input: public GitHub repo or dropped files (md, code, svg, png).
2. Stage 1 prompt builder: `prompt-master` skill detects subject, selects profile, emits a master prompt (universal rules + profile, instructions only).
3. Stage 2 summarizer: FRESH agent session gets master prompt + lesson files, returns ordered blocks.
4. Review gate: validate against schema; fix prompt and retry, max 3 rounds.
5. Render blocks -> LaTeX -> PDF; the desktop app displays the PDF.

Details: `docs/flow.md`, `docs/input.md`.

## Block format (summary)

Ordered list of blocks: `theory | code | terminal | diagram | table | note`, each with content and a required `provenance` (`source` | `ai-inferred` | `ai-generated`). `code`/`terminal` carry a language/shell label; `terminal` holds both input and output. A `diagram` has `kind`: `embedded` (with `asset_path`, the default) or `tikz` (implies `ai-generated`); embed usable source images, including photographs. Missing or unusable images get captioned placeholders. Full schema: `docs/schema.md`.

## Universal content rules (all subjects)

- Theory: short, clear, correct. No rambling, no duplicated warnings.
- Preserve the source's topic order.
- Keep worked examples, exercises, self-test Q&A, and high-value reference tables.
- Diagrams: embed the lesson's existing SVG/image by default. Recreate as TikZ ONLY when the lesson describes it in text and no usable source image exists; a TikZ recreation is AI-generated and must be marked. Embed usable photographs. Represent missing or unusable images with a captioned placeholder. Never recreate a photograph.
- Condense and restructure only. Never add facts, notes, or explanations that are not in the lesson. The only permitted non-source content is a genuinely omitted terminal output and a TikZ recreation of a text-described diagram, each badged.
- Mark AI-inferred / AI-generated content distinctly from source-derived content.
- Language: follow the source; do NOT translate.

## Subject profiles

One self-contained file per subject in `profiles/`; Stage 1 picks exactly one per lesson. Adding a subject = adding a profile, nothing else changes.

- `profiles/coding.md`: defined (verbatim code, source OS variant selection, register tables).
- Math, science, etc.: not defined yet; add `profiles/<subject>.md` in the same shape as `coding.md`.

## UI

Local PySide6 + QML desktop app (no web server). Panel 1: master prompt. Panel 2: live progress, then the PDF inline. The pipeline runs in-process on a worker thread; the UI updates only via Qt signals. Python throughout. See `docs/ui.md`.

## Companion docs

- `docs/schema.md`: block schema, provenance enum, verbatim-code check, what validation checks, JSON output parsing.
- `docs/input.md`: what a "lesson" is, asset-path resolution, repo fetch, splitting, encoding, size/security caps.
- `docs/flow.md`: stage detail, backend interface, review gate and failure policy, subject detection, fix prompt, harness handling, injection defense.
- `docs/render.md`: LaTeX/PDF rendering: completeness check, output layout, fonts, fvextra code blocks, escaping, SVG/TikZ conversion, build logs.
- `docs/ui.md`: PySide6 + QML desktop app: threading rule, input, layout, flow.
- `config.toml`: single source for all tunable numbers (size caps, timeouts, thresholds) and font names; docs reference it, never hardcode.
- `docs/decisions.md`: samples/golden outputs, caching, attribution, automation-vs-review, UI strings.
- `profiles/coding.md`: coding subject rules.

## Conventions

- Stages are separate modules with plain data in/out (files, JSON), testable without a harness.
- Prefer the smallest change that works; no abstractions beyond the backend and profile seams.
- Verify changes by running the pipeline on a sample lesson (`samples/`), not just unit tests.

## Assumptions

- Repo was empty at setup; language/tooling undecided. Suggested layout: `profiles/`, `backends/`, `pipeline/`, `render/`, `ui/`, `samples/`, `docs/`.
- `prompt-master` is assumed installed as a Claude Code skill.
