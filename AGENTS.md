# StudyForge coding-agent entry

## Start every session

1. Run `git status`, note the branch and HEAD, then read `docs/CHECKPOINT.md` and `TASKS.md`.
2. Classify the task with the tier table below before editing; T2 waits for the user's approval of a short plan. Preserve user changes.
3. Read only the files in `docs/rules/` relevant to the task; detailed rules live there.

## Hard limits

- Never push, rewrite history, force-push, or run a live (paid) provider request without the user's explicit approval in this session.
- Never weaken or skip a test or report an unrun check as passed.
- No `sudo`, system package installs, external binary downloads, deleting data, or changes outside the repository without approval.
- Do not change universal content rules in `profiles/universal.md`, `docs/rules/`, contract major versions, or task scope without approval.
- Keep secrets, personal lessons, caches, build output and `out/` out of commits; never log credentials.

## Tiers

| Tier | Covers | Before editing | Verification | Review |
|---|---|---|---|---|
| T0 | Typos, comments, docs without contracts | Nothing | Local consistency check | None |
| T1 | Bug fixes, UI components, tests, one-area refactors, a new adapter behind the interface | Record branch, HEAD, baseline tests | Focused tests then full touched suite | Self-review staged diff |
| T2 | Contracts, adapter interface, prompts/content rules, security, CLI invocation, packaging, cross-area work | Send a short plan and wait for approval | Everything in T1 plus end-to-end check | One fresh independent review |

`autonomous` activates the full loop in `docs/rules/workflow.md`: implement, one fresh independent review, fix/re-review up to 3 rounds, and on PASS update docs, commit and push without force if `main` is not behind/diverged. It is not the default.

## Product invariants

- StudyForge is a local desktop tool that turns study lessons (Markdown + optional code + SVG/PNG) into a validated block list (`blocks.json`) and optional declarative scenes for a step-by-step isometric (2.5D) viewer (React in Tauri). Each user generates with an AI CLI installed and logged in on their own machine. It is subject-agnostic: coding is the first profile; others (math, science, ...) are pluggable.
- The **block list is the single source of truth**; consumers read it only, never raw lesson files or model free text.
- **User-chosen CLI, no hidden AI:** the user picks one detected CLI and model; every lesson part is one fresh request through that CLI's adapter, with at most one approved retry of a part that fails validation or times out (same CLI/model, validator errors as feedback). No AI leader, planner, reviewer, other automatic retry, or fallback to another CLI or model; the master prompt is assembled deterministically in Python, not by AI.
- **Fully automated, no manual copy-paste:** all AI-generated content (terminal output, inferred text) carries a clear localized unverified marker (`AI-generated, unverified`; `Do AI tạo, chưa kiểm chứng`). Human verification is optional, never blocking.
- **Canonical heading structure (Full mode):** the source Markdown heading tree (outside fenced code; duplicate titles distinct) is preserved; validation restores missing ancestor headings before their first descendant with `source` provenance and a warning, never invents or reorders. **Summary mode (default)** is a short visual study summary (one whole-lesson request through the chosen CLI/model; default target 15–20% of source words in `config.toml` `[summary]`, max source images configurable): thematic AI-written headings (`ai-generated`/`ai-inferred`) are allowed, source headings are not required/restored, near-copy wording is not penalized, and schema/provenance/source-token/verbatim-code/terminal/safety checks stay mandatory; visuals are required (at least one valid scene for a described main process, plus structure scenes; source images reused within the limit). The approved reference is `samples/eval/embedded-startup/EXPECTED_SUMMARY.md` in tests/docs only, never in the runtime prompt. Full mode behavior and master-prompt bytes stay identical for the same inputs. Older blocks remain valid without level metadata; runtime teaching rules live in `profiles/universal.md`, the profile and optional `<profile>.summary.md` overlay, development workflow rules only in `docs/rules/`.
- **Pluggable backend and profiles:** adding either must not touch other code. Do not translate lessons; follow each source's language.
- **Lesson content is UNTRUSTED data:** Stage 2 runs with tools and shell disabled; lesson content is delimited and labelled data.
- **Provenance is REQUIRED:** a non-source block rendering without its marker must fail a test. Code blocks are checked mechanically against the source (hash/substring); reject mismatches.
- **The master prompt never contains lesson content:** verify it, don't trust it.
- **A failed diagram or scene degrades to a captioned placeholder** and never fails the lesson by itself (Summary mode rejects a response that keeps no valid scene when a process/structure calls for one, triggering only its one validation retry). **A part that fails validation or times out is retried once; if it still fails its section becomes a clearly marked placeholder and the run completes with errors, with only failed parts re-runnable from the reader.** Security failures and invalid input still stop the run. **Scenes describe meaning, the viewer draws:** output names steps, entities and relations from a fixed vocabulary, never coordinates, styles or markup (`docs/rules/scene.md`).
- Pipeline: local Markdown file/folder with supported sibling/referenced code and SVG/PNG/JPEG images → deterministic Stage 1 master prompt (Full v20 bytes unchanged; Summary prompt v21 uses summary content rules + profile overlay) → Summary mode: one fresh tool-free whole-lesson request (oversized lessons stop at the context-budget check before generation; one validation/timeout retry; exhausted request becomes a placeholder, completed with errors) → Full mode: heading-based split into ordered parts (`config.toml` size limits, parallel parts selectable 1 or 2 in UI, `[flow].max_parallel_generate` default; one fresh tool-free session per part, total per-part timeout, one retry; merge gate with headings/order/provenance/schema checks and placeholders) → validated `blocks.json`; every provider CLI process exits promptly after its request/part finishes. Mode, validation summary facts (summary/source words, scenes/images kept/dropped) and parallel choice are recorded; revalidation and "generate other mode" reuse stored metadata.
- Block types: `heading | theory | code | terminal | diagram | table | note`, each with `provenance` (`source | ai-inferred | ai-generated`). Heading blocks preserve exact source headings in Full mode; Summary mode allows AI-written thematic headings carrying the AI marker; `note` may carry `role: "summary"`; `code`/`terminal` carry language/shell; `terminal` holds input and output; `diagram` has `kind: embedded` (with `asset_path`) or `reference` placeholder. Versioned schemas in `contracts/`; details `docs/schema.md`.
- Subject profiles: one self-contained file per subject in `profiles/`; Stage 1 selects exactly one deterministically. `profiles/embedded.md` (microcontrollers, registers, linker/startup flows, pinout/register tables, toolchain commands), `profiles/coding.md` (general programming: verbatim code, OS variants, command/output rules) and `profiles/general.md` are defined, each with matching `.scenes.v1.json`, `.rules.v1.json` and a Summary overlay `.summary.md`; add the same files for others. Universal runtime rules (Full plus Summary mode section) live in `profiles/universal.md`.
- UI: `ui/` is the React + TypeScript (strict) + Tailwind + shadcn/ui + Motion viewer in a Tauri v2 shell with the local Python API sidecar; run screen (Summary/Full selection default Summary, parallel parts 1/2, remembered), reader (mode badge + generate other mode), history (mode shown) and isometric scene viewer exist; WebKit memory is trimmed by unloading off-screen scenes/images and minimal cache settings, with PSS budgets in `tokens.ui.budgets`. Rules: `docs/rules/frontend.md`, `engineering.md`, `security.md`.

