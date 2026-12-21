# Block schema

`contracts/` is the structural source of truth (JSON Schema draft 2020-12).
`blocks.v1.schema.json` accepts historical documents without `schema_version`
(as version 1) and explicit version 1. `blocks.v2.schema.json` requires
`schema_version: 2`; new output uses this envelope with `blocks` and optional
`scenes`. Unknown versions fail clearly. V1 retains historical extra-field
compatibility; v2 rejects unknown fields. When a validated v1 response is
written as v2, accepted legacy extension fields are omitted with a warning;
all known fields and mandatory semantic checks are retained. The actual
emitted v2 envelope is validated again before writing. Existing source-aware semantic checks
remain mandatory in Python. Schema references resolve only from bundled files.

`scene.v2.schema.json` defines version 2 scenes and captioned placeholders;
`scene.v1.schema.json` remains bundled for legacy validation. Scenes declare
typed entities and relations, reference illustrated block IDs, and contain
ordered introduce/highlight/change/remove actions and captions. IDs, entity
provenance and versions are mandatory; v2 scenes, relations and steps carry no
provenance field. Legacy v1 scenes are accepted and projected onto v2 with
scene/relation/step provenance ignored. See [the vocabulary mapping](scene-vocabulary.md).
Visual degradation now runs before final document validation. Invalid diagrams
and scenes become captioned placeholders with logged warnings, including visual
security failures. Input/process security failures remain fatal. Source-aware scene checks run through the same gate;
the run screen's TypeScript contract types and profile scene vocabulary maps are generated from these schemas and `profiles/*.scenes.v1.json` by `ui/scripts/generate-types.mjs`; the reader renders the block list, the interactive isometric scene viewer and captioned placeholders for rejected scenes. Prompt
v20 describes the versioned envelope and compact core-plus-profile scene vocabulary, listing profile kinds as bare names with viewer-only `kind -> parent` metadata so the model never copies a parent into `kind`.

## Block

