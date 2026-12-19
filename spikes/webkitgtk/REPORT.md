# WebKitGTK / Tauri scene spike

Throwaway experiment: can isometric 2.5D scenes drawn with SVG and CSS transforms run smoothly in Tauri on the reference machine (ThinkPad X13 Gen 6, Fedora 45, KDE Plasma Wayland)? This is not product UI; it lives only in `spikes/webkitgtk/`.

## Verdict

**Tauri is good enough.** After the final isometric-projection round, Tauri v2 renders all three recorded scenes at a 17 ms median and 17–18 ms 95th-percentile frame interval while stepping through every step. Each ~4.05 s run had 2–4 isolated frames over the 1.5× idle threshold (max 35–45 ms), with 101–106 ms in-page first render and 293.2–294.8 ms cold process launch to first render. Tauri's frame pacing stays close to the two earlier rounds and inside the original spike's p95 range (17–18 ms); first render is ~12 ms slower and peak RSS is ~453 MiB (about +24 MiB over the original spike, slightly below the flat-redesign round) from the projected shapes, routed edges and labels. That is below standalone system WebKitGTK's median 505.15 MiB and close to headless Chromium's 426.51 MiB. No Wayland, rendering, crossing, tile-grazing, detached-arrow, label-collision, or Vietnamese glyph failures appeared in the final checks. Electron is not needed for this scene approach.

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

The extractor normalizes the legacy recorded v1 scenes to the v2 shape used by the spike (no scene/relation/step provenance; entity provenance retained) and commits the result as `src/data/scenes.json`. `npm run measure` starts `vite preview` on `127.0.0.1:4173`, drives `tauri-driver` + `WebKitWebDriver`, `WebKitWebDriver` + system MiniBrowser, and Playwright Chromium, writes raw numbers to `results/measurements.json`, and writes the current PNGs under `results/screenshots/`. Earlier rounds are preserved under `results/before/` (original flat-slab spike) and `results/round2/` (flat-grid redesign with layered depth tiles).

## Before/after across rounds

### Round 1 — original spike (`results/before/`, commit `2fc0d5d`)

Screenshots showed eight problems: process order ignored, edges crossing/passing through tiles, labels overlapping tiles/edges, clipped/floating tiles, ambiguous relation direction, uniform slabs, weak step focus, and the AI marker repeated on every step. Original measurements are in `results/before/measurements.json`.

### Round 2 — layering, routing, shapes and highlight (`results/round2/`, commit `3d32c48`)

Introduced deterministic introduction-step layers, obstacle-aware flat routing with crossing/overlap penalties and actual-scene tests for zero perpendicular crossings and no non-endpoint tile intersections, collision-free labels only for current-step new relations, a fitted padded plane and viewBox, token-defined direction/line/arrowhead styles per core relation kind (`depends_on` reverse), six rounded core shapes inherited via the core parent, current-step highlight/dim, and a single AI marker per scene. Round 2 measurements and screenshots are preserved in `results/round2/`.

### Round 3 — isometric projection and depth (current code, this round)

The redesign fixed readability but lost the isometric 2.5D look: the plane was a flat top-down rectangle and tiles barely had depth. This round keeps the layered layout, obstacle-aware routing and label placement, and moves the whole scene onto one isometric projection:

