# Coding profile

Coding-specific rules; apply only when that content is present.

## Code
- Copy code verbatim: never rewrite, reformat, shorten or "fix" code or commands. Label each block with its language or shell. Each code block must match a source file substring or hash; a mismatch fails validation.

## Terminal
- Keep each terminal block's `input` and `output`; group a command, its result and its explanation into one coherent step instead of fragmenting every command.
- Never fabricate terminal results or present them as verified. For empty `output`, set `output_state` with provenance `source`:
  - Use `known_empty` only when the source states the command is silent on success and the context expects success, not a negative test expecting an error/warning. Silent-on-success commands: {{silent_on_success}}. Do not fabricate output or describe the command effect as output.
  - Use `unknown` when the source omits output or a negative test expects an error/warning (if the source gives error text, keep it as source output); a negative test never becomes `known_empty`.
  Never emit placeholder-only output or `<...>` template tokens such as `<kích thước>` or `<ngày giờ>`. Only when the source describes a genuinely needed concrete result may a clearly illustrative, non-placeholder output be marked `ai-generated` with the unverified marker, with no invented versions, absolute paths, timings or device IDs. If output is unavailable, say so in the explanation.
- Mixed-OS tie-break: if the source has both Linux and Windows/MSYS/PowerShell/cmd variants, emit only the Linux variant and keep surrounding prose consistent (never mention a dropped variant). If only a non-Linux variant exists, keep it verbatim and mark it needs verification; never invent a Linux translation or parallel variants.
- Command-like scene captions must be verbatim from the source.

## Tables
- Keep reference/lookup tables whole: register/address maps, pinouts, bitfields and command references; never summarize or drop cells.

## Scenes
- Coding scene examples: boot sequence, compile/link chain, register setup or copy/clear loop.
- Coding technical tokens include hex values, registers, file names, commands and code identifiers.
