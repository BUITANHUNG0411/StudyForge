# UI design — directions, system, and UX

Concrete design for the StudyForge desktop app. Policy lives in `docs/rules/ui-design-system.md`; this file holds the chosen direction, the token values, and the user journey. StudyForge is a document-focused learning app: the rendered PDF is the product, not an IDE, chatbot or dashboard.

## Visual directions explored

**A. Native-inspired modern desktop.** Leans on the platform (KDE/Breeze) look: system palette, native control styling, toolbars. Familiar, fast to accept, integrates with the desktop.

**B. Minimal academic document workspace.** A calm, paper-like reading environment: generous whitespace, one quiet accent, a dominant PDF canvas, slim side rail that collapses. Chrome recedes so the document leads.

**C. Compact professional document studio.** Denser, tool-forward: persistent left library rail + right inspector, smaller type, more always-visible controls and metadata. Efficient for frequent, power use.

### Evaluation

| Criterion | A native | B academic | C studio |
|---|---|---|---|
| PDF reading comfort | good | **best** | fair (chrome competes) |
| Information density | medium | low–medium | high |
| Visual hierarchy | platform-dependent | **clear, content-first** | busy |
| Ease of importing | good | **good (big drop target)** | good |
| Generation workflow | good | **good (focused)** | good |
| Accessibility | inherits platform | **easy to control contrast/focus** | harder (dense) |
| Light/dark consistency | hard (follows system) | **full control, parity** | full control |
| Laptop displays | good | **best (space for PDF)** | cramped |
| Long-term QML maintainability | medium (native quirks) | **best (few components)** | lower (many panels) |

### Selected: **B — Minimal academic document workspace**

StudyForge's core value is reading a generated Vietnamese technical document. B gives the PDF the most room, keeps chrome quiet, and is the easiest to make accessible and theme-consistent across light/dark on a laptop — while staying the smallest, most maintainable component set. It borrows one idea from C (a compact, collapsible side rail for history + prompt + usage) so power features exist without crowding the page, and one from A (native file dialogs, drag-drop, clipboard) for desktop integration. A pure-native (A) look cedes theme control to the system; a studio (C) density fights the reading goal. Decision made independently.

## Design tokens

A single QML singleton is the source of these values; components reference roles only.

### “Forge Workshop” palette

Aligned with the PDF Minimal Engineering Handbook: slate text, blue primary,
teal concept and ember active-work accents.

### Color — light
- canvas `#EEF2F6` · surface `#FFFFFF` · surfaceAlt `#F5F7FA` · surfaceSunken `#E2E8F0`
- text `#1E293B` · textMuted `#5B6779` · border `#DCE3EC`
- accent `#2563EB` · accentText `#FFFFFF`
- working `#2563EB` · teal `#0F766E` · ember `#C2410C`
- success `#15803D` · warning `#B45309` · danger `#B91C1C`

### Color — dark
- canvas `#0B1017` · surface `#131A23` · surfaceAlt `#1A2330` · surfaceSunken `#0E141C`
- text `#E5ECF4` · textMuted `#9AA7B8` · border `#2A3544`
- accent `#6EA2FF` · accentText `#0B1017`
- working `#6EA2FF` · teal `#2DD4BF` · ember `#FB923C`
- success `#4ADE80` · warning `#EDBD58` · danger `#F87171`

`canvas` is the window background; panels use `surface` so they separate from
the window. `ember` is reserved for active work (generating/rendering) and
small active-work accents, never large areas. Both themes meet WCAG AA (≥
4.5:1) for every text/background role pair used by the UI, verified by a
computed contrast test; status is always paired with a label or icon, never
color alone.

### Typography
- Family: **Noto Sans** for UI, **Noto Sans Mono** for code/paths — already required by `config.toml`, so Vietnamese (incl. combining marks) is covered in the shell as well as the PDF.
- Ramp: display 22/600, title 16/600, body 14/400, label 12/500, mono 13/400. Line-height ≈ 1.45. No font names hard-coded in components.

### Spacing, radius, elevation
- Spacing scale (px, base 4): 2, 4, 8, 12, 16, 24, 32.
- Radius: sm 4, md 8, lg 12.
- Elevation: e0 flat; e1 raised panel (1px border + faint shadow); e2 dialog/sheet (stronger shadow). Dark themes lean on border + surfaceAlt rather than heavy shadow.

