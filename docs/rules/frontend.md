# Frontend

Rules for the React viewer in `ui/` and its Tauri shell. Target platform: Linux (Fedora, KDE, Wayland and X11), rendered by WebKitGTK inside Tauri.

## Stack

- React + TypeScript (`strict`), Vite, Tailwind CSS, shadcn/ui, Motion for animation.
- Isometric scenes are drawn with SVG and CSS transforms. No WebGL, canvas 3D or three.js unless a later decision in `docs/decisions.md` allows it.
- Add a dependency only for an identified need, and prefer what shadcn/ui and Motion already provide.

## Structure

- `ui/src/` holds the viewer. Keep it independent of Tauri: all shell features (file picker, window, sidecar port and token) go through one small `platform` module with a browser fallback for development (a typed local path, accepted only by an API started with the development flag; see `security.md`).
- One API client module talks to `api/`. Components never call `fetch` directly.
- Contract types are imported from the types generated from `contracts/`.
- Scene components live in one folder: one shape per core entity kind and one drawing style per core relation kind, with profile kinds inheriting their core parent. Layout and routing are pure functions with unit tests.
- UI strings live in one strings file. The AI markers are exactly `AI-generated, unverified` (English) and `Do AI tạo, chưa kiểm chứng` (Vietnamese), chosen by lesson language.

## Reader

The reader screen displays the validated `blocks.json` document (from a just-finished run or a past successful run); it reads only the block list and run assets from the API.

- Heading blocks render at their Markdown level (`h1`–`h6`, with missing levels defaulting visibly). Source headings need no marker; non-source thematic summary headings carry the exact localized AI marker. Build the table of contents from heading blocks, indent by level, and highlight the section currently in view while scrolling; heading anchors support in-lesson links.
- `theory` and `note` blocks render only the safe inline Markdown subset in `docs/schema.md` (`code`, bold/italic, `[label](url)` links, one-item-per-line lists) as escaped React text nodes, never HTML or `dangerouslySetInnerHTML`. Summary notes (`role: "summary"`) use a visually distinct card; safe Markdown with hostile input must render as inert text.
- `code` blocks show the language label and bundled local syntax highlighting; no remote assets, CDN scripts or model text as markup.
- `terminal` blocks show the source command (`input`) separately from its output. `input` is never badged as AI; `output_state: "known_empty"` renders as “no output”, `unknown` or a missing state renders a neutral localized “run the command to see its output” line, and a non-source output carries the AI marker on its output label only.
- `table` blocks render responsive headers and rows; cell text goes through the safe inline Markdown renderer.
- `diagram` blocks render `kind: "embedded"` images via authenticated run-asset fetches and `kind: "reference"` as a captioned placeholder; a failed image load degrades to the placeholder caption, never a broken SVG or markup.
- Every non-source block shows the exact localized AI marker (`AI-generated, unverified` or `Do AI tạo, chưa kiểm chứng`) chosen by lesson language, not UI language. Source blocks never show it. A test must fail if a non-source block renders without its marker.
- Valid scenes render at their referenced block position in the interactive isometric scene viewer (see Scene visual language); rejected scene placeholders show their caption and one localized AI marker.
- Links follow `security.md`: `http(s)` targets open in the system browser through the shell/platform module, `#...` anchors matching a source heading scroll to that heading, and every other target renders as plain text with its target visible.
- Long block lists virtualize offscreen blocks (with intrinsic size hints) while keeping the table of contents, heading anchors and active-heading tracking usable; images load lazily. Keyboard users can reach the skip link, table of contents, links and back button with visible focus.
- Failed-part placeholders render distinctly with their section heading, first cause and AI marker. A reader banner lists failed parts and offers one action to re-run only the failed parts; that action starts a retry run and shows its progress.
- The reader shows which generation mode a run used (Summary or Full) and offers one action for the same lesson in the other mode ("Generate full version" in Summary, "Generate summary" in Full) through the local API, then follows the new run's progress.
- The run screen lets the user choose Summary or Full before running (Summary default, remembered in local storage) and the number of parallel parts 1 or 2 (remembered), sends both with the run request, and reports the part count as `n of m parts` with running/failed counts and each part's heading, state and elapsed time. A completed-with-errors run shows a distinct title, failed-part list and keeps the lesson openable; history and recent runs show the run's mode, status and open the result.

