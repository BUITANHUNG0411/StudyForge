# UI design system

Visual and interaction rules. The concrete token values and the UX journey live in `docs/ui-design.md`; this file is the enforceable policy.

## Tokens and components

- All color, spacing, typography, radius and elevation come from one token source (a QML singleton). No hard-coded hex, pixel padding or font names in component files.
- Colors are semantic (surface, surfaceAlt, text, textMuted, border, accent, and status roles: working, success, warning, error). Components reference roles, never raw values.
- Spacing follows a fixed scale; typography follows a fixed type ramp. Reuse components (buttons, inputs, panels, chips, dialogs) rather than restyling ad hoc; one component per file, documented responsibilities.

## Theming

- Light and dark themes are first-class and must reach parity: every role is defined in both, and every surface is verified in both. Theme is switchable at runtime without restart.
- Meet WCAG AA contrast for text and essential UI. Never rely on color alone for status — pair it with text or an icon.

## Accessibility and keyboard

- Every interactive control has an accessible name and a visible keyboard focus indicator. Tab order is logical and complete; the whole primary journey is operable without a mouse.
- Provide key actions for Run, Cancel, theme toggle, prompt inspector toggle, and PDF page/zoom navigation. Do not trap focus; dialogs return focus on close.

## Fedora KDE Wayland and scaling

- Set an explicit High-DPI rounding policy (`PassThrough`) at startup so fractional scaling (125/150%) stays crisp and aligned; verify under Wayland. Use scalable, non-bitmap assets.
- Use native dialogs for file/folder selection, native drag-and-drop for import, and the platform clipboard for copy. Keep window chrome and minimum size usable on a laptop display.

## Visual quality

- Dominant, uninterrupted PDF reading area; chrome stays compact and quiet. Honor empty, loading, working, success, cancellation and error states with no layout jump between them.
- No clipping, overlap or truncated text at narrow and wide window widths; controls stay reachable and legibly sized across the supported size range. Vietnamese text (incl. combining marks) must render without tofu in the shell as well as the PDF.
