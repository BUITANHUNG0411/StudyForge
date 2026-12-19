# Coding profile

Subject profile for coding / technical lessons. Stage 1 selects this profile and
combines it with the universal rules (CLAUDE.md) into the master prompt. It does
NOT repeat the universal rules; it only adds coding-specific handling.

## When Stage 1 picks this profile

Signals in the lesson (title, headings, file extensions, a bounded excerpt):
- code fences (c, cpp, python, sh, bash, powershell, gdb, ...);
- shell/CLI commands or terminal transcripts;
- hardware register / address / pinout / bitfield tables;
- source files beside the markdown (.c, .h, .py, ...).

If the signals are weak, Stage 1 reports low confidence and falls back to the
generic profile instead of forcing coding rules. (#11)

## Block rules

Every rule below is conditional: apply it only when that content is present. A
coding lesson with no terminal transcript, or no diagrams, is still valid. (#11)

### code
- Verbatim: never rewrite, reformat, shorten, or "fix" code or commands.
- Label each block with its language or shell.
- Verbatim is enforced mechanically, not on trust: each code block must be a
  substring or hash match of a source file; a mismatch is a validation failure.
  (see docs/schema.md, #16)

### terminal
- Each block keeps BOTH input (the command) and output. Group a command, its
  output, and the explanation of what to observe and why into one coherent
  practical step instead of mechanically fragmenting every command.
- Mixed-OS tie-break (#12): if a Linux variant exists, emit only the Linux
  variant; never keep a parallel Windows/MSYS/PowerShell/cmd variant, and keep
  the surrounding explanation consistent (do not refer to a dropped variant as
  if it were present). If only a non-Linux variant exists, keep it as-is, mark
  it needs-verification, and do NOT invent a Linux translation.
- Missing output (#13): never fabricate a result; distinguish the two cases:
  - (a) Output known empty: the source states the command is silent on success
    (e.g. `mkdir`, `cp`, `gcc -E/-S/-c`, `ld`, `objcopy`) and the surrounding
    context expects success (not a negative test expecting an error/warning).
    Use `"output": ""`, `"output_state": "known_empty"`, provenance source; the
    renderer shows "(no output)".
  - (b) Output not provided by the source or a negative test expected to fail
    (e.g. linker missing object or overflow exercise): use `"output": ""`,
    `"output_state": "unknown"`, provenance source (or keep the source's given
    error text as source output). The renderer shows a neutral "run the command
    to see its output" line and never claims "no output". Never
    emit placeholder-only illustrative output or `<...>` template tokens such as
    `<kích thước>` or `<ngày giờ>`. Only when the source itself describes a
    genuinely needed concrete result may you provide a clearly illustrative
    non-placeholder output with provenance = ai-generated and the unverified
    marker; never invent versions, absolute paths, timings, device IDs or other
    exact values. The command itself produces no stdout by nature is case (a);
    do not fabricate output or describe the effect as output.

### table
- Keep reference/lookup tables whole: register/address maps, pinouts, bitfields,
  command references. (#17)
- Never summarize or drop cells in a reference table; a half table is worse than
  none for this kind of lesson.

### diagram
- Default: embed the lesson's existing SVG/image file (kind: embedded, with
  asset_path).
- Use kind: reference with a caption (a captioned placeholder) for a missing or
  unusable image or for a text-described visual that cannot be expressed with
  the scene vocabulary.
- Embed usable source photographs with captions. Use a captioned placeholder for a missing or unusable image. Never recreate a photograph.
- For captions, only an exact source sentence may be `source`; a caption that
  restates or combines source prose is `ai-inferred`; new wording is
  `ai-generated`.

### Supplementary explanation, never fabrication
- You MAY add a badged supplementary explanation (a `theory`/`note` block with
  provenance `ai-generated`) to clarify or connect a concept the lesson already
  raises — e.g. why a register bit matters, how two steps relate. Keep it short
  and clearly separate from source content.
- Never fabricate: do NOT invent facts, specifications, measurements, register
  values/addresses, pin numbers, versions, timings, or source references, and
  never attribute added content to the source.
- The other permitted non-source content: a genuinely omitted terminal output
  (case a above), badged as unverified.

### theory / note
- Keep lab-style lessons nearly complete: teach clearly, no redundant
  repetition, no mechanical narration of obvious syntax; preserve source facts,
  commands, outputs, code, tables, warnings, exercises and references.
- Use real Markdown lists one item per line (`- ` bullets, `1. ` / `1) `
  numbered items); never collapse list items into one paragraph. Use tables for
  comparisons and diagrams for processes where they clarify; keep source
  structure rather than one repeated lesson template.
- For each qualifying top-level chapter (each `##` source heading, excluding the
  `#` title) that meets the summary thresholds stated in the editorial guidance,
  emit exactly one summary note at the start of the chapter immediately after
  its heading: `type: "note"`, `role: "summary"`, provenance `ai-generated`,
  3–5 short bullet lines synthesising the chapter in your own words instead of
  echoing source sentences (skip shorter chapters; near-copy bullets are
  dropped); every number, hex value, register, file name and code identifier
  must already appear in the source lesson. Bullets state knowledge only—never
  meta statements about the lesson/document, figures/images, attached or
  missing assets, or illustration availability.
- Preserve Markdown links `[text](url)`; relative lesson/repo paths stay plain
  text, external http(s) URLs become hyperlinks; every source URL must appear in
  the output. A sentence ending with `:` or `ví dụ` must be immediately followed
  by the code/terminal/table/list block it introduces.
- Preserve the source's full heading hierarchy: include every source heading
  (use a `heading` block for a parent heading with no directly owned body
  content) with its exact title and Markdown `level`; never invent headings.

## Provenance

Every block carries source vs ai-generated / ai-inferred (docs/schema.md). In
this profile the common ai-generated cases are chapter summary notes, generated
terminal output; all render with the unverified marker in
future consumers.
