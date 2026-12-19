# WebKitGTK / Tauri scene spike

Throwaway experiment: can isometric 2.5D scenes drawn with SVG and CSS transforms run smoothly in Tauri on the reference machine (ThinkPad X13 Gen 6, Fedora 45, KDE Plasma Wayland)? This is not product UI; it lives only in `spikes/webkitgtk/`.

## Verdict

**Tauri is good enough.** After the scene-layout and visual-language redesign, Tauri v2 still renders all three recorded scenes at a 17 ms median and 17–19 ms 95th-percentile frame interval while stepping through every step. Each ~4.05 s run had 1–4 isolated frames over the 1.5× idle threshold (max 39–42 ms), with 93–99 ms median in-page first render and 284–293 ms cold process launch to first render. No Wayland, rendering, or Vietnamese glyph failures appeared. Peak Tauri memory was 443.09–450.28 MiB summed over the app and WebKit child processes (median 444.39 MiB), a small increase over the first spike (~429 MiB) but still below standalone WebKitGTK (487.44–497.90 MiB) and close to headless Chromium (431.59–444.98 MiB). Electron is not needed for this scene approach.

Constraints to carry into the real viewer: keep animation to `transform` and `opacity` with simple SVG components, bundle a Vietnamese-capable font because this spike uses system Noto Sans, keep scene/label layout bounded by the configured scene limits, watch the viewer memory budget (`docs/BACKLOG.md` notes ~430 MiB RSS from this spike), and use a Fedora-compatible WebKit test path (see setup problem below).

## Scope and deviation

The approved scope was a new `spikes/webkitgtk/` experiment using Node/Vite/React/TypeScript/Motion/Tauri v2, measuring Tauri plus Playwright WebKit and Chromium. The same page also had to load three real recorded scenes: GPIO, maths (04), and lab (06).

**Playwright WebKit could not launch on this Fedora 45 machine.** Playwright's bundled WebKit 2413 MiniBrowser requires Ubuntu sonames that Fedora 45 does not ship: `libicudata.so.74`, `libicuuc.so.74`, `libicui18n.so.74`, `libjpeg.so.8`, and `libcrypto.so.3`. Fedora 45 has ICU 78, libjpeg 62, and OpenSSL 4, and `dnf` has no packages providing those sonames, so there was no `sudo dnf install` command that would have fixed it. After reporting this block, the maintainer chose to **skip Playwright WebKit and compare Tauri WebKitGTK against system WebKitGTK via `WebKitWebDriver` plus Playwright Chromium**, with the deviation recorded here. No Ubuntu libraries were downloaded or installed.

All other work stayed inside `spikes/webkitgtk/` (plus the root `.gitignore` entries and repository docs/task notes). The maintainer approved the Tauri + SVG 2.5D decision in `docs/decisions.md`, citing this report.

## Machine and tooling

From `results/measurements.json`:

- Host `tpx13gen6`, Fedora Linux 45 (KDE Plasma Desktop Edition), kernel `7.3.4-300.fc45.x86_64`
- CPU: AMD Ryzen AI 7 PRO 350 w/ Radeon 860M, 16 CPUs, 30.5 GiB RAM
- Session: `XDG_SESSION_TYPE=wayland`, `WAYLAND_DISPLAY=wayland-1`, `DISPLAY=:0`
- WebKitGTK: `webkit2gtk4.1-2.54.3-2.fc45`
- Node v22.14.0 / npm 10.9.2
- Rust 1.100.1 / Cargo 1.100.1 (`~/.cargo/bin`), Tauri CLI 2.13.1, Tauri crates 2.13.1
- Preinstalled system tools used: `/usr/bin/WebKitWebDriver`, `/usr/libexec/webkit2gtk-4.1/MiniBrowser`, `~/.local/bin/tauri-driver`
- Python 3 with Pillow (existing system Python) only to downscale committed screenshots

No system packages and no privileged commands were used. `npx playwright install chromium` fetched Playwright's Chromium headless shell into the user Playwright cache; the already-present Firefox was not used.

### Setup steps

From the repository root:

```sh
cd spikes/webkitgtk
npm ci
npx playwright install chromium
export PATH="$HOME/.cargo/bin:$PATH"
npx tauri build --no-bundle
npm test
npm run measure
```

`npm run extract` regenerates `src/data/scenes.json` from the three committed recorded fixtures (read-only outside the spike):

