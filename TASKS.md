# Tasks

| Task | Status |
|---|---|
| Rules for the desktop direction (Tauri, scenes, CLI adapters, tiered workflow) | DONE |
| Align docs on failure policy, headings, config and splitting | DONE |
| Contracts: block and scene JSON Schemas in `contracts/`, prompt update | TODO |
| WebKitGTK spike: one sample scene stepping in Tauri on the reference machine | TODO |
| CLI adapter interface and detection (OpenCode first) | TODO |
| Local API around the pipeline | TODO |
| React viewer in a Tauri shell | TODO |
| Final documentation and asset cleanup (Part A) | DONE |
| Legacy diagram compatibility and prompt v10 (Part B) | DONE |
| Align architecture rules and remove unused settings | DONE |
| Remove remaining UI resources from headless repository | DONE |

Verification: Part A (`7b7e61d`) passed compilation, 36 focused tests and all
86 tests, including the post-commit run. Part B passed independent source review
and regression on tree `8d5c8d9b4f9e6232eb535be5619564c32492e57c`: 58 focused
integration/validation tests and all 88 tests. Doctor passed five checks;
copied-fixture revalidation produced 16 blocks with zero AI requests. See
`docs/CHECKPOINT.md` for sessions, commands, baseline and grep-gate limitation.

Architecture-rule tidy-up: no behavior change. Compilation passed, focused
validation 37/37, full suite 88/88, doctor 5/5. Removed-setting/old-task grep
returned no matches across the working directory excluding Git internals.
Universal content rules and the reserved job-queue setting are unchanged.

Documentation alignment: compilation passed; focused validation 37/37;
full offline suite 88/88, zero failures/errors/skips. Universal content rules
are byte-identical. Code inspection confirmed shared heading validation without
parent insertion and budget rejection without splitting. General visual
degradation remains an implementation gap recorded under “Doc consistency”.
Only Markdown changed; no live provider run or push.

Headless repository cleanup: compilation passed; focused validation 37/37;
full suite 88/88 before and after; doctor 5/5. Copied-fixture revalidation
passed with 16 validated blocks and zero AI requests. Protected files and
universal content rules unchanged. Recursive gate retains only lesson resources.
