# WebKitGTK / Tauri scene spike

Throwaway experiment: can isometric 2.5D scenes drawn with SVG and CSS transforms run smoothly in Tauri on the reference machine (ThinkPad X13 Gen 6, Fedora 45, KDE Plasma Wayland)? This is not product UI; it lives only in `spikes/webkitgtk/`.

## Verdict

**Tauri is good enough.** On this machine Tauri v2 rendered all three recorded scenes at a 17 ms median frame interval and a 17–18 ms 95th percentile while stepping through every step. Each ~4.05 s run had only 1–3 isolated frames over the 1.5× idle threshold (max 31–35 ms), essentially matching standalone system WebKitGTK (17 ms median, 17 ms p95, 1–2 over threshold). Time to first render inside the page was 88–92 ms (median 92 ms); cold process start to first render was 272–283 ms. No Wayland, rendering, or Vietnamese glyph failures appeared. Tauri memory was 426.5–430.9 MiB summed over the app and WebKit child processes (median 429.29 MiB), slightly below standalone WebKitGTK (471.5–473.94 MiB) and in the same range as headless Chromium (409.36–427.29 MiB). Electron is not needed for this scene approach.

Constraints to carry into the real viewer (normal `docs/rules/frontend.md` rules, not Tauri blockers): keep animation to `transform` and `opacity` with simple SVG components; bundle a Vietnamese-capable font because this spike used system Noto Sans; keep scene/label layout work bounded by the configured scene limits; and plan a WebKit test path that does not depend on Playwright's bundled Linux WebKit on Fedora (see setup problem below).

## Scope and deviation

The approved scope was a new `spikes/webkitgtk/` experiment using Node/Vite/React/TypeScript/Motion/Tauri v2, measuring Tauri plus Playwright WebKit and Chromium. The same page also had to load three real recorded scenes: GPIO, maths (04), and lab (06).

**Playwright WebKit could not launch on this Fedora 45 machine.** Playwright's bundled WebKit 2413 MiniBrowser requires Ubuntu sonames that Fedora 45 does not ship: `libicudata.so.74`, `libicuuc.so.74`, `libicui18n.so.74`, `libjpeg.so.8`, and `libcrypto.so.3`. Fedora 45 has ICU 78, libjpeg 62, and OpenSSL 4, and `dnf` has no packages providing those sonames, so there was no `sudo dnf install` command that would have fixed it. After reporting this block, the maintainer chose to **skip Playwright WebKit and compare Tauri WebKitGTK against system WebKitGTK via `WebKitWebDriver` plus Playwright Chromium**, with the deviation recorded here. No Ubuntu libraries were downloaded or installed.

All other work stayed inside `spikes/webkitgtk/` (plus the root `.gitignore` entries and repository docs/task notes).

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

The extractor normalizes the legacy recorded v1 scenes to the v2 shape used by the spike (no scene/relation/step provenance; entity provenance retained) and commits the result as `src/data/scenes.json`. `npm run measure` starts `vite preview` on `127.0.0.1:4173`, drives `tauri-driver` + `WebKitWebDriver`, `WebKitWebDriver` + system MiniBrowser, and Playwright Chromium, writes raw numbers to `results/measurements.json`, and writes the PNGs under `results/screenshots/`.

## What the spike draws

- **Scene components:** `src/SceneView.tsx` renders a single SVG. Every profile entity kind (file, tool, process, register, device, symbol, …) maps to its core parent (`item`, `container`, `actor`, `data`, `location`, `event`) through `src/vocabulary.ts` and is drawn by one generic isometric block component using tokens per core kind. Relations map to core relation kinds and are drawn as SVG curves with arrowheads. No WebGL, no canvas, no three.js; `canvasCount` is 0 in every measured run.
- **Animation:** only `transform` and `opacity`. SVG node/edge groups use CSS transitions on transform/opacity; the step caption uses Motion animating opacity and a small `y` transform; `prefers-reduced-motion` disables transitions. No filters, blur, shadows or layout properties are animated.
- **Layout:** pure deterministic `layoutScene` in `src/layout.ts` places entities on a 4-column isometric grid and computes relation curves/arrows; unit-tested in `src/layout.test.ts`.
- **Interaction and text:** Previous/Next buttons and ArrowLeft/ArrowRight stepping (plus clickable step list), all verified by the measurement harness in Tauri, WebKitGTK, and Chromium. Current step caption and ordered step-caption list provide the text alternative. The localized marker is exactly `AI-generated, unverified` for English and `Do AI tạo, chưa kiểm chứng` for Vietnamese, shown on scene captions, current step captions, and every step list item; entities with non-source provenance would also show it.
- **Security:** React text nodes only for all model strings (no `dangerouslySetInnerHTML`); no remote resources, fonts, or URLs; strict Tauri CSP with no remote origins and no inline scripts; empty capability permissions (`capabilities/default.json`); the only custom Rust command returns remaining startup time for the in-app measurement. Motion/React/API packages are bundled by Vite.
- **Tokens/strings:** `src/tokens.ts` is the token source and feeds CSS variables via `src/styles.ts`; UI strings and both AI markers live in `src/strings.ts`. Tailwind/shadcn were not added because the approved stack list named Vite/React/TypeScript/Motion/Tauri (and Playwright for tests); this throwaway spike uses tokens as CSS variables directly. System Noto Sans / DejaVu Sans fonts were used; bundling fonts is left for the product UI.