- GPIO: `tests/fixtures/vi_gpio_v15_live/attempt0.raw.txt` — 8 entities, 7 relations, 4 steps, Vietnamese
- Maths (04): `tests/fixtures/eval_v16_live/04-maths-formulas.attempt0.raw.txt` — 7 entities, 5 relations, 3 steps, Vietnamese
- Lab (06): `tests/fixtures/eval_v16_live/06-long-lab-rerun.attempt0.raw.txt` — 12 entities, 8 relations, 3 steps, English

The extractor normalizes the legacy recorded v1 scenes to the v2 shape used by the spike (no scene/relation/step provenance; entity provenance retained) and commits the result as `src/data/scenes.json`. `npm run measure` starts `vite preview` on `127.0.0.1:4173`, drives `tauri-driver` + `WebKitWebDriver`, `WebKitWebDriver` + system MiniBrowser, and Playwright Chromium, writes raw numbers to `results/measurements.json`, and writes the new PNGs under `results/screenshots/`. The original spike run is preserved as `results/before/measurements.json` and `results/before/screenshots/`.

## Before/after redesign

The first spike's screenshots (`results/before/screenshots/`) showed eight layout/visual problems. The current code (`results/screenshots/`) addresses each one inside `src/layout.ts`, `src/SceneView.tsx`, `src/EntityShape.tsx`, `src/shapes.ts` and `src/tokens.ts`:

1. **Process order:** entities are grouped into layers by the step that introduces them (actions order within a layer), placed left-to-right on a diagonal isometric flow (`layerStepX 156`, `layerStepY 40`) with centered rows (`rowStepX -56`, `rowStepY 108`). Layout is pure and deterministic; unit tests check layer/order repeatability.
2. **Edges cross/pass through tiles:** each edge is routed on an obstacle-aware coordinate grid built from tile boundaries plus clearance, using deterministic A* with turn and crossing/overlap penalties; paths are orthogonal channels with rounded corners behind tiles, and arrowheads terminate at tile boundaries. A unit test asserts no route intersects a non-endpoint tile.
3. **Edge labels overlap:** labels are shown only for relations introduced in the current step (the allowed option), wrapped to 16 chars with a surface halo, and placed deterministically inside the plane with a greedy collision score against tiles, other labels and edge segments; layout tests assert label boxes stay in the plane and do not overlap each other.
4. **Tiles overflow/float:** the plane is computed from the actual tile bounding boxes plus 44 px padding, and the SVG `viewBox` adds another 20 px; tiles and label boxes are guaranteed inside the plane. The old clipped lab entity and corner-floating math tiles are inside the plane in the new screenshots.
5. **Ambiguous relation direction:** each core relation kind has one style in `tokens.ts` (`direction`, `line`, `arrowhead`), used by a generic edge renderer. `depends_on` is `reverse` so the arrowheads show a/b/c feeding Δ instead of Δ pointing away; profile relation kinds inherit their core parent's style.
6. **Uniform slabs:** each core entity kind has its own simple rounded isometric SVG shape: `item` rounded box, `container` open rounded tray, `actor` rounded cylinder, `data` rounded hex card, `location` rounded map pin, `event` rounded star badge. Profile kinds use their core parent's shape; colors come from core-kind tokens.
7. **Step focus:** entities and relations introduced in the current step are full opacity with an accent ring and slight scale; earlier elements are dimmed (nodes 0.62, edges 0.34); future elements are hidden; highlight actions also emphasize their target. Only transform and opacity animate.
8. **AI marker frequency:** the localized marker now appears exactly once per scene in the scene-meta badge (`AI-generated, unverified` / `Do AI tạo, chưa kiểm chứng`), not on step captions, step list items, relation titles, or entity labels. Raw `uiChecks` prove exactly one marker per scene in all three engines.

### Proposed one-line `docs/rules/security.md` change (not applied)

Current line 37 reads:

`- Every non-source block, scene element and scene step shows its AI marker. A test must fail if one is displayed without it.`

Proposed replacement for maintainer approval (not made in this task):

`- Every non-source block and every scene shows its AI marker (once per scene, covering its non-source elements and steps). A test must fail if one is displayed without it.`

## What the spike draws

