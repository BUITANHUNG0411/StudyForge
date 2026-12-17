# Decisions and gaps

## Decisions to resolve before the affected behavior ships

| Sources | Conflict or ambiguity | Interim handling / owner decision |
|---|---|---|
| flow.md, ui.md vs mandatory validation | “Accept with warnings” would render a rejected last attempt. | Keep hard failures terminal. Retry through the gate. Owner may define advisory-only categories in a documented amendment before M1-J. |
| schema.md, profiles/coding.md, CLAUDE.md | Schema embeds usable photos with a caption. Profile says reference real photos. | Owner to clarify embed versus reference for a usable photograph before the relevant diagram acceptance. Keep the missing-photo fixture. |
| schema.md vs pipeline/schema.py | Common content field versus flat per-type fields, optional embedded caption versus required caption. | Preserve existing readable blocks. Decide the canonical field/caption contract before M1-C changes it. |
| CLAUDE.md, profiles/coding.md vs schema.md | Inferred wording has a marker but the permitted additions are tightly limited. Profile calls for definitions and a needs-verification label for non-Linux-only commands without a clear representation. | Owner to clarify allowed inferred wording and label representation. Preserve source facts and mandatory markers. |
| decisions.md, ui.md vs render.md | “PDF is the only file output” coexists with required JSON, prompt and log artifacts. Renderer “reads nothing else” coexists with referenced image/code assets and a title read from the Markdown. | Plan uses PDF as the reading deliverable, diagnostics as supporting artifacts and validated data plus staged assets as render inputs. Confirm before changing persisted shape or deleting artifacts. |
| input.md vs proposed SVG sanitization | Existing policy rejects SVG with scripts or external references. | Enforce rejection in M1-B. Sanitize-and-render is a future decision requiring explicit approval. |
| CLAUDE.md, decisions.md, flow.md vs milestone scope | Repo fetch, caching, attribution, OpenCode, subject detection and splitting appear in design descriptions. | Explicitly deferred by the current contract. No provider replacement or new orchestration harness. |

## Implementation gaps by owner task

- **M1-A** — doctor executes and exits on import, checks Claude presence without login, can raise on missing fontconfig or timeout. No structured callbacks, output result or reliably closed log handle. Output directories use the parent name and second precision.
- **M1-B** — only the Markdown body is supplied. No folder inventory, staged assets, encoding conversion, binary policy or enforcement of configured count/byte caps. rglob scans the directory for extensions. References and symlinks lack confinement. Missing assets are warnings. No preconversion SVG policy check.
- **M1-C** — validation collapses all whitespace, assumes types before checking, accepts empty block lists and unknown heading titles, and has incomplete language/provenance checks. No unchanged-error early stop, bounded hints, pinned skill version, login/backoff contract or independent assurance of effective provider tool isolation. Fix feedback includes raw rejected output.
- **M1-D** — model IDs become file/TeX names, asset extension/decodability is insufficiently checked, raw TikZ runs with ambient process access, and converters inherit the environment. Inkscape fallback and TikZ retry are missing. Child tree termination and timeout logs need verification. Listing newline rewriting, absent badges on non-source code, and post-publication assertions weaken source and marker guarantees. Links/lists lack the documented inline handling.
- **M1-E through M1-G (see task graph for order)** — no desktop package, Qt tests, screenshot evidence, unit suite or maintained golden blocks. Chrome strings are embedded in implementation. Historical out/ runs and six .pyc files are already tracked. Ignore rules apply to new files. Any deliberate index cleanup or golden-fixture selection should have a separate reviewed diff.

## Deferred roadmap

OpenCode adapter, public GitHub repository input, real subject detection, additional subject profiles, large-lesson splitting, run history, cached summaries, source attribution, improved PDF typography/layout, verified diagram handling beyond the mandatory safety fixes, and distribution/installation packages remain planned. Track each in TASKS.md when its dependencies and scope are approved.
