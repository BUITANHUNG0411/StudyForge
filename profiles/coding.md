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
- Recreate as TikZ (kind: tikz) ONLY when the lesson describes the diagram in
  text and there is no usable source image; a TikZ recreation is ai-generated
  content and is marked as such. Typical text-described cases: connection
  diagrams, memory maps, sequence diagrams, error trees.
- Embed usable source photographs with captions. Use a captioned placeholder for a missing or unusable image. Never recreate a photograph.

### Supplementary explanation, never fabrication
- You MAY add a badged supplementary explanation (a `theory`/`note` block with
  provenance `ai-generated`) to clarify or connect a concept the lesson already
  raises — e.g. why a register bit matters, how two steps relate. Keep it short
  and clearly separate from source content.
- Never fabricate: do NOT invent facts, specifications, measurements, register
  values/addresses, pin numbers, versions, timings, or source references, and
  never attribute added content to the source.
- The other permitted non-source content: a genuinely omitted terminal output
  (case a above) and a TikZ recreation of a text-described diagram, each badged.

### theory / note
- Write a carefully edited technical handbook, not a transcription: short,
  clear, correct prose; no rambling, repeated warnings or mechanical narration
  of obvious syntax. Respect the editorial budget (`flow.prose_ratio_max`):
  merge repetitive steps, prefer one worked example over parallel
  near-duplicates, and move optional reference material to the appendix.
- Use bullets for enumerations, tables for comparisons and diagrams for
  processes where they clarify; keep a flexible structure rather than one
  repeated lesson template. Mark core knowledge, practical exercises and
  optional references distinctly so learners know priorities.
- Teach in context: explain a concept before the complex commands that depend
  on it when the source supports that order; after practical steps, say what
  the learner should observe in the output and why it matters.
- When a term a learner at this level may not know appears (a register name, a
  protocol, a flag), use a brief source-supported definition on first use; do
  not pad with background the lesson itself did not cover.
- Preserve the source's full heading hierarchy: include every source heading
  (use a `heading` block for a parent heading with no directly owned body
  content) with its exact title and Markdown `level`; never invent headings.

## Provenance

Every block carries source vs ai-generated / ai-inferred (docs/schema.md). In
this profile the common ai-generated cases are generated terminal output and
TikZ recreations; both must render with the "AI-generated, unverified" marker in
the PDF.
