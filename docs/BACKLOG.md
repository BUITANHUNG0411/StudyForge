# Decisions and gaps

## Implementation gaps by owner task

- **M1-B** — local loader and staged inputs are implemented. The open live-provider check and resumption condition are in CHECKPOINT.md. The no-follow directory-descriptor implementation was tested on Fedora. Other platforms need verification before packaging.
- **M1-C** — validation collapses all whitespace, assumes types before checking, accepts empty block lists and unknown heading titles, and has incomplete language/provenance checks. No unchanged-error early stop, bounded hints, pinned skill version, rate-limit backoff or independent assurance of effective provider tool isolation. Fix feedback includes raw rejected output. The adapter currently reports a generic exit on provider quota exhaustion. Preserve credential redaction when surfacing actionable quota diagnostics.
- **M1-D** — model IDs become file/TeX names. Input decoding now checks referenced JPEG/PNG and the loader screens SVG. At the rendering boundary, raw TikZ runs with ambient process access, and converters inherit the environment. Inkscape fallback and TikZ retry are missing. Child tree termination and timeout logs need verification. Listing newline rewriting, absent badges on non-source code, and post-publication assertions weaken source and marker guarantees. Links/lists lack the documented inline handling.
- **M1-E through M1-G (see task graph for order)** — no desktop package, Qt tests, screenshot evidence, maintained golden blocks. Chrome strings are embedded in implementation. Historical out/ runs and six .pyc files are already tracked. Ignore rules apply to new files. Any deliberate index cleanup or golden-fixture selection should have a separate reviewed diff.

## Deferred roadmap

OpenCode adapter, public GitHub repository input, real subject detection, additional subject profiles, large-lesson splitting, run history, cached summaries, source attribution, improved PDF typography/layout, verified diagram handling beyond the mandatory safety fixes, and distribution/installation packages remain planned. Track each in TASKS.md when its dependencies and scope are approved.
