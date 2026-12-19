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
- Scene components live in one folder, one component per vocabulary kind, plus the generic fallback. The layout function is pure and has unit tests.
- UI strings live in one strings file. The AI markers are exactly `AI-generated, unverified` (English) and `Do AI tạo, chưa kiểm chứng` (Vietnamese), chosen by lesson language.

## Look and feel

- Design tokens (colors, radii, shadows, spacing, type scale, motion durations and easing) live in one tokens file and feed Tailwind. Components use tokens, never raw values.
- Light and dark themes from the same tokens. Contrast meets WCAG AA for text.
- Bundle fonts that render Vietnamese correctly, including stacked combining marks. Code uses a bundled monospace font.
- Animation explains state changes (a step appearing, data moving along a relation); it is never decoration that delays reading. Respect `prefers-reduced-motion` by switching to instant transitions.

## Performance

The reference machine is the maintainer's ThinkPad X13 Gen 6 running Fedora with KDE Plasma (Wayland). Measure performance budgets and the WebKitGTK spike on this machine.

WebKitGTK is slower than Chromium, so design for it:

- Animate only `transform` and `opacity`. Avoid animating filters, blur, large shadows, `width`/`height` or layout properties.
- Keep scenes within the limits in `config.toml`. Memoize scene layout; re-render only the step that changed.
- Virtualize long block lists.
- Budgets (frame time while stepping a scene, time to first lesson view, memory) live in the UI config module and are checked on the reference machine before a release.

## Accessibility

- Every control is reachable and usable by keyboard, with visible focus. Scene steps can be stepped with arrow keys.
- Every scene has a text alternative: its step captions in order.

## Testing

- Unit tests (Vitest) for the layout function, API client, contract parsing and provenance-marker logic.
- UI tests with Playwright against the viewer served by Vite with a recorded-response API. Run them in WebKit to stay close to WebKitGTK, and in Chromium as a second check.
- Screenshot tests for every scene kind, both themes, and Vietnamese text. Update baselines only when the visual change is intended, and say so in the commit.
- A smoke test launches the packaged Tauri app, opens a sample lesson and closes cleanly, with the sidecar stopped.
