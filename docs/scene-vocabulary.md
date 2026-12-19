# Scene vocabulary v1: fixture mapping

The contract enums in `contracts/scene.v1.schema.json` are authoritative.
This mapping inspected Markdown, supplied code and SVG text in `c_to_elf`,
`c_to_elf_v7_live`, `startup_v9_live` and `vi_gpio_v8_live` before freezing v1.
SVG appearance is not copied into scenes; embedded source images remain usable.

| Fixture / diagrams | Concepts | Representation |
|---|---|---|
| Both C-to-ELF fixtures: h01-chuoi-bien-dich | Independent C/preprocessor/assembler chains; shared header | file, tool, process; reads, produces |
| Both: h02-lien-ket-object | Objects, linker script, symbol resolution, ELF/MAP | file, tool, symbol, section; contains, reads, configures, produces, maps_to |
| Both: h03-bo-tri-flash-ram | Flash initializer, SRAM runtime data, BSS, MSP | memory_region, section, register; contains, maps_to, copies_to, writes |
| Both: h04-elf-va-bin | ELF structure/debug/symbols versus raw BIN | file, section, symbol, tool; contains, reads, produces |
| Both: h05-cac-moc-thuc-thi | Startup, CheckMemory, debugger checkpoints and flag values | process, tool, symbol; invokes, reads, writes; ordered value changes |
| Startup: h01-hai-flow-build-runtime | Build versus programming versus execution | file, tool, device, process; produces, reads, writes, invokes, flows_to |
| Startup: h02-boot-alias-vector | Boot aliases, vector words, MSP and reset entry | memory_region, section, register, symbol; maps_to, reads, configures |
| Startup: h03-bo-tri-flash-sram | Sections, initializer, runtime data and stack | section, memory_region, symbol; contains, copies_to, maps_to |
| Startup: h04-linker-sections-symbol | _sidata/_sdata/_edata/_sbss/_ebss; section boundaries | section and symbol are needed distinctly from storage regions; maps_to records address association, copies_to records transfer |
| Startup: h05-reset-handler-flow | Copy/clear loops then main and stop loop | process, register, symbol; invokes, reads, writes, flows_to; steps/captions explain conditions |
| Startup: h06-copy-data-tung-lenh | LDR changes r3, then STR changes Data; post-increment pointers | register, symbol, memory_region; reads, writes, copies_to; source-exact value changes |
| Startup: h07-clear-bss-tung-lenh | First word changes while three others retain their values | section, memory_region, register; contains, writes; separate declared word regions and value changes |
| Startup: h08-gdb-checkpoints | State at each breakpoint; flags and Count | tool, process, symbol; invokes, reads, writes; ordered captions and value changes |
| GPIO: led-circuit and text-described setup/output process | GPIO17, resistor/LED, GPFSEL1/GPSET0, signal state | device, signal, register, process; configures, writes, flows_to |

## Final vocabulary

Entities: `file`, `tool`, `process`, `memory_region`, `register`, `device`,
`signal`, `section`, `symbol`.

Relations: `produces`, `reads`, `writes`, `contains`, `flows_to`, `configures`,
`invokes`, `copies_to`, `maps_to`.

`copies_to` means copying source data to destination storage; it is not an
alias. `maps_to` expresses a source-described address/alias/symbol association;
it does not imply copying. `section` describes a logical object/ELF section;
`memory_region` describes storage. `symbol` names a variable, function or
linker boundary; `process` represents its execution/activity.

## Limits of expression

There is no executable branch predicate, loop interpreter, arithmetic evaluator,
byte-accurate emulator, electrical circuit simulator, or representation of SVG
geometry. Conditions, half-open ranges, address arithmetic, Thumb/little-endian
interpretation and timing distinctions remain source-grounded captions/text.
Steps show only stated snapshots; they never compute a missing state. The two
build branches can be shown in one step, but the contract asserts no timing or
concurrency semantics. Source-only SVG text not also present in loaded textual
lesson sources cannot become a scene label/value; retain the original image.
