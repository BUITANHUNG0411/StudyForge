pragma Singleton
import QtQuick

// Single source of design tokens. Components reference roles, never raw values.
// Values mirror docs/ui-design.md.
QtObject {
    property bool dark: false

    // --- semantic color roles (light / dark parity) ---
    readonly property color surface:       dark ? "#151A21" : "#FBFBFD"
    readonly property color surfaceAlt:     dark ? "#1E252F" : "#F1F3F7"
    readonly property color surfaceSunken:  dark ? "#0F141A" : "#E7EAF0"
    readonly property color textColor:      dark ? "#EEF2F7" : "#1C2430"
    readonly property color textMuted:      dark ? "#A9B4C4" : "#5B6472"
    readonly property color border:         dark ? "#3B4655" : "#D9DEE8"
    readonly property color accent:         dark ? "#74A3FF" : "#2F6FEB"
    readonly property color accentText:     dark ? "#0B0E12" : "#FFFFFF"
    readonly property color working:        dark ? "#74A3FF" : "#2F6FEB"
    readonly property color success:        dark ? "#54CF9B" : "#2E9E6B"
    readonly property color warning:        dark ? "#EDBD58" : "#B9821A"
    readonly property color danger:         dark ? "#FF8A86" : "#D14343"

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
