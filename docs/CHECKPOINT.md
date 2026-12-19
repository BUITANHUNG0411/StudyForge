# StudyForge checkpoint

## Current state

- Headless backend writes version 2 `blocks.json`; version 1 remains readable. Prompt v17 and scene contract v2 remain in place with deterministic validation, placeholder degradation and recorded offline fixtures. Backend full suite is 170 offline tests.
- Local API exists in `api/` over `pipeline/`: HTTP/SSE endpoints (`/health`, `/adapters`, `/runs`, cancel, events, result) validated against `contracts/api.v1.schema.json`; 127.0.0.1-only, bearer token on data requests (exact-origin browser preflight exempt), single background FIFO worker, cancellation reaps adapter process trees, path sanitization, and `python -m api --development` startup documented in `docs/DEVELOPMENT.md`.
- Agent instructions remain consolidated (`AGENTS.md` single entry, `CLAUDE.md` pointer, universal rules in `profiles/universal.md` with byte-identical v17 prompt). OpenCode generation isolation sets CLAUDE.md env vars + `--standalone`; global `~/.config/opencode/AGENTS.md`/config risk remains documented and doctor warns when present. `docs/BACKLOG.md` defers the `profiles/coding.md` stale wording to the next prompt bump.
- Accepted Tauri/WebKitGTK SVG scene spike, accepted decisions and backlog notes remain in `docs/decisions.md`/`docs/BACKLOG.md`; historical verification record archived at `docs/archive/contracts-verification-2026-12.md`.

## Last verified commit and result

- `cf0d5ab` (with `a2da4ec`, `a060d6f`) — independent T2 review PASS (rounds 1–2 FAIL fixed in `a060d6f`/`cf0d5ab`, round 3 PASS): compileall `pipeline backends api`, 170 offline tests including 14 API tests (token/wrong token, non-local bind, path/folder rejection, start → SSE events → result, recorded blocks.json, cancel/queue, CORS preflight, error contracts/schema validation), `python -m api --help`, doctor warning, no live provider requests or new dependencies.
- Prior agent-instruction task `b61ca88` (with `ca9ef65`) and adapter task `80db4fb` (with `7da63eb`) remain verified.

## Open blockers

- No implementation blockers. Residual risks: OpenCode global `AGENTS.md`/global config cannot be disabled with documented settings (doctor warns; recorded in `docs/adapters.md`); API accepts typed local paths only in source `--development` mode until packaged native picker integration exists; path sanitizer conservatively over-redacts same-line text after absolute paths. Product follow-ups: Fedora-compatible WebKit CI path, bundled Vietnamese-capable font, viewer memory budget, and real-viewer layout/arrow/label polish.

## Decisions taken without the maintainer

- API runs accept a single Markdown lesson file; folder paths are rejected at the boundary rather than returning only the first lesson result. CORS preflight from the one configured exact origin is allowed without the bearer token because browsers cannot send auth on preflight; all data requests remain token-gated. XDG_CONFIG_HOME was not applied because OpenCode docs only confirm it for CLI `cli.json`, not server global AGENTS/config; doctor warns instead. Undo by updating `api/server.py`/`api/runs.py` and docs accordingly.

## Next task

- Build the React viewer in a Tauri shell using the accepted Tauri/SVG 2.5D direction, carrying over spike layout, routing, projection, shapes and tokens and rewriting them under product rules.