- **Scene components:** `src/SceneView.tsx` renders a single SVG. Every profile entity kind maps to its core parent through `src/vocabulary.ts` and uses the generic `EntityShape` for that core parent; relation kinds map to core parents and use the token-driven relation style. No WebGL, no canvas, no three.js; `canvasCount` is 0 in every measured run.
- **Animation:** only `transform` and `opacity`. SVG node/relation groups use CSS transitions on transform/opacity; the step caption uses Motion animating opacity and a small `y` transform; `prefers-reduced-motion` disables transitions. No filters, blur, shadows or layout properties are animated.
- **Layout/routing:** pure deterministic `layoutScene` in `src/layout.ts` places layered entities, routes edges with A*, and places labels; unit-tested in `src/layout.test.ts` (5 tests).
- **Interaction and text:** Previous/Next buttons and ArrowLeft/ArrowRight stepping (plus clickable step list) are verified by the measurement harness in Tauri, WebKitGTK, and Chromium. Current step caption and ordered step-caption list provide the text alternative. The localized marker is exactly `AI-generated, unverified` for English and `Do AI tạo, chưa kiểm chứng` for Vietnamese, shown once per scene.
- **Security:** React text nodes only for all model strings (no `dangerouslySetInnerHTML`); no remote resources, fonts, or URLs; strict Tauri CSP with no remote origins and no inline scripts; empty capability permissions (`capabilities/default.json`); the only custom Rust command returns remaining startup time for the in-app measurement. Motion/React/API packages are bundled by Vite.
- **Tokens/strings:** `src/tokens.ts` is the token source (colors, kind palettes, relation styles, line patterns, layout, opacity, motion, type) and feeds CSS variables via `src/styles.ts`; UI strings and both AI markers live in `src/strings.ts`. Tailwind/shadcn were not added because the approved stack list named Vite/React/TypeScript/Motion/Tauri (and Playwright for tests); this throwaway spike uses tokens as CSS variables directly. System Noto Sans / DejaVu Sans fonts were used; bundling fonts is left for the product UI.

## Measurement method

Definitions are also stored in `results/measurements.json` under `definition`:

- **Time to first render:** `performance.now()` at the first `requestAnimationFrame` callback after the initial scene DOM commit, measured from the page's navigation `timeOrigin`. Tauri additionally reports **launch → first render**: milliseconds from a Rust `Instant` captured at app startup to the first-render `startup_elapsed_ms` IPC call. Both engines use viewport 1100×800; Tauri and system WebKitGTK run at devicePixelRatio 2, headless Chromium at 1.
- **Frame times while stepping:** each run automatically visits every step of all three scenes (GPIO 4, maths 3, lab 3); the page records every `requestAnimationFrame` delta across the animated transitions and dwell periods (~4.05 s, 241 intervals per run; one WebKitGTK repeat had 242). Median is the middle interval; 95th percentile is nearest-rank (`sorted[ceil(0.95*n)-1]`).
- **Dropped frames:** intervals greater than 1.5× the median idle rAF interval measured over 30 idle frames before stepping (threshold 25.5 ms for Tauri/WebKitGTK with 17 ms nominal, 25.05 ms for Chromium with 16.7 ms nominal).
- **Memory:** peak summed `VmRSS` of the engine's root app process plus all descendant processes sampled every 100 ms during the stepping benchmark. Tauri and WebKitGTK include the WebKit web/network child processes; Chromium includes the headless shell process tree. Values are in MiB.
- **Repetitions:** each engine was launched fresh three times; each run measured time to first render, frame times/drops, and memory. Raw per-run `frameIntervalsMs`, resource checks, UI interaction checks, and summary statistics are in `results/measurements.json` (current) and `results/before/measurements.json` (original spike).

## Measurements

Current code, exact values from `results/measurements.json`:

| Engine | Run | First render (ms) | Launch→render (ms) | Frame median (ms) | Frame p95 (ms) | Dropped / frames | Max frame (ms) | Peak RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tauri v2 + WebKitGTK | 1 | 93 | 289.2 | 17 | 18 | 1 / 241 | 39 | 450.28 |
| Tauri v2 + WebKitGTK | 2 | 99 | 292.909 | 17 | 17 | 4 / 241 | 42 | 444.39 |
| Tauri v2 + WebKitGTK | 3 | 96 | 284.448 | 17 | 19 | 2 / 241 | 41 | 443.09 |
| System WebKitGTK (MiniBrowser) | 1 | 99 | n/a | 17 | 17 | 1 / 241 | 41 | 497.9 |
| System WebKitGTK (MiniBrowser) | 2 | 95 | n/a | 17 | 17 | 3 / 242 | 44 | 488.66 |
| System WebKitGTK (MiniBrowser) | 3 | 97 | n/a | 17 | 17 | 3 / 241 | 46 | 487.44 |
| Playwright Chromium headless | 1 | 44.4 | n/a | 16.7 | 16.8 | 0 / 241 | 16.8 | 444.98 |
| Playwright Chromium headless | 2 | 41.8 | n/a | 16.7 | 16.7 | 0 / 241 | 16.8 | 434.7 |
| Playwright Chromium headless | 3 | 43.1 | n/a | 16.7 | 16.7 | 0 / 241 | 16.8 | 431.59 |