## Scene visual language

Carry-over rules from the WebKitGTK spike (`spikes/webkitgtk/REPORT.md`; product code is rewritten under these rules, never imported from `spikes/`):

- Compute layout and obstacle-aware routing on a flat orthogonal grid, then project the plane, tile footprints, routes and arrowheads together through one affine isometric transform defined once in tokens/shapes (`projectFlatPoint`). Grid-aligned routes become isometric diagonals while the flat no-crossing and tile-clearance guarantees still hold on projected geometry.
- Layered layout is deterministic and follows step introduction order (`entityOrderByLayer`, layer/row ordering).
- There are no edge crossings and no edge passes through a tile: routes use turn/crossing/overlap penalties and footprint-boundary trimming, and arrowheads stay attached to projected route endpoints.
- Labels stay upright and readable after projection, attach to their own edge without overlapping tiles, other labels or edges, and only current-step new relation labels are shown.
- One shape per core entity kind, mapped through profile parents (profile kinds inherit their core parent's shape), uses the projected top-face plus visible-side-face tile architecture and plane slab; one drawing style per core relation kind (direction, line pattern, arrowhead) is defined in tokens, with screen arrows at projected endpoints.
- Current-step additions are highlighted (for example slight lift plus accent outline) and earlier elements are dimmed; one localized AI marker is shown per scene, covering its non-source elements and steps.
- Carry over the flat helper library (`flatRoundedRectPoints`, `flatRoundedPolygonPoints`, `flatCirclePoints`, `convexHull`, projection/translation/path helpers), projected-geometry regression tests, and the tokens/strings file split.
- Redesign before product UI rather than copying: generalize flat spacing/plane fitting with real UI budgets, node-label typography/plaques with bundled fonts, active-step/DOM-aware near-edge label placement, shape-aware arrow clipping, resizable/virtualized layout, and shape/focus/glow polish.

## Look and feel

- Design tokens (colors, radii, shadows, spacing, type scale, motion durations and easing) live in one tokens file and feed Tailwind. Components use tokens, never raw values.
- Light and dark themes from the same tokens. Contrast meets WCAG AA for text.
- Bundle fonts that render Vietnamese correctly, including stacked combining marks. Code uses a bundled monospace font.
- Animation explains state changes (a step appearing, data moving along a relation); it is never decoration that delays reading. Respect `prefers-reduced-motion` by switching to instant transitions.

## Performance

The reference machine is the maintainer's ThinkPad X13 Gen 6 running Fedora with KDE Plasma (Wayland). Measure performance budgets on this machine and check them before release.

WebKitGTK is slower than Chromium, so design for it:

- Animate only `transform` and `opacity`. Avoid animating filters, blur, large shadows, `width`/`height` or layout properties.
- Keep scenes within the limits in `config.toml`. Memoize scene layout; re-render only the step that changed.
- Virtualize long block lists; unload off-screen scene viewers and embedded diagram blobs/images (revoking object URLs) when they leave the viewport margin so WebKit memory is released, and keep WebKit's page cache off and cache model minimal.
- Measure memory as PSS from `/proc/<pid>/smaps_rollup` per process (app idle, app during a run, each opencode process) rather than summing RSS, and record before/after numbers. Budgets (frame time while stepping a scene, time to first lesson view, PSS memory) live in the UI config module (`tokens.ui.budgets`) and are checked on the reference machine before a release.

## Accessibility

- Every control is reachable and usable by keyboard, with visible focus. Scene steps can be stepped with arrow keys.
- Every scene has a text alternative: its step captions in order.

## Testing

- Unit tests (Vitest) for the layout function, API client, contract parsing and provenance-marker logic.
- UI tests with Playwright against the viewer served by Vite with a recorded-response API, using Playwright Chromium as the second check. Run the primary WebKit check against system WebKitGTK on Fedora via `WebKitWebDriver` or `tauri-driver`; Playwright's bundled WebKit does not run on the reference Fedora machine.
- Screenshot tests for every scene kind, both themes, and Vietnamese text. Update baselines only when the visual change is intended, and say so in the commit.
- A smoke test launches the packaged Tauri app, opens a sample lesson and closes cleanly, with the sidecar stopped.
