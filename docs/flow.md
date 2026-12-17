# Pipeline flow

Stages are separate modules with plain data in/out (files, JSON).

## Stage 1: deterministic prompt assembly (no AI)

- `stages.master_prompt(universal, profile)` composes the master prompt in code from fixed layers — teaching framing, editorial guidance, core content rules (`CLAUDE.md`), the selected subject profile, and the output contract (`schema.SCHEMA_TEXT`) — each included exactly once. There is **no AI call and no planner** here; the prompt is versioned (`stages.PROMPT_VERSION = "9"`). Prompt v8 keeps lab lessons nearly complete: teach clearly, no redundant repetition, no syntax narration, preserve facts, commands, outputs, code, tables, warnings, exercises and references. It drops the hard prose-ratio budget and rigid step template; it adds per-chapter `Tóm tắt nhanh` summary notes (`role: "summary"`, `ai-generated`, 3–5 bullets, source-only tokens), real one-item-per-line lists, Markdown link/source-URL preservation, and lead-in adjacency (a theory/note sentence ending in `:` or `ví dụ` must be followed directly by the introduced block). Prompt v9 adds that summary bullets state knowledge only (no meta statements about the lesson/document, figures/images or attached/missing assets). It keeps the terminal output-state distinction (`known_empty` for silent-on-success commands in success context vs `unknown` when source omitted output or a negative test expects failure), bans placeholder-only illustrative output and `<...>` template tokens, and enforces the Linux-only mixed-OS tie-break with consistent surrounding prose. Prompt changes are not verified teaching quality until a separately authorized live generation is reviewed.
- **Subject detection (finding 22):** the profile is selected deterministically (coding is the only defined profile today).
- **No lesson content in the master prompt (finding 21):** the assembled prompt is instructions only. `leak_check` still runs as an assertion: reject it if `leak_ngram_words` or more consecutive source words appear verbatim (`config.toml`).

## Stage 2: summarizer

- FRESH OpenCode session; input = master prompt + lesson files (lesson JSON appended once, after the contract). Each `opencode run` is a new archived session; the adapter returns a per-run id and logs it (finding 25).
- **Untrusted data (finding 10):** run with no tools/shell. The adapter pins an agent with every tool disabled and denies all permissions; lesson content is wrapped in explicit delimiters and labelled data, never instructions.
- Output: one JSON block list per `schema.md`. The renderer reconciles source titles against the deterministic Markdown heading tree (`stages.source_outline`), restoring genuinely omitted parent headings and emitting body/TOC/bookmarks from that canonical outline without another AI request.

## Review gate

- Validate per `schema.md` deterministically. **One generation request by default (`flow.review_rounds = 0`): no automatic live-provider retries.** Before validation, `schema.sanitize_blocks` deterministically drops placeholder template lines from AI terminal outputs (keeping real values; empty remainder becomes `output_state: "unknown"` with provenance `source`), normalizes empty output to `known_empty` only for silent-on-success commands whose surrounding source/block prose does not expect an error/warning (negative tests become `unknown`) or `unknown`, and drops non-Linux OS variants when a Linux variant exists; raw validator checks still reject leftovers if a caller bypasses sanitization. `schema.normalize_lesson_blocks` then drops invalid/duplicate summary notes with warnings (at most one per top-level chapter, 3–5 bullets, `ai-generated`, source-token fidelity, chapter content threshold `[flow].summary_min_source_words` or two subsections, dropping meta and near-copy bullets at `[flow].summary_copy_overlap` and dropping summaries with fewer than three useful bullets), warns and appends a deterministic `Tài liệu tra cứu` table when any source URL is missing from the blocks, and `schema.lead_in_warnings` logs dangling/double `:`/`ví dụ` lead-in advisories; all warnings are logged and persisted in `summary.json` without a retry.
- Validation rejects placeholder template lines, non-silent or failure-context `known_empty`, non-Linux variants when a Linux variant exists, and missing markers; unknown output is never rendered as "(no output)". Source-prose references to a dropped OS variant are flagged by the PDF audit as a live-acceptance check (the renderer does not rewrite prose); the audit also flags a "(no output)" panel immediately followed by prose expecting an error/undefined reference/overflow.
- **Optional correction (finding 24):** when a user explicitly sets `review_rounds > 0`, a fix prompt (errors verbatim + previous output) is sent; stop early if the error set repeats unchanged.
- **On failure (finding 19):** keep the last attempt and its errors in the run directory; the run ends as `failed-validation`. Security, schema, provenance and source-integrity failures are terminal. “Accept with warnings” applies only after all mandatory gates pass and only to non-critical advisories, such as a missing image with a captioned placeholder.

## Backend interface

One AI runtime: the OpenCode adapter (`backends/opencode.py`), `run(prompt, *, model, tools="", timeout, log)`. It runs exactly the configured model (`config.toml` `[backend].model`) and **never falls back** to Claude or another model. `tools` is accepted for interface compatibility but the adapter is always tool-free. The adapter passes a deterministic `--title`, pins `small_model`/title utility to the configured model in its sandbox config, and extracts event-reported provider usage (actual model/provider, tokens, cost, elapsed time); auxiliary provider request counts are `None`/unknown when not observable. Harness flags, session handling, and output parsing stay inside the adapter; `request_count()` exposes live-request usage.

Each adapter MUST report its context window size (in tokens). The lesson splitter uses that value × `context_use_fraction` (`config.toml`). If an adapter cannot report it, use a conservative floor of 32000 tokens and log a warning.

Harness handling (finding 26):
- Per-call timeout (`stage2_timeout_s` in `config.toml`); Stage 1 is deterministic and has no timeout.
- A single clear "not logged in / not available" error that exposes no account diagnostics.
- A `doctor` check at startup verifying `opencode` is installed and authenticated, a model is configured, and the Prerequisites in `CLAUDE.md`.

## In-process pipeline interface

Iterate `pipeline.doctor.checks()` to obtain rows with label, ok, required and detail. Stop before generation if any required check fails. The standalone doctor prints these rows and returns a process exit code.

Call `pipeline.run.main(md_path, on_event=None, *, output_root=None)` on the worker thread. It returns the PDF Path for one file, or ordered PDF paths for a folder. Folder inputs are validated before generation. A failure raises the original exception and stops the batch. A callback receives synchronous dictionaries with kind, stage, output_dir and log_path (paths can be absent during setup failure). Event kinds are stage, master_prompt (text), review_round (zero-based attempt), warning/error (message) and done (pdf_path). Error events also include concrete `validation_errors` and partial `summary` metadata; `summary.json` is written for failed and cancelled runs as well as successful ones. The terminal event is error or done. Callbacks should return promptly without raising.
