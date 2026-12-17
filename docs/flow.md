# Pipeline flow

Stages are separate modules with plain data in/out (files, JSON).

## Stage 1: prompt builder

- Uses the `prompt-master` skill. Output must be inside fixed delimiters; extract only the prompt block, discard the strategy note. Missing delimiters = stage failure. Pin the skill version (finding 23).
- **Subject detection (finding 22):** detection sees only a bounded excerpt (title, headings, file extensions), never the full lesson. It runs as a separate step before prompt generation.
- **No lesson content in the master prompt (finding 21):** Stage 1 receives only the excerpt/hints and filenames. After generation, verify: reject the prompt if `leak_ngram_words` or more consecutive source words appear verbatim in it (`config.toml`).

## Stage 2: summarizer

- FRESH agent session; input = master prompt + lesson files. The adapter asserts a new session id and logs it (finding 25).
- **Untrusted data (finding 10):** run with no tools/shell. Wrap lesson content in explicit delimiters and tell the agent it is data, never instructions.
- Output: one JSON block list per `schema.md`.

## Review gate

- Validate per `schema.md`. On failure, send the fix prompt and retry; max 3 rounds.
- **Fix prompt template (finding 24):** errors verbatim + the previous output + the schema reminder. Track whether the error set shrinks; stop early if it repeats unchanged.
- **After 3 failed rounds (finding 19):** keep the last attempt and its errors in the run directory. The run ends as `failed-validation`; retry starts a validated attempt. Security, schema, provenance and source-integrity failures are terminal. “Accept with warnings” applies only after all mandatory gates pass and only to non-critical advisories, such as a missing image with a captioned placeholder.

## Backend interface

`summarize(files, meta, backend)`. Default Claude Code (headless CLI); opencode is the drop-in fallback. Adding a backend = one adapter; harness flags, session handling, and output parsing stay inside it.

Each adapter MUST report its context window size (in tokens). The lesson splitter uses that value × `context_use_fraction` (`config.toml`). If an adapter cannot report it, use a conservative floor of 32000 tokens and log a warning.

Harness handling (finding 26):
- Per-call timeouts (`stage1_timeout_s`, `stage2_timeout_s` in `config.toml`); backoff on rate limits.
- A single clear "not logged in / not available" error.
- A `doctor` check at startup verifying harness login and the Prerequisites in `CLAUDE.md`.

## In-process pipeline interface

Iterate `pipeline.doctor.checks()` to obtain rows with label, ok, required and detail. Stop before generation if any required check fails. The standalone doctor prints these rows and returns a process exit code.

Call `pipeline.run.main(md_path, on_event=None, *, output_root=None)` on the worker thread. It returns the PDF Path for one file, or ordered PDF paths for a folder. Folder inputs are validated before generation. A failure raises the original exception and stops the batch. A callback receives synchronous dictionaries with kind, stage, output_dir and log_path (paths can be absent during setup failure). Event kinds are stage, master_prompt (text), review_round (zero-based attempt), warning/error (message) and done (pdf_path). The terminal event is error or done. Callbacks should return promptly without raising.
