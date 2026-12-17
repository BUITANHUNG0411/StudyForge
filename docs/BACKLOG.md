# Decisions and gaps

## Remaining schema decision

Before M1-C changes the persisted shape, reconcile the common content field and optional embedded caption in schema.md with the flat per-type fields and required caption used by pipeline/schema.py. Preserve existing readable blocks. The approved image, terminal, advisory and artifact policies live in the product specifications.

## Implementation gaps by owner task

- **M1-A** — doctor executes and exits on import, checks Claude presence without login, can raise on missing fontconfig or timeout. No structured callbacks, output result or reliably closed log handle. Output directories use the parent name and second precision.
- **M1-B** — only the Markdown body is supplied. No folder inventory, staged assets, encoding conversion, binary policy or enforcement of configured count/byte caps. rglob scans the directory for extensions. References and symlinks lack confinement. Missing assets are warnings. No preconversion SVG policy check.
- **M1-C** — validation collapses all whitespace, assumes types before checking, accepts empty block lists and unknown heading titles, and has incomplete language/provenance checks. No unchanged-error early stop, bounded hints, pinned skill version, login/backoff contract or independent assurance of effective provider tool isolation. Fix feedback includes raw rejected output.
- **M1-D** — model IDs become file/TeX names, asset extension/decodability is insufficiently checked, raw TikZ runs with ambient process access, and converters inherit the environment. Inkscape fallback and TikZ retry are missing. Child tree termination and timeout logs need verification. Listing newline rewriting, absent badges on non-source code, and post-publication assertions weaken source and marker guarantees. Links/lists lack the documented inline handling.
- **M1-E through M1-G (see task graph for order)** — no desktop package, Qt tests, screenshot evidence, unit suite or maintained golden blocks. Chrome strings are embedded in implementation. Historical out/ runs and six .pyc files are already tracked. Ignore rules apply to new files. Any deliberate index cleanup or golden-fixture selection should have a separate reviewed diff.

## Deferred roadmap

OpenCode adapter, public GitHub repository input, real subject detection, additional subject profiles, large-lesson splitting, run history, cached summaries, source attribution, improved PDF typography/layout, verified diagram handling beyond the mandatory safety fixes, and distribution/installation packages remain planned. Track each in TASKS.md when its dependencies and scope are approved.
