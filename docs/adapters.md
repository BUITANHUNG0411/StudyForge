# CLI adapters and feasibility findings

StudyForge supports one subject-agnostic CLI adapter interface in `backends/`.
The registry in `backends/__init__.py` maps adapter names to modules; adding a
CLI adds one module and one registry entry without changing `pipeline/` or
`ui/`. `backends/base.py` defines the shared `Adapter` protocol:

- `detect()` reports `installed`, `version`, `logged_in` (only as far as the
  CLI's own status command reports it), `executable` and `error` using the CLI's
  own version/status commands, never generation.
- `list_models()` returns locally known model ids when supported, or `None`
  when listing is unavailable.
- `available_models()` returns model ids from providers the user is signed in
  to when the CLI reports it, or `None` when that is unavailable.
- `context_window(model, log=...)` returns the model's context window in tokens
  or falls back to the conservative floor.
- `run(prompt, lesson_files=None, cancel=None, *, model, tools="",
  timeout, log=..., on_start=None, on_progress=None)` makes one fresh
  tool-free request and stops after `timeout` seconds total (no idle timer:
  OpenCode's JSON stream can stay silent until the model finishes), returns
  the parsed result, provider events and raw response, and reaps the whole
  process tree on cancel/timeout. `on_progress` receives only measured counts
  as the CLI reports them (received assistant text characters and
  provider-reported token usage; nothing estimated). `lesson_files` carries
  source names and text for adapters that can use them; lesson content stays
  untrusted data. The pipeline calls this once per lesson part, with one
  retry of a failed part on validation failure/timeout.

`backends.detect_adapters()` runs detection for every registered adapter and
returns rows with `adapter` plus the status fields above. The current registry
contains only `opencode`. `config.toml` `[backend].adapter` and `.model` select
the defaults; `pipeline.run.main(..., adapter=..., model=...)` (and the
`--adapter`/`--model` flags) overrides them for one run. Unknown adapters or
models fail before generation, and there is no automatic fallback to another
CLI or model.

## Feasibility check (December 2026)

This check used only installed help/version/status commands and official CLI
documentation. No generation requests were sent and no missing CLI was
installed. Installed versions inspected on the reference machine: OpenCode
`v2.5.1`, Claude Code `2.1.352`, Codex CLI `0.178.0`.

### OpenCode — supported

Already implemented in `backends/opencode.py`: `opencode run --model ... --agent
studyforge --title ... --archived --format json`, with a neutral temporary
project config that disables every tool and denies edit/bash/webfetch
permissions and pins `small_model`. `opencode --version` reports the version;
`opencode auth list` reports whether a credential is stored without reading its
value; model metadata and context limits come from OpenCode's local
`~/.cache/opencode/models.json`; and the documented read-only
`opencode --standalone models` command reports the models available for the
user's signed-in providers (including custom configured providers). That output
populates `available_models()` and the API's `signed_in_providers`, while the
local cache remains the all-models catalog behind the picker's "show all
models" toggle. It is the only shipping adapter.


## OpenCode generation isolation (December 2026)

Checked only against the current official OpenCode documentation (Config,
Instructions, Migrate from V1, CLI) and installed `opencode --help` (v2.5.1);
no live requests or other CLI probing were performed.

The generation session in `backends/opencode.py` can load user-global inputs
from the CLI's documented discovery paths:

- **Global instructions:** `Instructions` says OpenCode loads the global
  `~/.config/opencode/AGENTS.md` followed by project/upward `AGENTS.md` files.
  In a directory without `AGENTS.md`, OpenCode reads `CLAUDE.md`; without a
  global `~/.config/opencode/AGENTS.md`, it reads `~/.claude/CLAUDE.md`.
- **Global config:** `Config`/`Migrate from V1` say OpenCode merges the global
  `~/.config/opencode/opencode.json(c)` with project config, and system
  `/etc/opencode/opencode.json(c)` (plus platform managed settings/policies)
  overrides lower layers. `opencode --help` lists no flag to skip global config.

`backends/opencode.py` now isolates what documented settings allow:

- The child environment sets `OPENCODE_DISABLE_CLAUDE_CODE_PROMPT=1` and
  `OPENCODE_DISABLE_CLAUDE_CODE=1`. `Instructions` documents the first as
  skipping every `CLAUDE.md` (including the `~/.claude/CLAUDE.md` fallback) and
  the second as also skipping `.claude` skills; `Migrate from V1` confirms both
  skip every `CLAUDE.md`.
- The fixed command includes `opencode --standalone` (documented in
  `opencode --help` as a private server instead of the shared background
  service). The docs say the server reads these variables when it starts and
  that the background service needs `opencode service set env` plus a restart;
  the private server inherits the generation environment directly.
- `tests/test_agent_instructions.py` asserts the subprocess environment sets
  both disabling variables and that the command uses `--standalone`.

What cannot be disabled with documented OpenCode settings (recorded risk):

- The global `~/.config/opencode/AGENTS.md` is always loaded; the docs
  explicitly say `OPENCODE_DISABLE_PROJECT_CONFIG=1` skips project `AGENTS.md`
  discovery **without disabling the global file**. No documented environment
  variable or `opencode --help` flag disables the global AGENTS file.
- Global config `~/.config/opencode/opencode.json(c)`, system
  `/etc/opencode/opencode.json(c)`, and platform managed settings/policies are
  always merged. The current docs list no variable and `opencode --help` shows
  no flag to disable them; they can contribute instructions arrays, agents,
  plugins, MCP servers and provider settings. The project `opencode.json` in
  the neutral temporary directory remains the sandbox config for the run but
  cannot remove non-conflicting global values.

### XDG_CONFIG_HOME follow-up (December 2026)

Checked against current OpenCode documentation only (no probing beyond
`opencode --help`; no live requests). The docs document `XDG_CONFIG_HOME` for
the terminal client's `$XDG_CONFIG_HOME/opencode/cli.json`, while the Config
and Migrate from V1 pages document the server global config at
`~/.config/opencode/opencode.json(c)` and global instructions at
`~/.config/opencode/AGENTS.md` without stating that `XDG_CONFIG_HOME` relocates
those server inputs. The Providers/Troubleshooting pages place V2 credentials
in the SQLite database under the data directory (`~/.local/share/opencode/opencode.db`,
configurable with `XDG_DATA_HOME`/`OPENCODE_DB`), separate from config, but the
docs do not confirm that pointing `XDG_CONFIG_HOME` at an empty temporary
directory hides global AGENTS/config while keeping auth working. The generation
environment is therefore left unchanged, and `pipeline.doctor` now warns when
`~/.config/opencode/AGENTS.md`, `opencode.json` or `opencode.jsonc` exists.

### Claude Code — supported with limits

Installed help and the official CLI/headless docs confirm a single
non-interactive request via `claude -p/--print` with `--output-format json` or
`stream-json` (and `--no-session-persistence` to avoid saving sessions). A
tool-free, shell-free invocation is possible, for example:

```sh
claude --safe-mode --strict-mcp-config --disable-slash-commands --tools "" \
  --disallowedTools "mcp__*" --permission-prompts none \
  --no-session-persistence -p --output-format json --model <model>
```

Evidence and required combinations:

- `--tools ""` disables all built-in tools (including Bash); it does not affect
  MCP tools. `--disallowedTools "mcp__*"` denies every MCP tool, and
  `--strict-mcp-config` ignores MCP servers configured elsewhere (we pass no
  `--mcp-config`). `--safe-mode` disables user/project customizations
  (CLAUDE.md, skills, installed plugins, hooks, MCP servers, custom commands
  and agents, output styles, workflows and more); `--disable-slash-commands`
  also disables all skills and commands.
- Installed `--bare` help is narrower than its name suggests: it skips hooks
  from settings/installed plugins, LSP, plugin sync, attribution, auto-memory,
  background prefetches, keychain reads and CLAUDE.md auto-discovery, and sets
  `ANTHROPIC_API_KEY`/`apiKeyHelper` auth (no OAuth/keychain), but skills still
  resolve via `/skill-name`, so it must not be relied on alone to remove skills,
  commands, agents or MCP servers.
- `claude auth status` reports login state as JSON (exit 0 when logged in, 1
  when not) without exposing credential values in StudyForge logs.
- No model-listing command appears in the installed help, so
  `list_models()` is unsupported (`None`); `--model` accepts an alias or full
  model name. The CLI does not report a model context window in status output,
  so an adapter would need model metadata or the conservative floor.

Limits to record before adding an adapter:

- Admin-managed policy settings and hooks of managed plugins still apply under
  `--safe-mode`; only managed settings can disable managed hooks
  (`disableAllHooks`). The CLI cannot remove those from the user side.
- `--bare` is not a substitute for `--safe-mode`/`--disable-slash-commands`:
  it requires `ANTHROPIC_API_KEY` or an `apiKeyHelper` (or Anthropic
  third-party provider credentials) instead of a saved claude.ai/Console OAuth
  login and still resolves skills via `/skill-name`.
- The CLI has its own internal API retry behavior, which must be documented as
  a limit when accounting for one user-visible generation request.

### Codex CLI — not supported

Installed `codex exec --help`, top-level `codex --help` and official
non-interactive/config docs confirm a single non-interactive request
(`codex exec`, `-m/--model`, `--json`, `--ephemeral`, `--ignore-user-config`,
`--ignore-rules`, `--skip-git-repo-check`, `-s/--sandbox`; approval policy
`-a/--ask-for-approval never` is a top-level `codex` option, not an `exec`
option). However there is no documented way to guarantee a tool-free,
shell-free session:

- `--sandbox read-only` only restricts the filesystem/network policy for
  model-generated shell commands; the shell remains available and executes
  commands. It is not a tools-off mode.
- The feature list and basic config docs expose `shell_tool` as a stable
  feature flag (disableable in config / via `--disable`), and `unified_exec`
  cannot be disabled by user opt-out. Even with `shell_tool` disabled, the docs
  do not provide a switch that removes every built-in tool (for example
  `apply_patch`/file tools, web search) and all MCP/app tools; web search is
  configured separately (`web_search = "disabled"`).
- `codex exec` loads project configuration and project-defined MCP servers for
  trusted projects; `--ignore-user-config` skips only the user
  `$CODEX_HOME/config.toml`. There is no flag that guarantees no project/config
  hooks or MCP/app tools for every trusted repository.
- No model-listing command appears in `codex exec --help`; `--model` is accepted
  and `model_context_window` is a manual config key rather than reported model
  discovery metadata.

Under the rule that an adapter unable to guarantee a tool-free, shell-free
generation session is unsupported, Codex CLI stays unsupported until it
provides an official way to disable all built-in/MCP/app tools and ignore
project/user hook and MCP configuration for a non-interactive run.