1. **One isometric transform:** layout/routing are computed on a flat orthogonal ground grid (`src/layout.ts`), then the plane, tile footprints, routes and arrowhead tips/directions are projected through `projectFlatPoint` (`x = (X - Y)·0.8660`, `y = (X + Y)·0.5`) defined from tokens in `src/shapes.ts`. Grid-aligned routes become ±30° isometric diagonals; a test asserts every projected route segment has slope `±tan(30°)`. The projection is affine and invertible, so the flat no-crossing and tile-clearance guarantees carry over: actual-scene tests now assert zero perpendicular crossings and no projected route segment intersecting a non-endpoint projected tile footprint on the projected geometry.
2. **Real isometric depth:** tiles have a projected top face elevated 12 px over a projected base silhouette (side faces filled in the kind's side colour). The base plane is a projected rounded slab with 14 px thickness (bottom silhouette + top face); all content stays inside its projected polygon. Definitions use the flat ground grid and project the whole scene when drawing; node labels remain upright screen text so they stay readable.
3. **Friendlier shapes:** `item` is a rounded isometric box/cube; `container` an open rounded tray; `actor` a rounded cylinder; `data` a rounded hexagon card with the small dash marks removed; `location` a rounded octagon badge; `event` replaced the spiky starburst with a friendly rounded capsule/lozenge. Profile kinds use their core parent's shape.
4. **Softer highlight:** the selection ellipse/rings are removed. Current-step additions lift slightly (`translateY(-4px) scale(1.03)`) and get an accent outline stroke on the tile shape (plus full opacity); earlier nodes dim to 0.62 and edges to 0.34; future elements are hidden. Only transform and opacity animate.
5. **Labels next to their own edge:** labels are still rendered only for current-step new relations, wrapped to at most 12 chars with a surface halo. Placement is now a deterministic 2D screen-space search within 55 px of the edge's own projected polyline, rejecting candidates outside the projected plane, or overlapping a projected tile footprint, another label, or any projected route segment. All seven GPIO labels in the layout are 17.9–37.3 px from their own edge; a test asserts `<= relationLabelMaxDistance (55 px)` and zero collisions on the projected geometry. (The prior round's perpendicular-only candidate search could push tight-channel labels far away or leave them unplaced after projection.)
6. **Fitted spacing for projection:** flat layer/row pitches are derived deterministically per scene to keep the projected viewBox within the target width while allocating extra row spacing when a scene has relation labels; tile footprint/plane padding keeps the fitted plane around content. This is a spike heuristic (see carryover/redesign below).

### Scene-level AI marker rule

The maintainer approved and applied the one-line `docs/rules/security.md` change:

`- Every non-source block and every scene shows its AI marker (once per scene, covering its non-source elements and steps). A test must fail if one is displayed without it.`

## What the spike draws

- **Scene components:** `src/SceneView.tsx` renders one SVG. Entity shapes come from `EntityShape.tsx` (flat coordinates projected by `shapes.ts`); relation edges use token styles and projected route polylines; arrowheads are placed at projected route endpoints with projected tangent direction. No WebGL, no canvas, no three.js; `canvasCount` is 0 in every measured run.
- **Animation:** only `transform` and `opacity`. SVG node/relation groups use CSS transitions on transform/opacity; the step caption uses Motion animating opacity and a small `y` transform; `prefers-reduced-motion` disables transitions. No filters, blur, shadows or layout properties are animated.
- **Layout/routing/projection:** pure deterministic `layoutScene` in `src/layout.ts` computes introduction layers on the flat grid, flat A* routing with crossing/overlap penalties, footprint-boundary trimming, one isometric projection, projected plane/footprints, arrow geometry and label placement. `src/layout.test.ts` has 6 tests including all three recorded scenes on projected geometry.
- **Interaction and text:** Previous/Next buttons and ArrowLeft/ArrowRight stepping (plus clickable step list) are verified by the measurement harness in Tauri, WebKitGTK, and Chromium. Current step caption and ordered step-caption list provide the text alternative. The localized marker is exactly `AI-generated, unverified` for English and `Do AI tạo, chưa kiểm chứng` for Vietnamese, shown once per scene.
- **Security:** React text nodes only for all model strings (no `dangerouslySetInnerHTML`); no remote resources, fonts, or URLs; strict Tauri CSP with no remote origins and no inline scripts; empty capability permissions (`capabilities/default.json`); the only custom Rust command returns remaining startup time for the in-app measurement. Motion/React/API packages are bundled by Vite.
- **Tokens/strings:** `src/tokens.ts` is the token source (colors, kind palettes, relation styles, line patterns, projection coefficients, flat layout pitches, padding/depth, opacity, motion, type) and feeds CSS variables via `src/styles.ts`; UI strings and both AI markers live in `src/strings.ts`. Tailwind/shadcn were not added because the approved stack list named Vite/React/TypeScript/Motion/Tauri (and Playwright for tests); this throwaway spike uses tokens as CSS variables directly. System Noto Sans / DejaVu Sans fonts were used; bundling fonts is left for the product UI.