## Measurement method

Definitions are also stored in `results/measurements.json` under `definition`:

- **Time to first render:** `performance.now()` at the first `requestAnimationFrame` callback after the initial scene DOM commit, measured from the page's navigation `timeOrigin`. Tauri additionally reports **launch → first render**: milliseconds from a Rust `Instant` captured at app startup to the first-render `startup_elapsed_ms` IPC call. Both engines use viewport 1100×800; Tauri and system WebKitGTK run at devicePixelRatio 2, headless Chromium at 1.
- **Frame times while stepping:** each run automatically visits every step of all three scenes (GPIO 4, maths 3, lab 3); the page records every `requestAnimationFrame` delta across the animated transitions and dwell periods (~4.05 s, 241 intervals per run). Median is the middle interval; 95th percentile is nearest-rank (`sorted[ceil(0.95*n)-1]`).
- **Dropped frames:** intervals greater than 1.5× the median idle rAF interval measured over 30 idle frames before stepping (threshold 25.5 ms for Tauri/WebKitGTK with 17 ms nominal, 25.05 ms for Chromium with 16.7 ms nominal).
- **Memory:** peak summed `VmRSS` of the engine's root app process plus all descendant processes sampled every 100 ms during the stepping benchmark. Tauri and WebKitGTK include the WebKit web/network child processes; Chromium includes the headless shell process tree. Values are in MiB.
- **Repetitions:** each engine was launched fresh three times; each run measured time to first render, frame times/drops, and memory. Raw per-run `frameIntervalsMs`, resource checks, UI interaction checks, and summary statistics are in `results/measurements.json`.

## Measurements

Exact values from `results/measurements.json`:

