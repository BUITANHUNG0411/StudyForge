# StudyForge

StudyForge turns a local Markdown lesson into a printable PDF in the lesson's language. The application includes a PySide6/QML desktop PDF reader and a Python command-line pipeline.

## Run from a checkout

1. Install Python 3.11+ and a TeX distribution providing XeLaTeX, latexmk, fontspec, polyglossia with Vietnamese, TikZ, geometry, preview, tabularx, graphicx, xcolor and fvextra. On Fedora these are available through the distribution package manager. Install Pillow for PNG/JPEG decoding (Fedora package `python3-pillow`). Install fontconfig and static Noto Serif and Noto Sans Mono fonts, or their configured DejaVu fallbacks.
2. Install librsvg's `rsvg-convert` for SVG lessons. Inkscape is also supported. Install bubblewrap (`bwrap`) and util-linux (`prlimit`) for the mandatory Linux rendering sandbox.
3. Install and authenticate Claude Code. Configure the Claude skill at `~/.claude/skills/prompt-master/SKILL.md`. StudyForge invokes the local CLI and requires its provider access. It has no direct paid API integration.
4. Install PySide6 with QtQml and QtPdf for the preflight check (for example, use a compatible system PySide6 package or `python3 -m pip install PySide6` in an activated virtual environment). Run from the repository root with that interpreter.

```sh
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m pipeline.doctor
python3 -m desktop
# Or run without the desktop:
python3 -m pipeline.run samples/vi-gpio/lesson.md
```

Pass a local Markdown file or folder in place of the sample. Folder runs process Markdown lessons in filename order with a separate output for each. UTF-8 and BOM-marked Unicode inputs are supported. Launch with `python3 -m desktop`. Choose a file or folder, then Run. The prompt and progress appear during processing; the result opens inline with page, zoom, fit and external-open controls. Cancel stops active generation or rendering; wait for cleanup before closing.

## Current behavior

- Stage 1 uses the coding profile, universal rules and lesson hints to request an instruction prompt. It checks the prompt for consecutive source words. Stage 2 sends the lesson text and image inventory to a fresh Claude CLI session with tools disabled.
- The pipeline parses ordered theory, code, terminal, diagram, table and note blocks. Failed validation can trigger up to three correction rounds. Code and terminal text are checked against the Markdown. Code matching preserves complete lines and whitespace, allowing newline normalization.
- Markdown can contain fenced code, terminal examples and relative image references. The intended image formats are SVG, PNG and JPEG. The sample exercises SVG, a missing photo and a generated TikZ diagram. Sibling source files and linked local code are included. Referenced local images are staged per lesson. Subject selection and additional providers are pending.
- The LaTeX renderer builds from the blocks, using XeLaTeX through latexmk and fvextra for code. Find the PDF, master prompt, blocks, manifest, summary and build logs under `out/<lesson-directory>/<timestamp>/` after success.
- The live Vietnamese GPIO sample has completed through the desktop worker and produced a visually inspected two-page PDF with real XeLaTeX. The QThread worker, signals and QtPdf reader are implemented. Native dialog and OS drop interactions still need physical-desktop acceptance. See [the development graph](TASKS.md).

## Troubleshooting and limitations

Start with doctor. It checks Claude authentication, executable presence, fonts, a trial compile, Qt imports and the skill file. Use Claude Code's login check if generation fails after doctor succeeds. When a preferred font cannot be embedded, check for the static fallback families in config.toml.

For missing images, inspect paths relative to the lesson. The sample deliberately references a missing board photo and produces a captioned placeholder. For rejected blocks, inspect the run's attempt files and last_errors.txt. For TeX failures, inspect logs/latexmk.log if written. Large lessons that exceed the estimated context budget stop before Stage 2.

Use trusted local material for this prototype. Generated TeX and native converters run in a mandatory bubblewrap sandbox with resource limits and no network or home-directory access. The supported backend and profile today are Claude Code and coding. Planned capabilities include OpenCode, public GitHub input, subject detection and profiles, lesson splitting, run history, caching, attribution, PDF typography improvements, verified diagrams and packaging. See [open decisions and gaps](docs/BACKLOG.md).

## Pipeline integration and tests

Iterate `pipeline.doctor.checks()` to preflight in-process. Pass an optional callback to `pipeline.run.main(path, on_event)` to receive ordered stage, prompt, round, warning and terminal events. On success it returns a PDF path for a file or an ordered list of PDF paths for a folder. Run the deterministic suite with `python3 -m unittest discover -s tests -v`. See [pipeline events](docs/flow.md).


## Desktop verification

Run `QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v` for
Qt event-loop, pipeline and real native-renderer regression checks. The native
checks require the same TeX and sandbox packages as the application. The current
sandbox targets Linux; other platforms are not supported yet. A close request
while busy is deferred until cancellation or completion cleans up the worker.
Vietnamese language checks normalize combining marks and reject low Vietnamese
character density; this is a conservative validation heuristic, not a proof of
semantic language fidelity.
