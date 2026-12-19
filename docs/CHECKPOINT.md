# StudyForge checkpoint — 19 December 2026

The headless Python backend writes validated `blocks.json` as its final output.
Run directories retain source metadata, raw responses, staged assets, logs and
summaries. Saved-response revalidation retains its source-change guard and
makes zero AI requests. The previous app is preserved at tag `qt-final`
(`4427645`). Mascot sprites and the app icon remain in `assets/`.

## Final cleanup initialization

Approved goal: remove stale documentation and asset lifecycle references in
Part A, then retire the legacy diagram output kind with saved-response
compatibility and prompt v10 in Part B. Separate local commits on main; no push.
Baseline HEAD: `677347bcac22420f1530e263d345bea908a3950f`.
The untracked `=3.11` is pre-existing and must remain untouched.
Baseline `python3 -m unittest discover -s tests`: 86 passed, zero failures,
errors or skips. The three previously reported environment failures did not
reproduce; their tests remain unchanged. No live AI requests are authorized.

Part A is DONE; Part B is TODO. Syntax/import compilation passed; focused
validation: 36 passed; full suite: 86 passed (zero failures/errors/skips).
Doctor: all five checks passed. Offline copied vi-gpio revalidation: 16 blocks,
zero AI requests, original/copy evidence unchanged; code, order and provenance
validated. Expected warnings: absent source hash/image and six dropped summaries.
README wording now reflects the preserved old app. Universal rules unchanged.
The exact grep gate passes on a clean tracked-file snapshot (only the allowed
tag references and test example URLs). On this working directory, ignored
`.venv/` dependencies and historical `out/` artifacts also match; they are
preserved, not part of either commit. No live provider/end-to-end generation ran.