## Measurement method

Definitions are also stored in `results/measurements.json` under `definition`:

- **Time to first render:** `performance.now()` at the first `requestAnimationFrame` callback after the initial scene DOM commit, measured from the page's navigation `timeOrigin`. Tauri additionally reports **launch → first render**: milliseconds from a Rust `Instant` captured at app startup to the first-render `startup_elapsed_ms` IPC call. All engines use viewport 1100×800; Tauri and system WebKitGTK run at devicePixelRatio 2, headless Chromium at 1.
- **Frame times while stepping:** each run automatically visits every step of all three scenes (GPIO 4, maths 3, lab 3); the page records every `requestAnimationFrame` delta across the animated transitions and dwell periods (~4.05 s, 239–241 intervals per run). Median is the middle interval; 95th percentile is nearest-rank (`sorted[ceil(0.95*n)-1]`).
- **Dropped frames:** intervals greater than 1.5× the median idle rAF interval measured over 30 idle frames before stepping (threshold 25.5 ms for Tauri/WebKitGTK with 17 ms nominal, 25.05 ms for Chromium with 16.7 ms nominal).
- **Memory:** peak summed `VmRSS` of the engine's root app process plus all descendant processes sampled every 100 ms during the stepping benchmark. Tauri and WebKitGTK include the WebKit web/network child processes; Chromium includes the headless shell process tree. Values are in MiB.
- **Repetitions:** each engine was launched fresh three times; each run measured time to first render, frame times/drops, and memory. Raw per-run `frameIntervalsMs`, resource checks, Chromium request lists (`requests`/`remoteRequests`), UI interaction checks, and summary statistics are in `results/measurements.json` (current), with earlier rounds in `results/before/measurements.json` and `results/round2/measurements.json`.

## Measurements

Current isometric round, exact values from `results/measurements.json` (measuredAt `2026-12-19T20:54:50.733Z`):

| Engine | Run | First render (ms) | Launch→render (ms) | Frame median (ms) | Frame p95 (ms) | Dropped / frames | Max frame (ms) | Peak RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tauri v2 + WebKitGTK | 1 | 101 | 294.685 | 17 | 17 | 3 / 240 | 45 | 460.57 |
| Tauri v2 + WebKitGTK | 2 | 106 | 294.777 | 17 | 17 | 4 / 241 | 35 | 453.41 |
| Tauri v2 + WebKitGTK | 3 | 104 | 293.215 | 17 | 18 | 2 / 240 | 44 | 452.41 |
| System WebKitGTK (MiniBrowser) | 1 | 104 | n/a | 17 | 17 | 1 / 241 | 42 | 505.15 |
| System WebKitGTK (MiniBrowser) | 2 | 101 | n/a | 17 | 17 | 5 / 239 | 46 | 498.11 |
| System WebKitGTK (MiniBrowser) | 3 | 101 | n/a | 17 | 17 | 6 / 239 | 45 | 511.3 |
| Playwright Chromium headless | 1 | 49 | n/a | 16.7 | 16.7 | 0 / 241 | 16.8 | 439.72 |
| Playwright Chromium headless | 2 | 40.8 | n/a | 16.7 | 16.8 | 0 / 241 | 16.8 | 424.6 |
| Playwright Chromium headless | 3 | 45.6 | n/a | 16.7 | 16.7 | 0 / 241 | 16.8 | 426.51 |

Summary by engine (median of the three runs in `results/measurements.json`):