| Engine | Run | First render (ms) | Launch→render (ms) | Frame median (ms) | Frame p95 (ms) | Dropped / frames | Max frame (ms) | Peak RSS (MiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tauri v2 + WebKitGTK | 1 | 88 | 282.811 | 17 | 18 | 1 / 241 | 31 | 430.89 |
| Tauri v2 + WebKitGTK | 2 | 92 | 277.754 | 17 | 17 | 3 / 241 | 35 | 429.29 |
| Tauri v2 + WebKitGTK | 3 | 92 | 272.343 | 17 | 17 | 1 / 241 | 35 | 426.5 |
| System WebKitGTK (MiniBrowser) | 1 | 98 | n/a | 17 | 17 | 2 / 241 | 32 | 473.94 |
| System WebKitGTK (MiniBrowser) | 2 | 92 | n/a | 17 | 17 | 1 / 241 | 36 | 471.5 |
| System WebKitGTK (MiniBrowser) | 3 | 90 | n/a | 17 | 17 | 1 / 241 | 36 | 472.79 |
| Playwright Chromium headless | 1 | 42.5 | n/a | 16.7 | 16.8 | 0 / 241 | 16.8 | 427.29 |
| Playwright Chromium headless | 2 | 34.4 | n/a | 16.7 | 16.8 | 0 / 241 | 16.8 | 409.36 |
| Playwright Chromium headless | 3 | 40.5 | n/a | 16.7 | 16.7 | 0 / 241 | 16.8 | 418.93 |

Summary by engine (median of the three runs in `results/measurements.json`):

| Engine | First render median | Launch→render median | Frame median / p95 | Dropped median | Peak RSS median |
|---|---:|---:|---|---:|---:|
| Tauri v2 + WebKitGTK | 92 ms | 277.754 ms | 17 / 17–18 ms | 1 | 429.29 MiB |
| System WebKitGTK | 92 ms | n/a | 17 / 17 ms | 1 | 472.79 MiB |
| Playwright Chromium headless | 40.5 ms | n/a | 16.7 / 16.8 ms | 0 | 418.93 MiB |

Tauri and system WebKitGTK memory breakdowns on run 1: Tauri 430.89 MiB = 157.48 MiB main + 273.44 MiB WebKit children (3 processes); system WebKitGTK 473.94 MiB = 199.93 MiB main + 274.07 MiB children (3 processes); Chromium 427.29 MiB = 104.22 MiB main + 323.07 MiB children (5 processes). Chromium's perfectly flat 16.7–16.8 ms intervals come from its headless shell's synthetic 60 Hz pacing and are a sanity comparison, while Tauri and system WebKitGTK share the real WebKitGTK compositor.

Security/resource check evidence in the raw file: every run recorded `canvasCount: 0`; WebKitGTK/Chromium resource entries were only `http://127.0.0.1:4173/assets/index-*.css`, `http://127.0.0.1:4173/assets/index-*.js` (plus favicon on WebKitGTK), and Chromium recorded no remote requests; Tauri's resource timing list was empty (custom scheme), and the built `dist/` contains only local `/assets/` references with the strict CSP in `src-tauri/tauri.conf.json`.

## Screenshots

All 20 screenshots are small palette PNGs (roughly 44–73 KB each, 1100 px wide), captured from the real Tauri app window via WebDriver and from system WebKitGTK MiniBrowser via WebDriver, at every step of every scene. They are listed in `results/measurements.json` and live here:

- Tauri:
  - `results/screenshots/tauri/gpio-step-1.png`, `gpio-step-2.png`, `gpio-step-3.png`, `gpio-step-4.png`
  - `results/screenshots/tauri/maths-step-1.png`, `maths-step-2.png`, `maths-step-3.png`
  - `results/screenshots/tauri/lab-step-1.png`, `lab-step-2.png`, `lab-step-3.png`
- System WebKitGTK (substituting for the unavailable Playwright WebKit screenshots):
  - `results/screenshots/webkitgtk/gpio-step-1.png`, `gpio-step-2.png`, `gpio-step-3.png`, `gpio-step-4.png`
  - `results/screenshots/webkitgtk/maths-step-1.png`, `maths-step-2.png`, `maths-step-3.png`
  - `results/screenshots/webkitgtk/lab-step-1.png`, `lab-step-2.png`, `lab-step-3.png`

Tauri screenshots were first captured at 2200×1600 (device pixel ratio 2) and downscaled to 1100 px wide with Pillow to keep the committed PNGs small; WebKitGTK captures were 2200×1600 for its 1100×800 viewport and processed the same way.

## Problems found

- **Playwright WebKit unavailable on Fedora 45 (tooling blocker, not Tauri):** missing Ubuntu sonames listed above meant bundled WebKit could not start; no Fedora dnf provider exists. Worked around by using system WebKitGTK via `WebKitWebDriver` with the maintainer's approval. CI will need a supported Playwright WebKit OS/container or a system WebKitGTK driver for WebKit coverage on Fedora.
- **Rendering glitches:** none engine-specific. The intentionally simple deterministic grid initially clipped one 4×3 lab entity at the left edge; tightening the isometric grid spacing fixed clipping in all Tauri/WebKitGTK screenshots. Long relation labels in the GPIO scene still sit close to arrows/nodes (a layout problem, not a compositor/WebKit failure); a white text halo improves legibility. Long entity labels wrap to up to three small lines inside the isometric top face.
- **Wayland issues:** none observed in the `XDG_SESSION_TYPE=wayland` / `WAYLAND_DISPLAY=wayland-1` session; both Tauri and MiniBrowser loaded, animated, accepted keyboard/button input, and could be screenshotted. No `GDK_BACKEND` override was used.
- **Fonts with Vietnamese marks:** all Vietnamese UI labels and scene text (e.g. `Chương trình`, `Giải phương trình bậc hai`, `Do AI tạo, chưa kiểm chứng`) rendered with correct stacked marks and no missing glyphs or clipping in both Tauri and WebKitGTK. This spike relies on system Noto Sans/DejaVu Sans; the product viewer must bundle fonts as `docs/rules/frontend.md` requires.
- **Frame pacing:** Tauri had 1–3 frames over the 25.5 ms threshold per 241-frame run (max 31–35 ms), matching system WebKitGTK's 1–2 (max 32–36 ms). There was no sustained jank, no canvas/WebGL needed, and Chromium was steady at 16.7–16.8 ms. The occasional spikes are short isolated frames, consistent with WebKitGTK's software/compositor path during step transitions.
- **Memory:** Tauri totals ~427–431 MiB, dominated by the WebKit web child process (~270 MiB); standalone MiniBrowser adds ~42 MiB more main-process overhead. This is fine for the spike and lower than system WebKitGTK, but the product UI should set and check its own memory budget on this machine.

## Raw artifacts and reproducibility

- `results/measurements.json` — system metadata, measurement definitions, all 9 runs with raw `frameIntervalsMs`, per-run first render, dropped counts, memory peaks/process lists, resource/canvas checks and UI interaction checks, engine summaries, and screenshot list.
- `results/screenshots/` — 20 PNG screenshots described above.
- `src/data/scenes.json` — normalized three-scene input extracted from the committed recorded fixtures.
- `scripts/extract-scenes.mjs`, `scripts/measure.mjs`, `scripts/shrink_png.py` — extraction, measurement and screenshot sizing harnesses.
- `src/`, `src-tauri/` — React/TypeScript/Vite/Motion viewer and Tauri v2 shell.
