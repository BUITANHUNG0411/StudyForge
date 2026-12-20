# Embedded profile

Microcontroller and low-level systems handling; apply each rule only when that content is present.

## Code
- Copy code, assembly, linker scripts and startup routines verbatim: never rewrite, reformat, shorten or "fix" them. Label each block with its language or shell. Each code block must be a substring or hash match of a source file; a mismatch is a validation failure.
- Preserve addresses, hex values, register names, bit positions, section names, symbols and directives exactly.

## Terminal
- Keep each terminal block's command (`input`) and result (`output`); keep toolchain commands (assembler, compiler, linker, `objcopy`, `readelf`, `objdump`, debug probe) together with the explanation of what to observe and why in one coherent step instead of mechanically fragmenting every command.
- Never fabricate or present unexecuted terminal results as verified. For empty `output`, set `output_state` with provenance `source`:
  - Use `known_empty` only when the source states the command is silent on success and the surrounding context expects success, not a negative test expecting an error/warning. Silent-on-success commands include `mkdir`, `cp`, `arm-none-eabi-objcopy`, `arm-none-eabi-ld`, `ld`, `objcopy`, `arm-none-eabi-gcc -E/-S/-c` and `gcc -E/-S/-c`; do not fabricate output or describe the command effect as output.
  - Use `unknown` when the source omits output or a negative test expects an error/warning (if the source gives error text, keep it as source output); a negative test never becomes `known_empty`.
  Never emit placeholder-only illustrative output or `<...>` template tokens such as `<kích thước>` or `<ngày giờ>`. Only when the source describes a genuinely needed concrete result may a clearly illustrative, non-placeholder output be marked `ai-generated` with the unverified marker, with no invented versions, absolute paths, timings or device IDs. If output is unavailable, say so in the explanation.
- Mixed-OS tie-break: when the source has both Linux and Windows/MSYS/PowerShell/cmd variants, emit only the Linux variant and keep the surrounding explanation consistent (do not refer to a dropped variant as if present). When only a non-Linux variant exists, keep it verbatim and mark it needs verification; never invent a Linux translation or parallel non-Linux variants.
- Command-like scene captions must be verbatim from the source.

## Tables
- Keep reference/lookup tables whole: register and address maps, memory-region and section tables, pinouts, bitfields and command references; never summarize or drop cells.

## Scenes
- Embedded scene examples: reset/boot sequence, startup copy `.data`/clear `.bss` flow, linker placement, peripheral register setup or copy/clear loop.
- Embedded technical tokens include hex addresses and values, register names, section names, symbols, file names, commands and code identifiers.