| Engine | First render median | Launch→render median | Frame median / p95 | Dropped median | Peak RSS median |
|---|---:|---:|---|---:|---:|
| Tauri v2 + WebKitGTK | 104 ms | 294.685 ms | 17 / 17 ms (p95 range 17–18) | 3 | 453.41 MiB |
| System WebKitGTK | 101 ms | n/a | 17 / 17 ms | 5 | 505.15 MiB |
| Playwright Chromium headless | 45.6 ms | n/a | 16.7 / 16.7 ms (p95 range 16.7–16.8) | 0 | 426.51 MiB |

### Before/after/after comparison across the three rounds

Median across 3 fresh runs (ranges in parentheses); raw files are `results/before/measurements.json`, `results/round2/measurements.json`, and `results/measurements.json`:

| Engine / metric | Original spike (round 1) | Flat redesign (round 2) | Isometric round 3 (current) |
|---|---|---|---|
| Tauri first render | 92 ms (88–92) | 105 ms (104–106) | 104 ms (101–106) |
| Tauri launch→render | 277.754 ms (272.343–282.811) | 295.355 ms (292.037–304.37) | 294.685 ms (293.215–294.777) |
| Tauri frame median / p95 | 17 / 17 ms (17–18) | 17 / 18 ms (18–18) | 17 / 17 ms (17–18) |
| Tauri dropped frames | 1 of 241 (1–3) | 2 of 239–241 (1–3) | 3 of 240–241 (2–4) |
| Tauri max frame | 35 ms (31–35) | 42 ms (40–45) | 44 ms (35–45) |
| Tauri peak RSS | 429.29 MiB (426.5–430.89) | 454.69 MiB (454.07–458.54) | 453.41 MiB (452.41–460.57) |
| WebKitGTK first render | 92 ms (90–98) | 103 ms (101–107) | 101 ms (101–104) |
| WebKitGTK frame median / p95 | 17 / 17 ms | 17 / 18 ms (17–19) | 17 / 17 ms |
| WebKitGTK dropped frames | 1 of 241 (1–2) | 7 of 240–241 (1–7) | 5 of 239–241 (1–6) |
| WebKitGTK max frame | 36 ms (32–36) | 43 ms (41–47) | 45 ms (42–46) |
| WebKitGTK peak RSS | 472.79 MiB (471.5–473.94) | 498.64 MiB (498.58–504.89) | 505.15 MiB (498.11–511.3) |
| Chromium first render | 40.5 ms (34.4–42.5) | 47.8 ms (37–48.9) | 45.6 ms (40.8–49) |
| Chromium frame median / p95 | 16.7 / 16.8 ms (16.7–16.8) | 16.7 / 16.8 ms (16.7–16.8) | 16.7 / 16.7 ms (16.7–16.8) |
| Chromium dropped frames | 0 of 241 | 0 of 241 | 0 of 241 |
| Chromium peak RSS | 418.93 MiB (409.36–427.29) | 434.87 MiB (430.24–444.87) | 426.51 MiB (424.6–439.72) |

**Performance conclusion:** Tauri's isometric round stays close to round 2 and inside the original frame-pacing envelope: median 17 ms unchanged, p95 17–18 ms (original p95 range 17–18; round 2 was 18), and 2–4 isolated dropped frames per 240–241-frame run (original 1–3; round 2 1–3). First render median 104 ms is ~1 ms faster than round 2 and ~12 ms above the original; peak RSS median 453.41 MiB is ~1.3 MiB below round 2 and ~24 MiB (~5.6%) above the original. Max isolated frame is 44 ms median (range 35–45) vs 42 in round 2 and 35 in the original. System WebKitGTK keeps median 17 ms and p95 17 ms (better than round 2's 17–19), with 1–6 dropped frames (round 2 1–7; original 1–2) and max 42–46 ms. Chromium stays steady at 16.7–16.8 ms with 0 drops. No sustained jank appeared. Chromium's flat 16.7–16.8 ms intervals come from its headless shell's synthetic 60 Hz pacing; Tauri and system WebKitGTK share the real WebKitGTK compositor.

