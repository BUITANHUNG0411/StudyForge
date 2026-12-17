# StudyForge PDF quality checklist

Authoritative contracts: `docs/rules/pdf-design.md`, `docs/render.md`,
`docs/schema.md`, `CLAUDE.md`, `config.toml`. This checklist is the review index,
not a replacement for those files.

## Deterministic structure

- [ ] Canonical source outline drives body headings, TOC and bookmarks from one plan:
      source order, depth, parent, duplicate titles distinct, destination pages valid.
- [ ] TOC is localized; every bookmark destination page is reachable by an internal
      link; external links are trusted http/https only.
- [ ] No invented or dropped headings; genuine omitted parents restored deterministically.
- [ ] Orphan protection keeps headings with their following block; no heading is the
      last body line on a page (audit `orphan_headings`).

## Typography, pagination and colour

- [ ] Palette and font families come from `config.toml`; no arbitrary hardcoded colours/fonts.
- [ ] Body/heading/code/terminal/table roles are readable; one consistent font family
      per table (header and body match), clear hierarchy, no collision or clipping.
- [ ] Cover is balanced from actual metadata only; running header/footer present on body;
      page numbering cover unnumbered, contents roman, body arabic.
- [ ] Consistent spacing after terminal/code panels; short tables stay together,
      long tables repeat headers; no overfull hbox or clipped cell text.
- [ ] Input/output labels keep at least two following lines (`\Needspace{3\baselineskip}`);
      no label sits alone at a page bottom (audit `orphan_output_labels`).
- [ ] Terminal/code continuation pages keep panel background and readable foreground
      colour on every line, plus localized `(tiếp theo)`/`(continued)` labels.
- [ ] Contrast on rendered terminal/code regions, including continuation pages,
      meets WCAG AA (>= 4.5:1) for command, output and code text.

## Code, terminal and provenance

- [ ] `.txt` code artifacts remain byte-identical to validated blocks; whitespace and
      non-verbatim formatting are not mutated; long content breaks safely.
- [ ] Terminal input is verbatim source. Output state is truthful: `known_empty`
      (silent-on-success allowlist: mkdir, cp, gcc -E/-S/-c, ld, objcopy, success
      context only — never negative tests expecting an error/warning) shows
      "(no output)"; `unknown` (source omitted output or expected-failure test) shows
      a neutral "Chạy lệnh để xem đầu ra"/"Run the command to see its output" line
      and no output label. Audit `no_output_claims` reports 0 false "(no output)"
      panels outside the allowlist and `no_output_error_context` reports 0 panels
      followed by prose expecting an error/undefined reference/overflow; placeholder
      template lines never render inside AI outputs (real values kept; empty remainder
      becomes `unknown`).
- [ ] Mixed-OS source with a Linux variant keeps only Linux; a non-Linux-only variant
      stays verbatim and is visibly marked `Cần kiểm chứng`/`Needs verification`.
      Audit `dangling_os_prose` flags prose referring to a dropped sibling variant
      (e.g. "Hai đường dẫn trên"); renderer never rewrites prose, so this is a
      live-acceptance check.
- [ ] Split terminal provenance: input is source-verified; the unverified marker is on
      the generated output part only (illustrative label + marker), not the header.
- [ ] One fully localized marker string per lesson language from `LABELS`:
      vi `Do AI tạo, chưa kiểm chứng`; en `AI-generated, unverified`. No mixed-language badge.
- [ ] Every non-source block renders its localized marker; manifest parity matches blocks.

## Tables, diagrams and escaping

- [ ] All non-verbatim text (prose, tables, captions, headings, TOC, bookmarks) escapes
      TeX specials and breaks `--`/`---`/quote ligatures so `--gc-sections` survives.
- [ ] Identifier breaks at `_`, `.` or `/` occur only inside narrow table cells; never
      in running prose, headings, captions or inline code in prose; never mid-token,
      never between two underscores and never before a file extension. Column widths
      reserve room for the longest allowed segment (no clipping/overfull). Audit
      `prose_identifier_splits` reports no prose split.
- [ ] Diagram source assets remain untouched; render copies use semantic palette tokens;
      captions stay with figures; failed diagrams degrade to captioned placeholders.
- [ ] SVG diagram text extraction: current rsvg-convert output embeds non-Latin
      Vietnamese glyphs in CID Identity-H subsets with ToUnicode and Latin-1 glyphs in
      WinAnsi subsets with ToUnicode. Audit verifies fonts are embedded, WinAnsi subsets
      carry no Vietnamese glyphs outside Latin-1, and diagram strings extract via
      `pdftotext`; document this limitation instead of modifying source assets.

## Vietnamese localization and length

- [ ] Lesson language is preserved (never translated); chrome labels and provenance
      marker are localized to Vietnamese for `vi` lessons.
- [ ] Editorial budget: output prose words / source prose words per top-level section
      is within `[flow].prose_ratio_max` (config default `0.60`; the reviewed V4 fixture
      is `0.93`, so `0.60` requires substantial condensation while preserving facts/code/
      tables/warnings). Prompt v7 states the target, merging repetitive steps, preferring
      one worked example, the practical-step what/command/observe/why pattern, one
      "Hay nhầm" note and one "Đạt:" checklist per chapter, and moving reference detail
      to the appendix.
- [ ] Live length/prompt-quality acceptance remains pending until an explicitly
      authorized live generation; offline replay of captured pre-v7 blocks is expected
      to keep failing the length threshold and must be reported as such.

## Verification and release acceptance criteria

- [ ] Before/after `scripts/pdf_audit.py` JSON reports saved (old evidence in a new
      file, new replay in its own directory), with known non-blocking gap documented.
- [ ] Recorded-fixture replay rendered to a new `out/replay-c-to-elf-v7/` directory:
      no live request; 0 LaTeX errors/overfull/missing glyphs; manifest/block parity;
      byte-identical code artifacts; canonical outline/bookmarks; localized marker count
      meets non-source block count; 0 placeholder template lines; 0 false "(no output)"
      panels outside the silent-on-success allowlist; 0 "(no output)" panels followed by
      error-expecting prose; 0 orphan output labels; 0 prose identifier splits;
      0 non-Linux variants when Linux exists; no orphan headings; diagram text
      extractable. Known offline gaps remain explicit (length ratio on captured
      pre-v7 blocks; dangling OS prose phrase flagged by audit for live check).
- [ ] Native-vision review completed on contact sheet plus representative full-resolution
      pages (cover, TOC, first terminal, terminal continuation, long table, each diagram,
      former orphan-heading equivalents, appendix), within max three correction rounds.
- [ ] Targeted regressions for every confirmed defect pass; full offline suite passes;
      `compileall` passes; `pipeline.doctor` passes (20/20); `qmllint` clean when QML
      touched. Release requires explicit decision on any remaining advisory or live gap.
- [ ] `docs/CHECKPOINT.md`, `docs/BACKLOG.md`, `TASKS.md` and `README.md` updated; Pixel
      Engineer mascot recorded in `docs/BACKLOG.md` only as a future item; one concise
      commit recorded with hash. No live provider request performed without authorization.
