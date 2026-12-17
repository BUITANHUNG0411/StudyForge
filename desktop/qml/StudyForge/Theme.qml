pragma Singleton
import QtQuick

// Single source of design tokens. Components reference roles, never raw values.
// Values mirror docs/ui-design.md ("Forge Workshop" palette, aligned with the
// PDF Minimal Engineering Handbook: slate text, blue primary, teal concept).
QtObject {
    property bool dark: false

    // --- semantic color roles (light / dark parity) ---
    readonly property color canvas:         dark ? "#0B1017" : "#EEF2F6"
    readonly property color surface:        dark ? "#131A23" : "#FFFFFF"
    readonly property color surfaceAlt:     dark ? "#1A2330" : "#F5F7FA"
    readonly property color surfaceSunken:  dark ? "#0E141C" : "#E2E8F0"
    readonly property color textColor:      dark ? "#E5ECF4" : "#1E293B"
    readonly property color textMuted:      dark ? "#9AA7B8" : "#5B6779"
    readonly property color border:         dark ? "#2A3544" : "#DCE3EC"
    readonly property color accent:         dark ? "#6EA2FF" : "#2563EB"
    readonly property color accentText:     dark ? "#0B1017" : "#FFFFFF"
    readonly property color working:        dark ? "#6EA2FF" : "#2563EB"
    readonly property color teal:           dark ? "#2DD4BF" : "#0F766E"
    readonly property color ember:          dark ? "#FB923C" : "#C2410C"
    readonly property color success:        dark ? "#4ADE80" : "#15803D"
    readonly property color warning:        dark ? "#EDBD58" : "#B45309"
    readonly property color danger:         dark ? "#F87171" : "#B91C1C"

    // Status tone per mascot state; always paired with a text label.
    function stateTone(name) {
        switch (name) {
        case "reading": case "diagram": case "imagegen": return teal
        case "prompt": case "validating": return working
        case "generating": case "render": return ember
        case "done": return success
        case "failed": return danger
        default: return textMuted
        }
    }

    // --- spacing scale (base 4) ---
    readonly property int s1: 4
    readonly property int s2: 8
    readonly property int s3: 12
    readonly property int s4: 16
    readonly property int s5: 24
    readonly property int s6: 32

    // --- radius ---
    readonly property int rSm: 4
    readonly property int rMd: 8
    readonly property int rLg: 12

    // --- typography ---
    readonly property string fontUi: "Noto Sans"
    readonly property string fontMono: "Noto Sans Mono"
    readonly property int fsDisplay: 22
    readonly property int fsTitle: 16
    readonly property int fsBody: 14
    readonly property int fsLabel: 12
    readonly property int fsMono: 13
}