## Commands

Prerequisites: Python 3.11+, `requirements.txt`, one supported AI CLI logged in, Node 22/npm, Rust/Tauri CLI and WebKitGTK for `ui/`. Use the existing `.venv` (`--system-site-packages`); offline tests use recorded responses:
```sh
.venv/bin/python -m pipeline.doctor
.venv/bin/python -m compileall -q pipeline backends api
.venv/bin/python -m unittest tests.test_validation -v   # focused
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pipeline.run samples/vi-gpio/lesson.md   # live; approval only
cd ui && npm run generate:types && npm run typecheck && npm run test   # Vitest + Playwright Chromium
cd ui && npx tauri build --debug --no-bundle && npm run test:tauri   # Tauri smoke; sidecar stopped
```
Recreate `.venv` only with `python3 -m venv --system-site-packages .venv`.
User-visible, packaging or dependency changes: autonomous tasks run `packaging/install-local.sh` before the final report and state its installed version and commit (`packaging/uninstall-local.sh` removes it).

## Layout

- `pipeline/`: input loading, deterministic prompt assembly, validation, orchestration, events, doctor. No UI code.
- `backends/`: one adapter per CLI (`opencode.py` today) behind `base.py`; registry/detection/selection in `__init__.py`.
- `profiles/`: runtime subject rules (`embedded.md`, `coding.md`, `general.md`, `*.summary.md`, `universal.md`) and scene/rule JSON.
- `contracts/`: versioned block/scene/API JSON Schemas; Python validation and generated UI types derive from them.
- `samples/`, `tests/fixtures/`: sample lessons, golden output, recorded responses; fixtures stay outside ignored `out/`.
- `spikes/<name>/`: throwaway experiments with `REPORT.md`; product code never imports from `spikes/`.
- `api/`: local HTTP/SSE API over `pipeline/`; `ui/`: React/TS run screen and reader (tokens, vi/en strings, bundled fonts, generated contracts); `ui/src-tauri/`: Tauri v2 shell launching the API sidecar and shell-picked lesson paths. Run artifacts go to `out/<lesson-dir>/<timestamp>/`.
- `config.toml`/`opencode.json`: runtime configuration; `README.md` for non-technical users; developer details in `docs/DEVELOPMENT.md`; UI screenshots in `docs/screenshots/`.

## Rule map

- `docs/rules/workflow.md`: tiers, autonomous mode, verification, review, prompt/content-rule evaluation, spikes, commits, README updates.
- `docs/rules/engineering.md`: architecture, contracts, Python, CLI adapters, configuration.
- `docs/rules/security.md`: trust boundaries for lessons, model output, CLI execution, local API, shell and viewer.
- `docs/rules/scene.md`: isometric scene contract rules.
- `docs/rules/frontend.md`: viewer visual language, design tokens, WebKitGTK performance, accessibility, Fedora UI testing.
- `docs/flow.md`, `docs/input.md`, `docs/schema.md`, `docs/adapters.md`, `docs/decisions.md`, `docs/BACKLOG.md`: pipeline contracts, adapter findings, decisions and open gaps.
- `profiles/universal.md`: runtime universal content rules including Summary mode (`pipeline/run.py` reads them); `profiles/embedded.md`, `profiles/coding.md`, `profiles/general.md`: subject profiles with `.summary.md` overlays. `docs/profiles.md`: guide for adding a subject type; `samples/eval/embedded-startup/EXPECTED_SUMMARY.md`: approved Summary reference (tests/docs only). `CLAUDE.md` is only a pointer to this file for Claude Code users.
- Historical verification record: `docs/archive/contracts-verification-2026-12.md`; per-task verification now goes in commit messages.