### Icons
- Monochrome line icons ~20px, drawn in QML (Shape/Canvas) so there is no new asset dependency; they inherit `text`/`textMuted` and never carry meaning by themselves (always with a label or accessible name).

## Components and states
- Atoms: AppButton (primary / ghost / danger), IconButton, TextField, StatusChip, ProgressBar, Panel (titled card), ListRow (history/usage), Sheet (settings/dialog), SplitterHandle (visible native SplitView grip with resize cursor).
- Interaction states: **hover** surfaceAlt; **active** slightly sunken; **focus** 2px accent ring, always visible; **disabled** 0.4 opacity, no pointer, not focusable.
- Content states, no layout jump between them: **empty** (pre-input guidance), **loading/working** (stage + progress + Cancel), **success** (PDF + paths + usage), **cancellation** (clear, resumable), **error** (first cause + log path + user-initiated retry), **advisory** (degraded diagram note after gates pass).

## Mascot “Bit”

Bit is an original hippo-engineer pixel-art mascot in a compact, collapsible
**Workshop** panel at the top of the left rail: sprite area, state label with a
tone dot from `Theme.stateTone(state)`, one wrapped status line and a thin
indeterminate busy bar (no fabricated percentage). The PDF remains the dominant
surface; the panel is 6× integer-scaled (144×96 logical px), nearest-neighbor
(`smooth`/`interpolate` off) and decorative (`Accessible.ignored: true`), while
the existing status text stays the accessible source of truth.

`desktop/assets/mascot/mascot.json` is the single source for frame count,
frame duration, loop and lifecycle mapping; `Controller` exposes it alongside
the asset base. Mascot states map from `Controller.Lifecycle`: Idle→idle,
Doctor→reading, Stage1→prompt, Stage2→generating, Render→render, Done→done,
Failed→failed, Cancelled→cancelled. `done`/`cancelled` play once then return to
idle after a short settle delay; `failed` holds its last frame until the next
run or dismissal. An idle timeout (5 minutes) enters `resting`, and any user
action wakes it. The **Show mascot** setting persists in QSettings (default on);
**Reduce motion** (also persisted) stops animation and shows frame 0. The
reserved `validating`, `diagram` and `imagegen` sprites ship unwired pending
pipeline events.

## Responsive behavior
- Wide (≥ 900 px): three regions — slim top import bar, collapsible left rail (collapsible Workshop / History / resizable Model & usage split vertically), dominant PDF reading area with resizable outline, and a vertically resizable Master Prompt panel. Native `SplitView` handles persist dimensions in QSettings, support collapse/reopen and reset-layout, and preserve the reader's current page when resizing.
- Narrow (< 900 px): the left rail collapses to a toggle; the PDF stays primary. No horizontal scrolling of chrome; controls wrap, never clip.

## User journey

Import lesson → Configure → Generate → Monitor → Read → Export / reopen.

1. **Import.** Drag-drop a `.md` file or lesson folder onto a large drop target, or use native File/Folder pickers, or type a local path. One lesson at a time.
2. **Configure (minimal).** Show the active subject profile (read-only while only `coding` exists) and the model id. Settings sheet holds theme, output location and the model id; most knobs stay in `config.toml`.
3. **Generate.** One Run → one AI request by default. `doctor` runs first; on failure, show what is missing and stop.
4. **Monitor.** Panel shows the lifecycle state (Doctor → Stage 1 → Stage 2 → Render), warnings, and a Cancel control. The checked master prompt appears in a collapsible inspector as soon as Stage 1 is ready.
5. **Read.** The generated PDF fills the reading area (QtPdf) with page navigation, zoom and fit-width. Model id, request count and token/cost usage show alongside.
6. **Export / reopen.** Open PDF, open output folder, and reopen any past run from History (listed from the output root — no separate database).

### UX cautions
- Stage 2 can take tens of seconds: keep progress honest and Cancel responsive.
- A single request with no auto-retry means validation failures must explain the first cause and offer one explicit retry, never a silent loop.
- Reinforce provenance/usage in the UI (the PDF already badges AI-generated content).
- Clear stale panels at the start of each Run; verify fractional-scaling crispness on KDE Wayland.
