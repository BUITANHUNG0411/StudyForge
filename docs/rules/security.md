# Trust boundaries

Apply these checks to all pipeline runs, including fixes and retries. Test rejection using small inert fixtures and controlled subprocesses.

- Bound discovery and reads by the caps in config.toml. Reject oversize/binary inputs before provider work. Ignore symlinks and root escapes at discovery and use. Resolve relative assets against their owning Markdown. Never fetch a URL in lesson data.
- Validate file types and image usability. Reject SVG containing scripts or external references during input loading. Keep rejection observable. Sanitizing such SVG for rendering requires a separate approved decision.
- Assemble the Stage 1 master prompt deterministically from fixed layers in `pipeline/stages.py`, without an AI call, and check it against every supplied source for lesson-content leakage using `[flow].leak_ngram_words` in `config.toml`. Keep lesson text, filenames, manifests, previous answers and validation feedback in data positions. Verify fresh Stage 2 sessions with tools and shell disabled on every attempt.
- Type-check decoded model output before accessing fields or rendering. Enforce provenance, exact source matching, IDs, ordering and schema at the same gate for every caller. Never use model strings as trusted filenames, paths or executable commands.
- Escape text centrally. Admit only validated diagrams. A temporary working directory alone provides no confinement. Use a captioned fallback for unusable diagrams after safe handling.
- Lesson SVGs must be rejected or sanitized before any UI displays them.
- Invoke fixed executable argument lists. Scope provider authentication to its adapter, minimize child environments, exclude secrets from logs and UI, and terminate descendant processes on timeout or shutdown. Keep retained lesson artifacts local.
- Stop on security, schema, source integrity or provenance failure. Preserve the rejected attempt and reasons. Retry must revalidate. Allow acceptance only for non-critical advisory warnings after every mandatory gate passes.
