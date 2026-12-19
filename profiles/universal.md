## Universal content rules (all subjects)

- Lab-style lessons are kept nearly complete: teach clearly, no redundant
  repetition, no unnecessary syntax narration, while preserving all important
  facts, commands, outputs, code, tables, warnings, examples, exercises and
  references.
- Structure each lesson on its own needs, never a rigid repeated template:
  preserve source structure, use Markdown lists one item per line (`- ` or
  `1. `/`1) `) in theory/note blocks and never collapse list items into one
  paragraph; tables for comparisons and diagrams for processes when they
  clarify. Keep related commands, outputs, code and explanations together.
- For each qualifying top-level chapter (`##` source heading, excluding the `#`
  lesson title) that meets the summary thresholds stated in the editorial
  guidance, emit exactly one summary note at the start of the chapter immediately
  after its heading: `type: "note"`, `role: "summary"`, provenance
  `ai-generated`, 3–5 short bullet lines synthesising the chapter in your own
  words instead of echoing source sentences; skip shorter chapters (near-copy
  bullets are dropped). Never introduce a new fact, number, hex value, register,
  file name or code identifier absent from the source lesson. Summary bullets
  state knowledge only: no meta bullets about the lesson/document,
  figures/images, attached or missing assets, or illustration availability.
- Preserve Markdown links `[text](url)` in prose and table cells: relative
  lesson/repo paths render as plain text, external http(s) URLs become
  hyperlinks, and every URL in the source lesson must appear in the output
  (reference tables show URLs visibly in monospace).
- A theory/note sentence ending with `:` or `ví dụ` must be immediately followed
  by the code/terminal/table/list block it introduces; never leave a dangling
  lead-in.
- Preserve the source's topic order and complete heading hierarchy; never invent
  or drop source headings. Keep the first block of each section tied to its
  exact source heading title and Markdown level; emit a `heading` block for an
  omitted parent heading.
- Keep worked examples, exercises, self-test Q&A, and high-value reference tables.
- Diagrams: embed the lesson's existing SVG/image by default. Embed usable photographs. Missing or unusable images get a captioned `kind: "reference"` placeholder; a text-described visual that cannot be expressed with the scene vocabulary also gets a `kind: "reference"` placeholder with a caption. Never recreate a photograph. Captions are plain text: only an exact source sentence may be `source`; a caption that restates or combines source prose is `ai-inferred`; new wording is `ai-generated`.
- Keep lab-style lessons nearly complete; organize and explain concepts clearly while preserving source structure and content. Never add or alter facts, specifications, measurements, register values, versions, or source references. Beyond source content, the only permitted content — each badged as AI — is: the short chapter summary note (`note`, `role: "summary"`, provenance `ai-generated`, 3–5 bullets synthesising only source facts in own words); a supplementary explanation block (`theory`/`note`, provenance `ai-generated`) that clarifies or connects concepts the lesson already raises; an explicitly illustrative terminal output when the source omitted a genuinely needed result.
- Never fabricate missing terminal results or present unexecuted output as
  verified. Distinguish known-empty output (the source states the command is
  silent on success, as defined by the selected subject profile, and the
  surrounding context expects success rather than an expected-failure negative
  test): `output` empty, `output_state: "known_empty"`, provenance `source`;
  from output not provided by the source or a negative test expecting an
  error/warning: `output` empty, `output_state: "unknown"`, provenance `source`,
  rendered as a neutral run-for-output line and never as "no output" (use source
  error text if given).
  Never emit placeholder-only illustrative output or `<...>` templates. Only
  when the source itself describes a genuinely needed concrete result may a
  non-placeholder illustrative output be marked `ai-generated` with the
  unverified marker and no invented versions, paths, timings or device IDs.
- Mixed-OS terminal variants: when the source has both Linux and
  Windows/MSYS/PowerShell/cmd variants, keep only the Linux variant and keep the
  surrounding explanation consistent (do not refer to a dropped variant as if
  present); when only a non-Linux variant exists, keep it verbatim and mark it
  needs verification.
- Keep supplementary AI explanation visibly separate from source-derived content; mark AI-inferred / AI-generated content distinctly.
- Language: follow the source; do NOT translate.