Ordered list. Common fields: `id` (stable, unique), `type`, `provenance`. Optional on any block: `title` (source heading for the block's section, or a short non-source supplementary title) and `level` (source Markdown heading depth 1–6; requires a title). Older recorded blocks without `level`/heading metadata remain valid; Full mode validation checks their source heading order and inserts missing parent heading blocks from the canonical source outline with exact title/level, provenance `source` and a logged warning. Summary mode does not require or restore source headings and allows thematic AI headings (`provenance: "ai-generated"` or `"ai-inferred"`) that carry the localized AI marker in the reader; Full mode still rejects non-source headings and requires exact source titles. Existing metadata is left unchanged. Content is stored in flat per-type fields as listed below.

| type | extra fields |
|---|---|
| `heading` | `title` (exact source heading with provenance `source` in Full mode; thematic AI-written title with `ai-generated`/`ai-inferred` in Summary mode; no body) |
| `theory`, `note` | text (inline Markdown subset: `code`, bold/italic, `[label](url)` links, and lists kept one item per line). A `note` may set optional `role: "summary"` for the per-chapter quick summary; summary notes require provenance `ai-generated`, 3–5 bullet lines and no source-absent numbers/hex/registers/file names/code identifiers. Summaries are kept only when the top-level chapter has at least `[flow].summary_min_source_words` source words or two subsections; meta bullets about the lesson/document/figures/images are dropped, near-copy bullets (token Jaccard ≥ `[flow].summary_copy_overlap` to a source sentence) are dropped, and fewer than 3 remaining bullets drops the summary. Invalid, duplicate, meta/near-copy-trimmed-to-fewer-than-3 or low-content summaries are dropped with a warning (no retry); summary block titles must not be treated as source headings by consumers. |
| `code` | `lang`, `source_file`, `text` |
| `terminal` | `shell`, `input`, `output` (string), optional `output_state` (`known_empty` \| `unknown`, only with empty output). Split provenance: `input` is always source-verified/verbatim and block `provenance` describes the output; consumers must show the unverified marker on the generated output part only. `known_empty` means the source states the command is silent on success AND the selected profile's rules identify the command as silent-on-success (examples live in the selected subject profile and machine rules in `profiles/<profile>.rules.v1.json`), rendering "(no output)"; `unknown` means the source did not provide output, no state was supplied, or the model expects an error/warning negative test, and renders a neutral localized "run the command to see its output" line, never claiming no output and never labelled source. The validator does not guess expected-error prose in any language: it enforces the selected profile's silent-command rules, while prompt guidance tells the model to use `unknown` for expected errors and keep source error text as output. If the source gives expected error text, keep it as source output |
| `table` | header + rows |
| `diagram` | `kind`, non-empty `caption`, see below |

## Diagram (findings 1, 2, 3)

- `kind: embedded`: requires `asset_path` and `caption`. Default.
- Real photos (PNG/JPG) are `embedded` too, with a caption note. Reference-only (no embed, caption note) applies when the file is missing/unusable or a diagram is described only in text without a usable source image, and is represented as `kind: reference` (caption only, no `asset_path`).
- "Usable image": file exists, decodes, and is SVG, PNG, or JPG. Anything else is unusable.

## Provenance (finding 15)

Required enum: `source` | `ai-inferred` | `ai-generated`. Consumers must show one localized marker string per lesson language: "AI-generated, unverified" (English) / "Do AI tạo, chưa kiểm chứng" (Vietnamese); mixed-language badges are forbidden. Consumer tests must fail if any non-`source` block is displayed without its marker. Terminal provenance is split by construction: `input` is always verbatim source (validated independently of block provenance), block `provenance` describes the output, and consumers must place the marker on the output label (`Ví dụ minh họa, chưa chạy · <marker>`) rather than the terminal header, so a verbatim source command is not badged because its illustrative output is AI-generated. Empty terminal output must carry no source claim unless explicitly `known_empty`; `unknown` output is neither labelled source nor rendered as "(no output)". Unverified content stays unmistakable.

## Verbatim code check (finding 16)

Every `code` block must be an exact substring (or hash match after newline normalization) of its `source_file`. Before validation, normalization repairs a code block that differs from a source fenced block only in horizontal whitespace (spaces/tabs inside lines, trailing spaces, alignment padding) by replacing its text with the exact source text and emitting the info warning `code block <id> restored from source (whitespace)`; any token or line-structure difference still fails as `code is not verbatim`. Terminal `input` from the source is checked the same way. Missing source output is represented explicitly: `output_state: "known_empty"` only when the response marks it and the command matches the selected profile's silent-on-success rules, otherwise missing or invalid state becomes `output_state: "unknown"` with empty output and provenance `source`; never emit placeholder-only illustrative output or `<...>` template tokens. When the source has both a Linux and a Windows/MSYS/PowerShell/cmd variant, only the Linux variant is kept (deterministic sanitization drops non-Linux variants when a Linux variant exists, and raw validation flags them); a non-Linux-only source command is preserved verbatim and displays “Needs verification” independently of its provenance. AI-generated terminal `output` is exempt from verbatim matching but must carry `ai-generated` provenance and a visible marker; placeholder template lines inside AI outputs are dropped from real values by sanitization (or the output becomes `unknown` when nothing real remains).

## What "validate" checks (finding 18)

Structural:
- Valid `type`; required fields present and non-empty.
- `terminal` has both `input` and an `output` string (empty allowed when the command prints nothing).
- `provenance` is in the enum.
- Every `asset_path` exists; block ids unique.

Semantic:
- Verbatim code check (above).
- Source heading order is preserved in block order.
- Every source heading hierarchy may be preserved with exact `title`/`level` metadata; a `heading` block represents a parent source heading that owns no direct body content. `heading` blocks must be `source` and carry no body; unknown/out-of-order source titles fail. The canonical Markdown parser excludes fenced code and distinguishes duplicate occurrences. Missing ancestors are inserted before the first represented descendant in source order; existing blocks never move. IDs derive from source outline indices with deterministic collision suffixes, stable across runs and revalidation. Explicit heading blocks advance duplicate occurrences; repeated legacy section metadata may refer to the same occurrence. Invalid title/level/order fails instead of being repaired. No missing leaf content is invented.
- Output language matches the source (no translation). For Vietnamese sources the
  check measures only natural-language prose after excluding inline/fenced code,
  URLs, quoted source-verbatim material and technical tokens (paths, flags, hex,
  snake_case/CamelCase/acronym identifiers, commands), compares against the
  block's matching source span (or the lesson when no span matches), and does
  not require Vietnamese when that span itself is not predominantly Vietnamese
  prose; fewer than 8 remaining natural words warns instead of failing. A
  Vietnamese prose source span translated to English prose still fails.
- Terminal outputs reject placeholder template lines; `output_state` is only
  valid with empty output and `known_empty` requires a command in the selected
  profile's silent-on-success rules; missing state and non-matching commands are
  normalized to `unknown`. The validator does not infer expected-error prose in
  any language (accepted limitation recorded in `docs/BACKLOG.md`). Non-Linux OS
  variants are rejected when a Linux variant exists. `schema.sanitize_blocks`
  runs before validation in the pipeline/replay path and drops placeholder lines
  from AI outputs (real values kept; empty remainder becomes `unknown`), keeps
  explicit `known_empty` only for profile silent-on-success commands and
  otherwise normalizes missing or non-matching state to `unknown`, or drops
  non-Linux variants when Linux exists, without another AI request. `schema.normalize_lesson_blocks` then enforces
  summary notes deterministically (at most one per top-level `##` chapter,
  3–5 bullet lines, `ai-generated`, every number/hex/register/file/code token
  present in the source, chapter content threshold from
  `[flow].summary_min_source_words`, knowledge-only bullets after dropping meta
  and near-copy bullets at `[flow].summary_copy_overlap`; invalid, duplicate,
  filtered or low-content summaries are dropped with a warning), verifies every source URL appears in the blocks and warns while
  appending a deterministic source `Tài liệu tra cứu` table if any is missing,
  and raw validation rejects invalid summary role/provenance/bullet shape.
  `schema.lead_in_warnings` reports theory/note sentences ending in `:` or
  `ví dụ` not directly followed by their introduced code/terminal/table/list
  block (or containing multiple lead-in clauses) without rewriting prose. A
  dangling-prose phrase referring to a dropped sibling OS variant is a
  live-acceptance check because the pipeline does not rewrite prose.

## Summary mode validation

Summary mode is the default user-facing mode and uses the same strict JSON envelope and `blocks.v2` schema with mode-specific rules (`pipeline/stages.validate_response(..., mode="summary")`):

- **Allowed:** thematic AI-written headings without source-heading order/restoration; omitted source headings; near-copy wording in AI-written summary prose that states source facts (the Full-mode per-chapter `role: "summary"` note filter and near-copy trim are not applied); reorganized quick-reference tables.
- **Mandatory:** schema; provenance (summary `heading`/`theory`/`note`/`table` wording must be `ai-generated` or `ai-inferred`, never `source`; verbatim code/terminal and exact source diagram captions keep normal source rules); source-token fidelity (every technical token in summary headings/theory/notes/table cells — code-span commands/tokens, numbers, hex values, registers, symbols, file names, paths, identifiers and flags — must appear in the source); verbatim code/terminal checks; language check; diagram/scene safety and source fidelity; diagram asset existence and plain-text captions.
- **Length target:** `[summary].min_word_fraction`/`max_word_fraction` (default `0.15`–`0.20` of the lesson Markdown source word count; prompt context supplies the exact target word range). Length is a quality target: out-of-range summaries are kept with a `summary length ...` warning, and `summary_words`, `source_words`, `summary_fraction`, `target_words_min`/`max` are recorded in the validate step and `summary.json`.
- **Visuals:** at least one valid drawable scene is required when the lesson describes a process or structure (deterministic signal: embedded profile with content, numbered step headings, ≥3 ordered-list items, or ≥2 sequence cues). A response with no valid kept scene is rejected with the scene drop reasons as feedback, triggering the one approved validation retry; a lesson without such a signal may omit scenes. Individual invalid scenes still degrade to placeholders. At most `[summary].max_images` (default 2) valid embedded source diagrams are kept; extra embedded diagrams degrade to captioned reference placeholders with a warning. Validate facts record `scenes_kept`/`scenes_dropped`, `images_used`/`images_dropped`.
- **Mode recording:** `summary.json` and `meta.json` (`run_mode`) record `mode` (`summary`/`full`); the Full master prompt text remains byte-identical to v20, while `PROMPT_VERSION` is `21` and Summary uses its own master prompt layers (`summary_rules`, `profile`, `summary_profile`, `contract`, `scene_vocabulary`).

## Split parts and failed-part placeholders

Every lesson is split into ordered parts validated through the shared gate in
part mode (`part_mode=True`): invalid visuals and summaries degrade exactly as
in a whole run, while heading restoration, source-URL completion and lead-in/
language advisories wait for the merged whole-lesson gate. Parts are merged in
source order, the whole-lesson gate completes heading restoration and
source-reference normalization, and then block and scene IDs are renumbered
deterministically by final order (`b1..bN`, `s1..sM`); the merged document must
pass the full schema, heading, order and provenance checks. A part that still fails validation or times out
after its one retry becomes a `note` block with `provenance: "ai-generated"`,
the failed section heading as `title`, and localized section-not-generated text
containing the first cause; the API result lists it in `failed_parts` with its
`block_id`. The reader marks these blocks distinctly and offers re-running only
the failed parts.

## Strict JSON envelope (prompt v21; Full contract bytes unchanged from v20)

`schema.SCHEMA_TEXT` requires one strict, literal JSON object inside the fixed
`<<<BLOCKS ... BLOCKS>>>` delimiters. JavaScript expressions, `.map()`, functions,
comments, executable code and trailing commas are explicitly prohibited. Table
rows must be nested JSON arrays of literal strings (a concise valid table block
example is included in the contract). Prompt v8 removes the editorial prose
budget/step-template rules and adds the per-chapter summary-note contract,
one-item-per-line lists, Markdown link/source-URL preservation and lead-in
adjacency, alongside the placeholder prohibition, negative-test output-state
rule and Linux-only mixed-OS tie-break contract; prompt v9 adds the
knowledge-only summary bullet rule (no meta statements about the lesson,
figures/images or attached/missing assets). Strict JSON parsing is unchanged. `parse_blocks` uses strict `json.loads` only; it never evaluates
model output and rejects malformed responses at the review gate. The captured
C-to-ELF malformed response, its separate offline recovery artifact
(`tests/fixtures/c_to_elf/`) and the captured prompt-v7 live response
(`tests/fixtures/c_to_elf_v7_live/`) are preserved under committed fixtures.

## Model output parsing (finding 20)

- Model must return ONE JSON object inside fixed delimiters (e.g. `<<<BLOCKS` ... `BLOCKS>>>`).
- Parser extracts the first balanced region between delimiters, strips code fences and stray prose.
- Any parse failure is a gate failure and goes to the fix prompt (see `flow.md`).

## Visual rejection and placeholders

Visual degradation runs before heading restoration so rejected visual metadata
cannot suppress source ancestor insertion. The shared gate drops the entire rejected payload and inserts a localized
captioned placeholder with `ai-generated` provenance. Scene placeholders use
`kind: "placeholder"`, `schema_version: 2`, an ID, caption, provenance and only
valid surviving block references. Diagram placeholders use `kind: "reference"`.
IDs use original occurrence positions and deterministic collision suffixes,
independent of run directory or timestamps. Repeated runs and revalidation
produce identical IDs. The raw artifact preserves rejected evidence; warnings
do not echo rejected scene content. Scene schema failures log every schema error with its `scenes[index]` path, with rejected values and unexpected property keys scrubbed. Before schema validation, a missing constant discriminator field is filled with an info warning per fill (`kind: "scene"`, and `schema_version: 2` when not ambiguous legacy provenance); nothing else is repaired and any other error still drops the scene. Malformed JSON/envelopes remain fatal.

## Golden update for heading restoration

`samples/vi-gpio/blocks.golden.json` adds `schema_version: 2` for the writer's
new envelope and one source heading (`sf-heading-0`, level 1):
“Bài 1: Điều khiển LED bằng GPIO”. It was an omitted ancestor of the existing
sections. Existing blocks, IDs, prose and code are unchanged; no scene was
invented for this fixture. Historical raw responses remain untouched.

## Scene v2 semantics

Each scene has `schema_version`, `id`, `kind: "scene"`, `caption`, `block_ids`,
declared `entities`/`relations`, and ordered `steps`. Entities have `id`, `kind`,
source-exact `label`, optional source-exact string `value`, and provenance.
Relations have `id`, `kind`, `from`/`to` entity IDs and optional label. Every
step has a caption and ordered actions. Only entities carry provenance; scenes,
relations and steps carry none and are treated as `ai-inferred` by consumers.
Legacy v1 scenes that include scene/relation/step provenance are accepted and
projected onto v2 with those fields ignored.

Actions use `action` and `target`. Introduce activates a declared target;
highlight, change and remove require an active target. Relations require active
endpoints; remove incident relations before removing an entity. Change requires
`label` and/or `value`; relations have no value. No action changes kinds or
endpoints. Removed declarations can be introduced again. Duplicate declaration
IDs, unknown vocabulary, unknown illustrated block IDs and dangling references
are rejected. Referenced blocks are checked after normalization.

Entity labels and values, and label/value changes to entities, must be literal
source substrings with token boundaries (NFC and newline normalization only),
never computed expressions. Commands placed in labels/values are matched in
full. Every technical token anywhere in a scene (number, hex value, register,
file name, command, code identifier) must appear in the source. Relation labels
are optional, including changed relation labels; ordinary words in captions and
relation labels need not appear in the source, while technical tokens inside
them must appear in the source. Captions must be plain text: they carry no
provenance and are treated as `ai-inferred` with the AI marker.
Diagram captions keep block provenance: only an exact source sentence may use
provenance `source`; a caption that restates or combines source prose is
`ai-inferred`; new wording requires `ai-generated`.
A caption is command-like only when it contains a command word from the selected profile's command list; standalone punctuation such as a minus sign in a maths expression `b² - 4ac` is never a flag. Command-like captions must match in full. Technical tokens cannot match a prefix of a different register,
filename, decimal or hex value. Plain-text checks reject markup even if it
appears in the lesson; source-grounded double-underscore technical identifiers
are accepted in code context while Markdown emphasis stays rejected. Source
filenames are matched only as data, never opened or executed from scene fields.
SVG-only text is not a textual source.

Only entity labels/values carry provenance: copied from source they can be
`source`, otherwise `ai-inferred` or `ai-generated` with the marker. Relations,
steps and the scene as a whole are always treated as `ai-inferred` and marked
by viewers; the run screen, lesson reader and isometric scene viewer render them.

Limits come exclusively from `[scene]` in `config.toml`: entities, relations,
steps, actions, scenes per lesson, label/value/caption lengths. Excess scenes
become placeholders; placeholders do not count as drawable scenes. The shape
schema has no duplicated runtime limit constants. Unknown fields—including
coordinates, sizes, colours, styles and markup payloads—are rejected.

These mechanical checks establish traceability and consistent state transitions;
they cannot prove that every inferred relationship is a faithful interpretation.
Live teaching-quality review remains separate from offline contract acceptance.

Scene core and profile vocabularies use the versioned contracts in `contracts/scene-vocabulary.v1.schema.json`; the embedded map is `profiles/embedded.scenes.v1.json` (files/tools/processes plus memory regions, registers, devices, signals, sections and symbols), the coding map is `profiles/coding.scenes.v1.json` (general programming files/tools/processes) and the general map is `profiles/general.scenes.v1.json` (core kinds only). See `docs/scene-vocabulary.md`.
