# Coding summary profile

Coding-specific handling for a short visual study summary; apply each rule only when that content is present.

## Fidelity

- Preserve exact API names, commands, flags, paths, file names, versions and outputs from the source; never invent or rewrite one. Put commands and identifiers in inline code spans.
- Quick-reference tables may condense source reference material, but every symbol, flag and value must appear in the source.

## Visuals

- Emit a valid scene for the main process when the lesson describes one (build/run/deploy flow, request flow, sequence of commands/steps), and a structure scene when it describes topology, layers or file/module relationships; place each scene next to the idea it illustrates. Use verbatim source entity labels/values, plain-text captions without backticks or Markdown, and bare profile/core kind names only.
- Embed the lesson's own matching source image as an `embedded` diagram using its exact manifest `asset_path` when it clarifies a core idea, within the configured image limit.
