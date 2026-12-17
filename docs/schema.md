# Block schema

Single source of truth. Define the schema ONCE in code (e.g. JSON Schema); the review gate, prompts, and the renderer derive from it. Field names below are the contract; keep them in one file.

## Block

Ordered list. Common fields: `id` (stable, unique), `type`, `provenance`. Optional on any block: `title` (source heading for the block's section, or a short non-source supplementary title) and `level` (source Markdown heading depth 1–6; requires a title). Older recorded blocks without `level`/heading metadata remain valid: the renderer reconciles titles against the canonical Markdown outline supplied by the pipeline and restores omitted parent headings deterministically. Content is stored in flat per-type fields as listed below.

| type | extra fields |
|---|---|
| `heading` | `title` (exact source heading, provenance `source` only; no body) |
| `theory`, `note` | text (inline Markdown subset, see `render.md`) |
| `code` | `lang`, `source_file`, `text` |
| `terminal` | `shell`, `input`, `output` (string; `""` allowed when the command prints nothing, then provenance is `source` and the renderer shows "(no output)") |
| `table` | header + rows |
| `diagram` | `kind`, non-empty `caption`, see below |

## Diagram (findings 1, 2, 3)

- `kind: embedded`: requires `asset_path` and `caption`. Default.
- `kind: tikz`: requires `tikz` source; `provenance` MUST be `ai-generated`.
- Real photos (PNG/JPG) are `embedded` too, with a caption note. Reference-only (no embed, caption note) applies only when the file is missing or unusable, and is represented as `kind: reference` (caption only, no `asset_path`).
- "Usable image": file exists, decodes, and is SVG, PNG, or JPG. Anything else is unusable.
- TikZ is allowed only when the lesson describes the diagram in text and no usable image exists.

## Provenance (finding 15)

Required enum: `source` | `ai-inferred` | `ai-generated`. The renderer reads marker styling from one shared table. A test fails if any non-`source` block renders without its marker in the PDF. Canonical marker text is localized: "AI-generated, unverified" (English) / "AI-generated, chưa kiểm chứng" (Vietnamese); unverified content stays unmistakable.

## Verbatim code check (finding 16)

Every `code` block must be an exact substring (or hash match after newline normalization) of its `source_file`. Mismatch = gate failure. Terminal `input` from the source is checked the same way. Preserve a non-Linux-only source command verbatim and display “Needs verification” independently of its provenance; AI-generated terminal `output` is exempt but must be `ai-generated`.

## What "validate" checks (finding 18)

Structural:
- Valid `type`; required fields present and non-empty.
- `terminal` has both `input` and an `output` string (empty allowed when the command prints nothing).
- `provenance` is in the enum; `tikz` diagrams are `ai-generated`.
- Every `asset_path` exists; block ids unique.

Semantic:
- Verbatim code check (above).
- Source heading order is preserved in block order.
- Every source heading hierarchy may be preserved with exact `title`/`level` metadata; a `heading` block represents a parent source heading that owns no direct body content. `heading` blocks must be `source` and carry no body; unknown/out-of-order source titles fail. The deterministic pipeline source outline supplies level lookup for older blocks without mutating them.
- Output language matches the source (no translation).

## Strict JSON envelope (prompt v5)

`schema.SCHEMA_TEXT` requires one strict, literal JSON object inside the fixed
`<<<BLOCKS ... BLOCKS>>>` delimiters. JavaScript expressions, `.map()`, functions,
comments, executable code and trailing commas are explicitly prohibited. Table
rows must be nested JSON arrays of literal strings (a concise valid table block
example is included in the contract). `parse_blocks` uses strict `json.loads`
only; it never evaluates model output and rejects malformed responses at the
review gate. The captured C-to-ELF malformed response and its separate offline
recovery artifact are preserved under `tests/fixtures/c_to_elf/`.

## Model output parsing (finding 20)

- Model must return ONE JSON object inside fixed delimiters (e.g. `<<<BLOCKS` ... `BLOCKS>>>`).
- Parser extracts the first balanced region between delimiters, strips code fences and stray prose.
- Any parse failure is a gate failure and goes to the fix prompt (see `flow.md`).
