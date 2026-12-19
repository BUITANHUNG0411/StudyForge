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
- `context_window(model, log=...)` returns the model's context window in tokens
  or falls back to the conservative floor.
- `run(prompt, lesson_files=None, cancel=None, *, model, tools="", timeout,
  log=..., on_start=None)` makes one fresh tool-free request, returns the parsed
  result, provider events and raw response, and reaps its process tree on
  cancel/timeout. `lesson_files` carries source names and text for adapters that
  can use them; lesson content stays untrusted data.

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
`~/.cache/opencode/models.json`. It is the only shipping adapter.

### Claude Code — supported with limits

Installed help and the official CLI/headless docs confirm a single
non-interactive request via `claude -p/--print` with `--output-format json` or
`stream-json` (and `--no-session-persistence` to avoid saving sessions). A
tool-free, shell-free invocation is possible, for example:

```sh
claude --bare --strict-mcp-config --tools "" --disallowedTools "mcp__*" \
  --permission-prompts none --no-session-persistence -p \
  --output-format json --model <model>
```

Evidence and required combinations:

- `--tools ""` disables all built-in tools (including Bash); it does not affect
  MCP tools. `--disallowedTools "mcp__*"` denies every MCP tool, and
  `--strict-mcp-config` ignores MCP servers configured in files/plugins. The
  `--bare` docs explicitly warn that without it `claude -p` loads project hooks
  and `.mcp.json` servers; bare mode skips hooks from settings/installed
  plugins, skills, custom commands, subagents, MCP auto-discovery, auto memory,
  `CLAUDE.md`, and background tasks.
- `claude auth status` reports login state as JSON (exit 0 when logged in, 1
  when not) without exposing credential values in StudyForge logs.
- No model-listing command appears in the installed help, so
  `list_models()` is unsupported (`None`); `--model` accepts an alias or full
  model name. The CLI does not report a model context window in status output,
  so an adapter would need model metadata or the conservative floor.

Limits to record before adding an adapter:

- Bare mode does **not** use an existing claude.ai/Console OAuth login; it
  requires `ANTHROPIC_API_KEY` or an `apiKeyHelper` supplied through
  `--settings` (or Anthropic third-party provider credentials). Using a saved
  subscription login would require leaving bare mode, where the extra
  discovery/hook surface has to be suppressed separately.
- Organization-managed hooks/plugins cannot be disabled from the CLI; only
  managed settings can turn off managed hooks (`disableAllHooks`).
- The CLI has its own internal API retry behavior, which must be documented as
  a limit when accounting for one user-visible generation request.

### Codex CLI — not supported

Installed `codex exec --help` and official non-interactive/config docs confirm a
single non-interactive request (`codex exec`, `-m/--model`, `--json`,
`--ephemeral`, `--ignore-user-config`, `--ignore-rules`, `--skip-git-repo-check`,
`-s/--sandbox`, `-a/--ask-for-approval never`). However there is no documented
way to guarantee a tool-free, shell-free session:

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