Summary by engine (median of the three runs in `results/measurements.json`):

| Engine | First render median | Launch→render median | Frame median / p95 | Dropped median | Peak RSS median |
|---|---:|---:|---|---:|---:|
| Tauri v2 + WebKitGTK | 96 ms | 289.2 ms | 17 / 18 ms | 2 | 444.39 MiB |
| System WebKitGTK | 97 ms | n/a | 17 / 17 ms | 3 | 488.66 MiB |
| Playwright Chromium headless | 43.1 ms | n/a | 16.7 / 16.7 ms | 0 | 434.7 MiB |

### Before vs after redesign

Original spike (`results/before/measurements.json`) vs current code (`results/measurements.json`), median across 3 fresh runs (ranges in parentheses):

| Engine / metric | Before | After |
|---|---|---|
| Tauri first render | 92 ms (88–92) | 96 ms (93–99) |
| Tauri launch→render | 277.754 ms (272.343–282.811) | 289.2 ms (284.448–292.909) |
| Tauri frame median / p95 | 17 / 17 ms (17–18) | 17 / 18 ms (17–19) |
| Tauri dropped frames | 1 of 241 (1–3) | 2 of 241 (1–4) |
| Tauri max frame | 35 ms (31–35) | 41 ms (39–42) |
| Tauri peak RSS | 429.29 MiB (426.5–430.89) | 444.39 MiB (443.09–450.28) |
| WebKitGTK first render | 92 ms (90–98) | 97 ms (95–99) |
| WebKitGTK frame median / p95 | 17 / 17 ms | 17 / 17 ms |
| WebKitGTK dropped frames | 1 of 241 (1–2) | 3 of 241–242 (1–3) |
| WebKitGTK max frame | 36 ms (32–36) | 44 ms (41–46) |
| WebKitGTK peak RSS | 472.79 MiB (471.5–473.94) | 488.66 MiB (487.44–497.9) |
| Chromium first render | 40.5 ms (34.4–42.5) | 43.1 ms (41.8–44.4) |
| Chromium frame median / p95 | 16.7 / 16.8 ms | 16.7 / 16.7 ms |
| Chromium dropped frames | 0 of 241 | 0 of 241 |
| Chromium peak RSS | 418.93 MiB (409.36–427.29) | 434.7 MiB (431.59–444.98) |

**Performance conclusion:** Tauri's median frame time is unchanged (17 ms), p95 is within 1 ms (18 vs 17 median; 19 max vs 18 max), dropped frames remain only 1–4 isolated frames per 241-frame run, and first render/layout adds ~4–5 ms; RSS increases by ~15 MiB (~3.5%) from the richer shapes/routes/labels. System WebKitGTK keeps 17 ms median/p95 with 1–3 dropped frames (max 41–46 ms); Chromium remains steady at 16.7–16.8 ms and 0 drops. No sustained jank appeared, so Tauri performance stays within the original spike envelope. Chromium's flat 16.7–16.8 ms intervals come from its headless shell's synthetic 60 Hz pacing; Tauri and system WebKitGTK share the real WebKitGTK compositor.

Security/resource check evidence in the raw file: every run recorded `canvasCount: 0`; WebKitGTK/Chromium resource entries were only `http://127.0.0.1:4173/assets/index-*.css`, `http://127.0.0.1:4173/assets/index-*.js` (plus favicon on WebKitGTK), and Chromium recorded no remote requests; Tauri's resource timing list was empty (custom scheme), and the built `dist/` contains only local `/assets/` references with the strict CSP in `src-tauri/tauri.conf.json`. UI checks for run 1 in all three engines all pass and confirm exactly one marker per scene, arrow-key stepping, Previous/Next buttons and ordered step captions.

## Screenshots

New screenshots (`results/screenshots/`): 20 small palette PNGs (~40–74 KB each, 1100 px wide), captured from the real Tauri app window via WebDriver and from system WebKitGTK MiniBrowser via WebDriver at every step of every scene. The original screenshots are preserved in `results/before/screenshots/` with the same naming. Full paths are listed in `results/measurements.json` (current) and `results/before/measurements.json`.

