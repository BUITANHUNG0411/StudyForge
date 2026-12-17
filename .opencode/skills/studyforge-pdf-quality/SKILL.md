---
name: studyforge-pdf-quality
description: Use before accepting or reviewing any StudyForge lesson PDF, or after changing the runtime prompt, validation, renderer, or PDF design rules. Runs deterministic PDF auditing, recorded-fixture replay, native-vision page review, and targeted regression checks; requires explicit user authorization before any live AI generation.
---

# StudyForge PDF quality

Authoritative rules live in `docs/rules/pdf-design.md`, `docs/render.md`,
`docs/schema.md`, `CLAUDE.md` and `config.toml`; do not copy them here.
This skill is the repeatable verification workflow and acceptance gate.

## Workflow

1. **Baseline and scope.** Record Git status/branch/HEAD. Read `AGENTS.md`,
   `CLAUDE.md`, `TASKS.md`, `docs/CHECKPOINT.md`, `docs/BACKLOG.md`,
   `docs/rules/pdf-design.md`, `docs/render.md`, `docs/schema.md` and
   `profiles/coding.md`. Identify the exact evidence PDF (`meta.json`,
   `manifest.latex.json`, blocks/prompt provenance, page count, size).
2. **Deterministic audit.** Run
   `.venv/bin/python .opencode/skills/studyforge-pdf-quality/scripts/pdf_audit.py <pdf> --blocks <blocks.json> --source <lesson.md>`
   and save both before/after JSON reports. A non-zero exit is a failure.
   The script checks bookmarks/outline/hierarchy/destinations, localization
   markers, `--` ligatures, identifier splits, placeholder-only outputs,
   replacement glyphs, embedded fonts and WinAnsi Vietnamese mappings,
   orphan headings, dangling lead-ins, literal Markdown links / missing source
   URLs, rendered summary boxes, collapsed lists, rendered terminal/code
   contrast on every page including continuation pages, and report-only prose
   length ratio (`length` never fails).
3. **Recorded-fixture replay.** Replay `tests/fixtures/c_to_elf_v7_live/attempt0.raw.txt`
   (prompt-v7 live capture) or `tests/fixtures/c_to_elf/attempt0.recovered.raw.txt`
   (v4 recovery) through normalize/sanitize → validate → canonical outline → real
   renderer into a new `out/replay-c-to-elf-vN/` directory. Never overwrite
   historical `out/` evidence and never use a live provider for replay.
4. **Native-vision review.** Render every page to PNG at readable resolution,
   build a contact sheet and view representative full-resolution pages with
   native image input: cover, TOC, first terminal, terminal continuation,
   long table, each diagram, former orphan-heading pages, and appendix.
   Contact sheets alone are not acceptance evidence. Limit corrections to
   three focused rounds; fix, re-render, re-audit and re-inspect after each round.
5. **Targeted regression tests.** Add a regression for every fixed defect,
   run the focused modules, then the full offline suite once. Also run
   `compileall`, `pipeline.doctor`, and `qmllint` when desktop/QML changed.
   Use actual TeX/font/sandbox/Qt packages; mocked providers only.
6. **Record facts.** Update `docs/CHECKPOINT.md`, `docs/BACKLOG.md`, `TASKS.md`,
   and `README.md`/contract docs when behavior changes. Separate verified facts,
   recommendations and untested assumptions; never report an unrun check as passed.
7. **Commit one focused change** with a concise imperative subject and report the hash.

## Acceptance gate

See [references/checklist.md](references/checklist.md) for the full checklist
and explicit release acceptance criteria. The minimum gate before claiming a
renderer/validation fix is complete:

- audit failures reduced to documented gaps only; no new warnings/overfull boxes,
  missing glyphs, unembedded fonts, orphan headings, ligature corruption,
  mid-token identifier splits, literal Markdown links, missing source URLs,
  collapsed lists or orphan output labels;
- recorded-fixture replay passes manifest/block parity, byte-identical `.txt`
  artifacts, canonical bookmarks/TOC links, localized markers, visible
  reference URLs, summary-box/list/link behavior and native-vision review;
- focused and full offline tests pass with fresh output;
- any remaining live-generation quality gap is stated explicitly, with the exact
  authorized command prepared but not executed.

## AI-usage protection

- One pipeline generation request by default (`[flow].review_rounds = 0`); no
  automatic retries, fallback model, nested AI sessions or hidden calls.
- Never run a live provider generation, even for length/prompt-quality
  acceptance, without explicit user authorization. Recorded fixtures and
  deterministic checks are the default.
- Do not edit globally installed skills or source lesson assets; project work
  creates only the project-scoped skill and its scripts/references.

## References

- [references/checklist.md](references/checklist.md): consolidated checklist,
  audit commands and release acceptance criteria.
- [references/defects.md](references/defects.md): historical V1–V4, D1–D17 and
  prompt-v8 Direction A defect catalogue with the regression test guarding each.
- `scripts/pdf_audit.py`: deterministic CLI audit (JSON report, non-zero on failure).
