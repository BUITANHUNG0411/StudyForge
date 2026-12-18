# UI design system

Visual and interaction rules. The concrete token values and the UX journey live in
`docs/ui-design.md`; this file is the enforceable policy.

## Tokens and components

- All color, spacing, typography, radius and elevation come from one token source
  (a QML singleton). No hard-coded hex, pixel padding or font names in component
  files.
- Colors are semantic (canvas, surface, surfaceAlt, surfaceSunken, textColor,
  textMuted, border, accent, accentText, teal, ember and status roles: working,
  success, warning, danger). Components reference roles, never raw values.
  Use `canvas` for the window background and `surface` for panels so panels
  separate from the window. `ember` is only for active work
  (generating/rendering) and small active-work accents, never large areas.
- Spacing follows a fixed scale; typography follows a fixed type ramp. Reuse
  components (buttons, inputs, panels, chips, dialogs, splitter handles) rather
  than restyling ad hoc; one component per file, documented responsibilities.

## Theming

- Light and dark themes are first-class and must reach parity: every role is
  defined in both, and every surface is verified in both. Theme is switchable at
  runtime without restart.
- Meet WCAG AA contrast for text and essential UI. Dark surfaces need deliberate
  separation (`surface`/`surfaceAlt`/`surfaceSunken`) and readable muted text and
  borders; never reuse washed-out light values. Outline rows, dividers, splitters
  and model/usage values must stay legible in dark mode.
- Never rely on color alone for status — pair it with text or an icon.

## Panels and splitters

- Resizable workspaces use native Qt Quick `SplitView` (not custom drag areas)
  with an explicit visible handle component: a visible grip line, hover accent,
  and the correct horizontal/vertical resize cursor. Handles stay visible at
  rest in both themes; collapsed panels hide their handle/space.
- Every resizable region has sensible minimum/maximum sizes; narrow and wide
  layouts must not clip controls or collapse the PDF below a usable reading area.
  Collapsing and reopening a panel restores its previous size. Resizing must keep
  the reader's current page/reading position.
- Panel dimensions persist in `QSettings` and a visible reset action restores the
  default layout. Idle Model & usage collapses to model name and (when present)
  environment status; full fields appear only in the Read context pane and only
  when their data exists, never as placeholder rows.

## Accessibility and keyboard

- Every interactive control has an accessible name and a visible keyboard focus
  indicator. Tab order is logical and complete; the whole primary journey is
  operable without a mouse.
- Provide key actions for Open lesson (`Ctrl+O`), Run (`Ctrl+Enter`), Cancel,
  theme toggle, prompt inspector toggle, outline toggle, layout reset, and PDF
  page/zoom navigation. Show the Home shortcut hints (`Ctrl+O`, `Ctrl+Enter`)
  visibly. Do not trap focus; dialogs return focus on close.
- The mascot is decorative (`Accessible.ignored: true`) and never the sole status
  signal; visible state labels and the existing status text remain the
  accessible source of truth. It must never trigger work or network access.
  Respect reduced motion by stopping its animation on frame 0, and persist a
  Show mascot toggle (default on). Give the Workshop card padding on every side
  so the sprite, tone dot and text never touch panel edges or each other; use
  the compact strip variant only in Read.
- All UI copy is Vietnamese and centralized in `desktop/strings.py`; no
  hard-coded labels in QML. In Read, show the lesson title (manifest/summary
  title, else PDF metadata title, else file name), outline first with a single
  current-section highlight, compact Workshop strip, no Model & usage,
  right-pane Chất lượng/Lần chạy/Prompt gốc, no second Bit, a fit-width default reader on a
  neutral sunken surface with a subtle frame border, and status lines that
  settle to the idle message with the mascot. Home top bar shows only brand +
  theme + settings until a lesson is selected; recent thumbnails crop around
  the cover title area with a first-content-page fallback.

## Fedora KDE Wayland and scaling

- Set an explicit High-DPI rounding policy (`PassThrough`) at startup so fractional
  scaling (125/150%) stays crisp and aligned; verify under Wayland. Use scalable,
  non-bitmap assets; deliberate pixel-art sprites are the exception and must use
  integer scale with nearest-neighbor rendering (no smoothing/interpolation).
  Verify fractional-scaling crispness physically.
- Use native dialogs for file/folder selection, native drag-and-drop for import,
  and the platform clipboard for copy. Keep window chrome and minimum size usable
  on a laptop display.

## Visual quality

- Dominant, uninterrupted PDF reading area; chrome stays compact and quiet. Honor
  empty, loading, working, success, cancellation and error states with no layout
  jump between them.
- No clipping, overlap or truncated text at narrow and wide window widths;
  controls stay reachable and legibly sized across the supported size range.
  Vietnamese text (incl. combining marks) must render without tofu in the shell
  as well as the PDF.
- Visually inspect real screenshots (light, dark, narrow, wide, resized panels,
  outline) with native vision before claiming visual acceptance; passing layout
  tests is not visual review.
