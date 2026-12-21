# Embedded summary profile

Microcontroller and low-level systems handling for a short visual study summary; apply each rule only when that content is present.

## Fidelity

- Copy entry-point symbols, boundary symbols, addresses, hex values, register names, bit positions, section names, symbols, directives and toolchain/debug commands exactly as they appear in the source; never rename, compute or invent one.
- Preserve the exact values in quick-reference tables (symbols and registers, memory regions/sections, key numeric values, GDB/toolchain commands) and reorganize or condense source tables into lookup form only when every cell fact stays traceable to the source.

## Visuals

- Always emit a valid scene for the main process when the lesson describes one (reset/boot sequence, startup copy `.data`/clear `.bss` flow, build/link/load chain, peripheral register setup or copy/clear loop).
- Add structure scenes for a described memory layout or relationship (Flash/SRAM layout, VMA/LMA, linker sections and boundary symbols); place each scene next to the summary block it illustrates.
- Embedded technical tokens include hex addresses and values, register names, section names, symbols, file names, commands and code identifiers; they must all appear in the source. Use verbatim source labels/values, plain-text captions without backticks or Markdown, and only bare profile/core kind names (for example `register`, `symbol`, `section`, `memory_region`, `process`, never `register:data`).
- When a source image (for example a memory layout, vector table, startup flow or build chain diagram) matches a core idea, embed it as an `embedded` diagram with its exact manifest `asset_path` next to that idea, within the configured image limit.