- Tauri (current):
  - `results/screenshots/tauri/gpio-step-1.png`, `gpio-step-2.png`, `gpio-step-3.png`, `gpio-step-4.png`
  - `results/screenshots/tauri/maths-step-1.png`, `maths-step-2.png`, `maths-step-3.png`
  - `results/screenshots/tauri/lab-step-1.png`, `lab-step-2.png`, `lab-step-3.png`
- System WebKitGTK (current; substituting for the unavailable Playwright WebKit screenshots):
  - `results/screenshots/webkitgtk/gpio-step-1.png`, `gpio-step-2.png`, `gpio-step-3.png`, `gpio-step-4.png`
  - `results/screenshots/webkitgtk/maths-step-1.png`, `maths-step-2.png`, `maths-step-3.png`
  - `results/screenshots/webkitgtk/lab-step-1.png`, `lab-step-2.png`, `lab-step-3.png`
- Before screenshots (original spike): `results/before/screenshots/tauri/` and `results/before/screenshots/webkitgtk/` contain the same ten `gpio-step-*`, `maths-step-*`, `lab-step-*` files per engine.

Tauri screenshots were first captured at 2200×1600 (device pixel ratio 2) and downscaled to 1100 px wide with Pillow to keep the committed PNGs small; WebKitGTK captures were processed the same way.

## Problems found

- **Playwright WebKit unavailable on Fedora 45 (tooling blocker, not Tauri):** missing Ubuntu sonames listed above meant bundled WebKit could not start; no Fedora dnf provider exists. Worked around by using system WebKitGTK via `WebKitWebDriver` with the maintainer's approval. CI will need a supported Playwright WebKit OS/container or a system WebKitGTK driver for WebKit coverage on Fedora.
- **Fixed in this redesign:** process-order layout, tile/edge crossings, overlapping edge labels, clipped/floating tiles, ambiguous relation direction, uniform slabs, weak step focus, and repeated AI markers. All new screenshots show entities inside the padded plane, routed edges behind tiles with token-defined relation styles, only current-step new relation labels, per-step highlight/dim, and one AI marker per scene.
- **Remaining visual limits:** the label placer is a deterministic heuristic; in dense future scenes it can still choose a partly overlapping fallback if every candidate collides (current three scenes do not). The first step of a scene with many introduced entities (lab step 1) shows several accent rings at once, which is visually busy though faithful to "highlight what this step adds". These are layout polish items for the product viewer, not WebKitGTK/Tauri failures.
- **Wayland issues:** none observed in the `XDG_SESSION_TYPE=wayland` / `WAYLAND_DISPLAY=wayland-1` session; both Tauri and MiniBrowser loaded, animated, accepted keyboard/button input, and could be screenshotted. No `GDK_BACKEND` override was used.
- **Fonts with Vietnamese marks:** all Vietnamese UI labels and scene text (e.g. `Chương trình`, `Giải phương trình bậc hai`, `Do AI tạo, chưa kiểm chứng`) rendered with correct stacked marks and no missing glyphs or clipping in both Tauri and WebKitGTK. This spike relies on system Noto Sans/DejaVu Sans; the product viewer must bundle fonts as `docs/rules/frontend.md` requires.
- **Frame pacing:** Tauri had 1–4 frames over the 25.5 ms threshold per 241-frame run (max 39–42 ms) and system WebKitGTK 1–3 (max 41–46 ms), slightly more than before but still isolated; there was no sustained jank, no canvas/WebGL needed, and Chromium stayed steady at 16.7–16.8 ms.
- **Memory:** Tauri totals ~443–450 MiB, dominated by the WebKit web child process (~286–293 MiB) plus the ~157 MiB main process; standalone MiniBrowser adds ~42–58 MiB more main-process overhead. This is unchanged in character from the original spike; `docs/BACKLOG.md` records that the real viewer should watch and budget memory use.

## Raw artifacts and reproducibility

- `results/measurements.json` — current run: system metadata, measurement definitions, all 9 runs with raw `frameIntervalsMs`, per-run first render, dropped counts, memory peaks/process lists, resource/canvas checks and UI interaction checks, engine summaries, and screenshot list.
- `results/before/measurements.json` and `results/before/screenshots/` — preserved original spike run/screenshots used for the before/after comparison.
- `results/screenshots/` — 20 new PNG screenshots described above.
- `src/data/scenes.json` — normalized three-scene input extracted from the committed recorded fixtures.
- `scripts/extract-scenes.mjs`, `scripts/measure.mjs`, `scripts/shrink_png.py` — extraction, measurement and screenshot sizing harnesses.
- `src/`, `src-tauri/` — React/TypeScript/Vite/Motion viewer and Tauri v2 shell.
