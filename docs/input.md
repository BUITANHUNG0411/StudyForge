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

## Context-size splitting (deferred; finding 7)

Current runs estimate the context budget before Stage 2 and stop if the lesson
exceeds `context_use_fraction` of the active backend's context (`config.toml`).
Automatic splitting is deferred in `BACKLOG.md`: split on heading boundaries,
use separate fresh sessions with the same master prompt, then concatenate
blocks in source order and renumber their IDs.

## Encoding (finding 8)

- Detect encoding, normalize to UTF-8, emit a warning when converted. Reject binary files.

## Size and security caps (finding 9)

- Caps on per-Markdown size, total size, and file count (`max_markdown_bytes`, `max_total_bytes`, `max_file_count` in `config.toml`); reject above them with a clear message.
- Ignore symlinks and paths escaping the input root.
- Reject SVGs with external references or scripts during input loading, before any UI displays them.
- Prompt-injection defense for lesson text: see `flow.md`.


## Local loader

Select one Markdown file or a folder. Folder discovery includes nested lessons and sorts by filename, then relative path. Complete bounded discovery before the first provider call. Snapshot supported source files and referenced images. Decode UTF-8 and BOM-marked UTF-8/16/32; report other encodings explicitly. Use directory-relative file descriptors for no-follow reads on Fedora. Pillow validates JPEG/PNG decoding and configured pixel limits. For each run, the manifest maps lesson-relative image references to their staged paths beneath assets/. All lessons in a folder retain their own outputs and batch metadata. Absolute URLs and anchors are never fetched.
