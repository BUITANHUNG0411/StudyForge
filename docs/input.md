# Input handling

## What is a lesson (finding 4)

- One `.md` file = one lesson. Non-Markdown siblings (code, svg, png) are its assets. Supported source files are `.c`, `.h`, `.cpp`, `.hpp`, `.py`, `.sh`, `.ps1`, `.rs`, `.java`, `.js`, `.ts`, `.s`, `.asm`, `.ld`, `Makefile`/`makefile`, `.mk`, `.cfg`, `.gdb`, `.json`, `.yaml`, `.yml`, `.ini` and `.txt`, plus referenced local files of those types.
- A folder with several `.md` files = several lessons, processed in filename order, each with its own output set. A "merge into one document" mode is out of scope for v1 (possible future work).
- Lesson set and mode are recorded in `meta`.

## Asset paths (finding 5)

- Resolve image/code references relative to the `.md` file.
- Input files keep their relative folder structure; consumers must preserve it.
- Copy referenced assets into the run's asset directory and rewrite references to it.
- Absolute URLs and anchors are left alone (URLs are not fetched). Missing files become warnings in the run events and logs and a missing-image placeholder, not failures.

## Repo fetch (deferred; finding 6)

Repository fetching is not implemented; current inputs are local files/folders.
The deferred contract in `BACKLOG.md` is:

- Public repos only. `git clone --depth 1` (or tarball); accept branch/subpath in the URL.
- Private repo, bad URL, or rate limit: fail early with a clear error. No credential prompts.
- Record source URL and commit in `meta`.

## Context-size splitting (finding 7)

Every lesson is split deterministically before Stage 2; splitting is not gated
on the lesson being oversized. Top-level chapter headings (the highest heading
level below the lesson title, parsed outside fenced code) define sections.
Sections are packed in source order into parts within `[flow].split_min_chars`
and `[flow].split_max_chars` (`config.toml`); very small chapters merge with
neighbours so no part is tiny, and a chapter larger than the maximum is
recursively split at its next heading level (an indivisible heading-free block
may exceed the maximum but is still checked against the context budget). A
small lesson naturally becomes one part.

Each part is one fresh generation request through the selected CLI/model with
the same deterministic master prompt (no lesson content), the lesson title and
full outline as context, and only that part's source Markdown, mentioned code
sources and referenced assets. The per-part estimated context budget is checked
before any provider request (`context_use_fraction`). Parts run concurrently up
to `[flow].max_parallel_generate`; each has a total `stage2_part_timeout_s`
maximum (there is no idle timer because OpenCode can stream nothing until the
model finishes).

Validated part documents are concatenated in source order, block and scene IDs
are renumbered deterministically, and whole-lesson checks run after merging
(canonical headings/order/restoration, provenance, schema, diagrams/scenes,
summaries and source URLs). Failed part validation/timeout handling and retry
rules are in `docs/flow.md` and the product invariants in `AGENTS.md`.

## Encoding (finding 8)

- Detect encoding, normalize to UTF-8, emit a warning when converted. Reject binary files.

## Size and security caps (finding 9)

- Caps on per-Markdown size, total size, and file count (`max_markdown_bytes`, `max_total_bytes`, `max_file_count` in `config.toml`); reject above them with a clear message.
- Ignore symlinks and paths escaping the input root.
- Reject SVGs with external references or scripts during input loading, before any UI displays them.
- Prompt-injection defense for lesson text: see `flow.md`.


## Local loader

Select one Markdown file or a folder. Folder discovery includes nested lessons and sorts by filename, then relative path. Complete bounded discovery before the first provider call. Snapshot supported source files and referenced images. Decode UTF-8 and BOM-marked UTF-8/16/32; report other encodings explicitly. Use directory-relative file descriptors for no-follow reads on Fedora. Pillow validates JPEG/PNG decoding and configured pixel limits. For each run, the manifest maps lesson-relative image references to their staged paths beneath assets/. All lessons in a folder retain their own outputs and batch metadata. Absolute URLs and anchors are never fetched.