Security/resource check evidence in the raw file: every run recorded `canvasCount: 0`; WebKitGTK/Chromium resource entries were only `http://127.0.0.1:4173/assets/index-*.css`, `http://127.0.0.1:4173/assets/index-*.js` (plus favicon on WebKitGTK); Chromium's persisted `requests` list contains only local preview URLs and `remoteRequests: []`; Tauri's resource timing list was empty (custom scheme), and the built `dist/` contains only local `/assets/` references with the strict CSP in `src-tauri/tauri.conf.json`. UI checks for run 1 in all three engines all pass and confirm exactly one marker per scene, arrow-key stepping, Previous/Next buttons and ordered step captions.

## Screenshots

Current screenshots (`results/screenshots/`): 20 small palette PNGs (41,914–72,677 bytes, ~41–71 KiB each, 1100 px wide), captured from the real Tauri app window via WebDriver and from system WebKitGTK MiniBrowser via WebDriver at every step of every scene. Earlier rounds are preserved in `results/round2/screenshots/` (flat redesign) and `results/before/screenshots/` (original spike). Full paths are listed in the corresponding `measurements.json` files.

- Tauri (current):
  - `results/screenshots/tauri/gpio-step-1.png`, `gpio-step-2.png`, `gpio-step-3.png`, `gpio-step-4.png`
  - `results/screenshots/tauri/maths-step-1.png`, `maths-step-2.png`, `maths-step-3.png`
  - `results/screenshots/tauri/lab-step-1.png`, `lab-step-2.png`, `lab-step-3.png`
- System WebKitGTK (current; substituting for the unavailable Playwright WebKit screenshots):
  - `results/screenshots/webkitgtk/gpio-step-1.png`, `gpio-step-2.png`, `gpio-step-3.png`, `gpio-step-4.png`
  - `results/screenshots/webkitgtk/maths-step-1.png`, `maths-step-2.png`, `maths-step-3.png`
  - `results/screenshots/webkitgtk/lab-step-1.png`, `lab-step-2.png`, `lab-step-3.png`
- Previous rounds: `results/round2/screenshots/{tauri,webkitgtk}/` and `results/before/screenshots/{tauri,webkitgtk}/` contain the same ten `gpio-step-*`, `maths-step-*`, `lab-step-*` files per engine.

Tauri screenshots were first captured at 2200×1600 (device pixel ratio 2) and downscaled to 1100 px wide with Pillow to keep the committed PNGs small; WebKitGTK captures were processed the same way.

## Problems found

- **Playwright WebKit unavailable on Fedora 45 (tooling blocker, not Tauri):** missing Ubuntu sonames listed above meant bundled WebKit could not start; no Fedora dnf provider exists. Worked around by using system WebKitGTK via `WebKitWebDriver` with the maintainer's approval. CI will need a supported Playwright WebKit OS/container or a system WebKitGTK driver for WebKit coverage on Fedora.
- **Fixed across the three rounds:** process-order layout; tile/edge crossings; overlapping edge labels; clipped/floating tiles; ambiguous relation direction; uniform slabs; weak step focus; repeated AI markers; detached arrows; and in this round the lost isometric look (projected plane/tiles/routes/arrowheads), real tile depth, spiky event shape (now rounded capsule), hexagon dash marks, selection ellipse (now lift + accent outline), and far/floating edge labels (now 17.9–37.3 px from their own edge in GPIO with a 55 px cap). Projected geometry tests assert zero edge crossings, zero route/non-endpoint-tile intersections, zero label-versus-tile/label/edge collisions, labels within max distance, and zero arrow detachment.
- **Remaining visual limits:** long node labels can overhang small projected top faces (for example `200 mL of room-temperature water` and `starting temperature of each cup` in the lab scene); the projection makes the rectangular ground plane a wide diamond with empty corner area; the flat spacing heuristic is tuned to the 840 px spike viewBox and should be generalized; arrow trimming uses conservative footprint hulls and can leave small corner gaps; the `data` hexagon is intentionally plain in this round. These are product-layout/visual-design items, not WebKitGTK/Tauri failures.
- **Wayland issues:** none observed in the `XDG_SESSION_TYPE=wayland` / `WAYLAND_DISPLAY=wayland-1` session; both Tauri and MiniBrowser loaded, animated, accepted keyboard/button input, and could be screenshotted. No `GDK_BACKEND` override was used.
- **Fonts with Vietnamese marks:** all Vietnamese UI labels and scene text (e.g. `Chương trình`, `Giải phương trình bậc hai`, `Do AI tạo, chưa kiểm chứng`) rendered with correct stacked marks and no missing glyphs or clipping in both Tauri and WebKitGTK. This spike relies on system Noto Sans/DejaVu Sans; the product viewer must bundle fonts as `docs/rules/frontend.md` requires.
- **Frame pacing:** Tauri had 2–4 frames over the 25.5 ms threshold per 240–241-frame run (max 35–45 ms); system WebKitGTK had 1–6 (max 42–46 ms); Chromium stayed steady at 16.7–16.8 ms with 0 drops. No sustained jank and no canvas/WebGL needed.
- **Memory:** Tauri totals ~452–461 MiB, dominated by the WebKit web child process (~295–303 MiB) plus the ~157 MiB main process; standalone MiniBrowser typically adds ~42 MiB more main-process overhead (one WebKitGTK run peaked 213.5 MiB main). This is ~24 MiB above the original spike (~5.6%); `docs/BACKLOG.md` records that the real viewer should watch and budget memory use.

