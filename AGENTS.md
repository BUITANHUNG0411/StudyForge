@/home/thinkpadx13gen6/.codex/RTK.md

# StudyForge session entry

Start with Git status, branch and HEAD, then read [the checkpoint](docs/CHECKPOINT.md) and [task graph](TASKS.md). Establish the task's baseline before editing. Preserve user changes. Implementation starts only after explicit approval of initialization.

- [README](README.md) describes the available CLI, installation and smoke commands. [CLAUDE.md](CLAUDE.md) contains product invariants and the universal rules consumed by Stage 1. Preserve its runtime heading and content contract.
- Read the relevant [flow](docs/flow.md), [input](docs/input.md), [schema](docs/schema.md), [rendering](docs/render.md), [UI](docs/ui.md), [decisions](docs/decisions.md) and [coding profile](profiles/coding.md) before changing their contracts. Open conflicts and deferred work live in [the backlog](docs/BACKLOG.md).
- Apply the [engineering](docs/rules/engineering.md), [security](docs/rules/security.md), [frontend](docs/rules/frontend.md) and [verification and handoff](docs/rules/workflow.md) rules. The frontend rules index the focused [ui-architecture](docs/rules/ui-architecture.md), [ui-design-system](docs/rules/ui-design-system.md) and [ui-testing](docs/rules/ui-testing.md) files. Record conflicts and block the affected decision until resolved.
- Keep Python in four-space indentation with snake_case identifiers. Use English for code, comments and documentation. Preserve each lesson's language. Keep limits and font choices in config.toml.
- Keep provider-specific behavior in backends/, orchestration and validation in pipeline/, LaTeX in render/ and subject rules in profiles/. Use Codex native sessions for development reviews. Product AI runs through local CLI adapters.
- Use concise imperative commit subjects. PRs explain the change and why, link relevant issues, list commands and outcomes, and show runtime screenshots for visible changes.
