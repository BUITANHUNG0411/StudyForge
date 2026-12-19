# StudyForge checkpoint — 19 December 2026

The headless Python backend writes validated `blocks.json` as its final output.
Run directories retain source metadata, raw responses, staged assets, logs and
summaries. Saved-response revalidation keeps its source-change guard and makes
zero AI requests.

The Qt desktop app, prototype, LaTeX/PDF renderer, packaging, rendering audits,
UI rules and screenshots were removed. The old PDF app is preserved at local
tag `qt-final` (`4427645`). Mascot assets and the app icon are in `assets/`.
No new UI, API, schema or features were added.

Baseline: 183 tests passed outside the sandbox (0 failures/errors/skips).
The sandboxed baseline had 6 failures and 5 errors from renderer confinement.
After cleanup: 86 tests passed (0 failures/errors/skips); focused validation
36 tests passed, and focused input loading 10 tests passed. No live AI request
was made. The next three tasks are listed in `TASKS.md`.

Final verification: syntax checks and all 86 tests passed. Doctor passed all
five checks outside the sandbox (the sandboxed login probe was unavailable).
Offline revalidation of a copied vi-gpio fixture produced 16 validated blocks,
zero AI requests and unchanged original evidence; the old fixture has no source
hash, so its expected unverified-source warning remains.
