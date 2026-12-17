# Skill audit

Installed OpenCode `v2.5.1` project skill location verified from the installed
binary's directory discovery and `opencode-config-architect`: project skills live in
`<repo>/.opencode/skills/<name>/SKILL.md` (also `.claude/skills` and `.agents/skills`);
global config is `~/.config/opencode` (`opencode debug paths`). Global skills installed
in `~/.config/opencode/skills` (39 entries including symlinked plugin skills):
`brainstorming`, `diagnosing-superpowers`, `dispatching-parallel-agents`,
`executing-plans`, `finishing-a-development-branch`, `opencode-config-architect`,
`open-code-review-delegate`, `ponytail` (+ `ponytail-audit`, `ponytail-debt`,
`ponytail-gain`, `ponytail-help`, `ponytail-review`, `ponytail-task-to-pr`),
`receiving-code-review`, `requesting-code-review`, `session-handoff-prompt`,
`subagent-driven-development`, `systematic-debugging`, `test-driven-development`,
`using-git-worktrees`, `using-superpowers`, `verification-before-completion`,
`writing-plans`, `writing-skills`, `ui-ux-pro-max-skill`, and `qt-*` skills
(`qt-canvas2d`, `qt-cmake-project`, `qt-cpp-docs`, `qt-cpp-review`,
`qt-figma-component-generation`, `qt-figma-token-extraction`, `qt-qml`, `qt-qml-docs`,
`qt-qml-profiler`, `qt-qml-review`, `qt-qml-test`, `qt-qml-test-run`, `qt-ui-design`,
`qt-widgets-to-quick`). `pdf` and `design-system` were read from their installed
files (`~/.codex/upstream/document-skills/skills/pdf/SKILL.md`,
`~/.claude/skills/design-system/SKILL.md`); they are not in the OpenCode global list.

| Historical defect class | Skill that should have caught it | Why it did not |
|---|---|---|
| Structure (heading tree, TOC, bookmarks) | `design-system` / `pdf` | `design-system` is token/component/slide oriented with no Markdown-outline or PDF bookmark contract; `pdf` covers page/text operations, not canonical heading reconciliation. |
| Typography (fonts, hierarchy, localization) | `design-system` | It covers CSS/token typography scales, not XeLaTeX/fontspec, Vietnamese glyphs or renderer chrome. |
| Contrast (rendered terminal/code panels) | `design-system` | It checks semantic palette intent, not pixels sampled from rendered PDF pages including continuation pages. |
| Code/terminal (verbatim, provenance, OS variants, placeholders) | `pdf` / `verification-before-completion` | `pdf` extracts text but has no StudyForge block schema/provenance/verbatim rules; verification requires command evidence, not PDF semantics. |
| Pagination (orphan headings, continuation colours) | `pdf` (closest) | `pdf` documents splitting/merging pages, not layout QA, `\Needspace` or orphan detection. |
| Tables/diagrams (escaping, widths, SVG fonts, extraction) | `pdf` | `pdf` extracts tables/images but does not audit LaTeX ligatures, identifier break boundaries, column widths or SVG font encoding/extractability. |
| Visual-verification gaps | `verification-before-completion` | It requires fresh command evidence but accepts tests/builds as proof; it has no native-vision or rendered-page inspection gate. |
| Length (near-transcription) | `ponytail` (closest) | `ponytail` enforces minimal code changes, not editorial output/source prose ratio for generated lesson content. |
