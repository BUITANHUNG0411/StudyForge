# Trust boundaries

Lesson files, model output, CLI output and anything the UI sends are untrusted. Test every rejection with small inert fixtures and controlled fake executables.

## Lesson input

- Bound discovery and reads by the caps in `config.toml`. Reject oversize or binary inputs before any provider work. Ignore symlinks and paths that escape the lesson root. Resolve relative assets against their owning Markdown. Never fetch a URL found in lesson data.
- Validate file types and image usability. Reject SVG containing scripts, event handlers, `foreignObject` or external references at load time, and keep the rejection visible in the run log.

## Prompt and model output

- Assemble the master prompt deterministically in `pipeline/stages.py` with no AI call, and check it against every supplied source for lesson-content leakage using `[flow].leak_ngram_words`. Lesson text, filenames, previous answers and validation feedback stay in data positions.
- Run generation in a fresh session with tools and shell disabled, for every adapter and every attempt.
- Type-check decoded model output before using any field. Enforce schema, provenance, exact source matching, IDs and ordering at one shared gate for every caller.
- A model string may name a file, asset or URL only after the shared gate has matched it to a known source value: an existing lesson file for `source_file`, an existing lesson asset for `asset_path`, or a URL present in the lesson for a Markdown link. Code then uses the matched source value, never the raw model string. Model strings are never commands, CSS values, HTML or SVG markup.
- Model text reaches the UI only as text, or through the viewer’s escaped renderer for the inline Markdown subset in `docs/schema.md`. Link targets from the source are handled in three ways: `http(s)` URLs open in the system browser; an in-lesson anchor (`#...`) that matches a source heading becomes navigation to that heading inside the viewer; every other target (relative paths, unmatched anchors, other schemes) displays as plain text.
- Stop the run on a security failure, or on a schema, source-integrity or provenance failure in the block list. Preserve the rejected attempt and its reasons. Any retry revalidates from scratch.
- A scene (or diagram) that fails those same checks is not displayed: it is dropped with a logged warning and a captioned placeholder, as `scene.md` requires, and the run continues. Dropping is the only allowed outcome; a failed scene is never repaired or shown.

## CLI execution

- Run only executables known to an adapter, resolved once at detection, with a fixed argument list. Never use a shell, string-built commands or arguments taken from the UI or model output.
- Give child processes a minimal environment. Keep each CLI’s own login and credentials inside that CLI; StudyForge never reads, stores or logs them.
- Kill the whole process tree on cancel, timeout or app exit.

## Local API

- Bind to `127.0.0.1` only, on a port chosen at launch. Require the per-launch random token on every request. No wildcard CORS; allow only the viewer’s own origin.
- In the packaged app, accept lesson paths only from the native file picker or drag-and-drop handled by the shell. During development the viewer runs in a browser, where the `platform` module’s fallback may send a typed local path; the API accepts that only when started from source with an explicit development flag, never in a packaged build. Every path then goes through the input rules above. The API never serves files outside the run directories it created.
- Never put secrets, tokens or full local paths in logs shown in the UI.

## Desktop shell and viewer

- Tauri: strict CSP with no remote origins, no inline scripts and no `eval`. Grant only the capabilities the app needs. The frontend gets no shell, process or unrestricted filesystem access; only the shell launches the sidecar.
- The viewer loads no remote resources at runtime: fonts, icons and libraries are bundled.
- Lesson SVGs are sanitized again before display and shown as images, never inlined into the DOM. Scenes are drawn only from the viewer’s own components; nothing from a lesson or model output becomes markup.
- Every non-source block, scene element and scene step shows its AI marker. A test must fail if one is displayed without it.
