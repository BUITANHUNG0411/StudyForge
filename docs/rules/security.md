# Trust boundaries

Lesson files, model output, CLI output and anything the UI sends are untrusted. Test every rejection with small inert fixtures and controlled fake executables.

## Lesson input

- Bound discovery and reads by the caps in `config.toml`. Reject oversize or binary inputs before any provider work. Ignore symlinks and paths that escape the lesson root. Resolve relative assets against their owning Markdown. Never fetch a URL found in lesson data.
- Validate file types and image usability. Reject SVG containing scripts, event handlers, `foreignObject` or external references at load time, and keep the rejection visible in the run log.

## Prompt and model output

- Assemble the master prompt deterministically in `pipeline/stages.py` with no AI call, and check it against every supplied source for lesson-content leakage using `[flow].leak_ngram_words`. Lesson text, filenames, previous answers and validation feedback stay in data positions.
- Run generation in a fresh session with tools and shell disabled, for every adapter and every attempt.
- Type-check decoded model output before using any field. Enforce schema, provenance, exact source matching, IDs and ordering at one shared gate for every caller. In Summary mode keep schema, provenance (AI-written summary wording is `ai-generated`/`ai-inferred`, headings included), source-token fidelity (every command, address, number, hex value, register, symbol, file name and code token must appear in the source), verbatim code/terminal, image-limit and scene-safety checks, while omitting source-heading restoration/order and near-copy wording penalties; omitted source headings are allowed and thematic AI headings must carry the AI marker. Full mode keeps source headings mandatory and its prompt/validator behavior byte-identical for the same inputs.
- A model string may name a file, asset or URL only after the shared gate has matched it to a known source value: an existing lesson file for `source_file`, an existing lesson asset for `asset_path`, or a URL present in the lesson for a Markdown link. Code then uses the matched source value, never the raw model string. Model strings are never commands, CSS values, HTML or SVG markup.
- Model text reaches the UI only as text, or through the viewer’s escaped renderer for the inline Markdown subset in `docs/schema.md`. Link targets from the source are handled in three ways: `http(s)` URLs open in the system browser; an in-lesson anchor (`#...`) that matches a source heading becomes navigation to that heading inside the viewer; every other target (relative paths, unmatched anchors, other schemes) displays as plain text.
- Stop the run on security failures of the input or process: rejected input, prompt leakage, or a generation session that is not tool-free and shell-free. Schema, source-integrity and provenance failures are mandatory gate checks: a part that fails validation is retried only once with the validator errors as feedback; if it still fails, that part becomes a clearly marked placeholder (heading and first cause) and the run completes with errors while other parts are kept. The whole merged lesson must still pass the mandatory whole-lesson gate. Preserve every rejected attempt and its reasons; any retry or explicitly requested correction round must revalidate before acceptance. Timeouts are retried once per part; cancellation and security/process failures are never turned into placeholders.
- Required visual-failure policy: a scene or diagram failing any check, including a security check on that visual, must be dropped with a logged warning and a captioned placeholder, and the run continues; the failed visual is never repaired or displayed. Summary mode additionally requires at least one valid scene when the lesson describes a process or structure: a summary response with none is rejected for its one approved retry with the drop reasons as feedback (never a lesson security/process failure and never a hard failure when scenes are not expected). The failed-visual exception does not permit rejected input or an unsafe generation process to continue. The shared gate isolates invalid diagrams and invalid scenes, writes safe captioned placeholders, and logs warnings. Input SVG rejection still happens before this exception. See `docs/flow.md`. Scene source fidelity, provenance, lifecycle and limits are checked through this same gate.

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
- Every non-source block and every scene shows its AI marker (once per scene, covering its non-source elements and steps). A test must fail if one is displayed without it.