## Carryover into the real viewer vs redesign next

**Carry over:** the pure flat-grid layered layout (`entityOrderByLayer`, layer/row ordering); obstacle-aware A* routing with turn/crossing/overlap penalties and footprint-boundary trimming; the single affine isometric projection defined once in tokens/shapes (`projectFlatPoint`), applied consistently to plane, tile footprints, routes and arrowhead geometry; projected top-face + visible-side-face tile architecture and plane slab; the distinct core entity shape family mapped through profile parents; the seven token-defined relation styles (direction/line/arrowhead) and screen arrows at projected endpoints; the flat helper library (`flatRoundedRectPoints`, `flatRoundedPolygonPoints`, `flatCirclePoints`, `convexHull`, projection/translation/path helpers); upright screen labels with deterministic collision-free placement only for current-step new relations; projected-geometry regression tests; and the tokens/strings file split.

**Redesign before product UI:** generalize the flat spacing/plane fitting (replace the 840 px spike target heuristic with real UI budgets and proper content-fit plane shape); design node-label typography/plaques so long labels sit cleanly within projected tiles using bundled Vietnamese fonts; make label placement account for active-step rAF/DOM constraints or a product-quality near-edge label solver; polish shape family proportions/highlight focus-visible states/soft glow using design tokens; do shape-aware arrow clipping rather than conservative footprint hulls; add resizable layout/virtualization and keyboard focus steps; and keep the memory/font-bundling and Fedora-compatible WebKit CI work on the product checklist.

## Raw artifacts and reproducibility

- `results/measurements.json` — current isometric round: system metadata, measurement definitions, all 9 runs with raw `frameIntervalsMs`, per-run first render, dropped counts, memory peaks/process lists, resource/canvas checks, Chromium request lists and UI interaction checks, engine summaries, and screenshot list.
- `results/round2/measurements.json` and `results/round2/screenshots/` — preserved round-2 flat-redesign run/screenshots.
- `results/before/measurements.json` and `results/before/screenshots/` — preserved original spike run/screenshots.
- `results/screenshots/` — 20 new projected-isometric PNG screenshots described above.
- `src/data/scenes.json` — normalized three-scene input extracted from the committed recorded fixtures.
- `scripts/extract-scenes.mjs`, `scripts/measure.mjs`, `scripts/shrink_png.py` — extraction, measurement and screenshot sizing harnesses.
- `src/`, `src-tauri/` — React/TypeScript/Vite/Motion viewer and Tauri v2 shell.
