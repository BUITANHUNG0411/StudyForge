import QtQuick
import QtQuick.Controls

// Small icon button. Icons are drawn in QML (no asset dependency). Each has an
// accessible name; the glyph never carries meaning alone.
Button {
    id: control
    property string glyph: "dot"
    property color tint: Theme.textColor
    implicitWidth: 34
    implicitHeight: 34
    padding: 0
    Accessible.name: text

    background: Rectangle {
        radius: Theme.rMd
        color: control.pressed ? Theme.surfaceSunken
             : control.hovered ? Theme.surfaceAlt : "transparent"
        Rectangle {
            anchors.fill: parent; anchors.margins: -2; radius: Theme.rMd + 2
            color: "transparent"; border.width: 2; border.color: Theme.accent
            visible: control.visualFocus
        }
    }
    contentItem: Canvas {
        id: cv
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            ctx.strokeStyle = control.enabled ? control.tint : Theme.textMuted
            ctx.fillStyle = ctx.strokeStyle
            ctx.lineWidth = 2
            ctx.lineCap = "round"; ctx.lineJoin = "round"
            var w = width, h = height, cx = w / 2, cy = h / 2
            function line(x1, y1, x2, y2) { ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke() }
            if (glyph === "moon") {
                ctx.beginPath(); ctx.arc(cx + 2, cy, 7, 0, Math.PI * 2); ctx.fill()
                ctx.fillStyle = control.hovered ? Theme.surfaceAlt : Theme.surface
                ctx.beginPath(); ctx.arc(cx + 5, cy - 3, 7, 0, Math.PI * 2); ctx.fill()
            } else if (glyph === "sun") {
                ctx.beginPath(); ctx.arc(cx, cy, 4.5, 0, Math.PI * 2); ctx.stroke()
                for (var i = 0; i < 8; i++) {
                    var a = i * Math.PI / 4
                    line(cx + Math.cos(a) * 7, cy + Math.sin(a) * 7, cx + Math.cos(a) * 9.5, cy + Math.sin(a) * 9.5)
                }
            } else if (glyph === "chevronDown") {
                line(cx - 5, cy - 2, cx, cy + 3); line(cx, cy + 3, cx + 5, cy - 2)
            } else if (glyph === "chevronRight") {
                line(cx - 2, cy - 5, cx + 3, cy); line(cx + 3, cy, cx - 2, cy + 5)
            } else if (glyph === "plus") {
                line(cx, cy - 6, cx, cy + 6); line(cx - 6, cy, cx + 6, cy)
            } else if (glyph === "minus") {
                line(cx - 6, cy, cx + 6, cy)
            } else if (glyph === "fit") {
                line(cx - 6, cy - 6, cx - 6, cy - 1); line(cx - 6, cy - 6, cx - 1, cy - 6)
                line(cx + 6, cy + 6, cx + 6, cy + 1); line(cx + 6, cy + 6, cx + 1, cy + 6)
            } else if (glyph === "x") {
                line(cx - 5, cy - 5, cx + 5, cy + 5); line(cx + 5, cy - 5, cx - 5, cy + 5)
            } else if (glyph === "folder") {
                ctx.beginPath(); ctx.rect(cx - 8, cy - 4, 16, 10); ctx.stroke()
                line(cx - 8, cy - 4, cx - 3, cy - 4); line(cx - 3, cy - 4, cx - 1, cy - 7)
            } else if (glyph === "doc") {
                ctx.beginPath(); ctx.rect(cx - 6, cy - 8, 12, 16); ctx.stroke()
                line(cx - 3, cy - 3, cx + 3, cy - 3); line(cx - 3, cy + 1, cx + 3, cy + 1)
            } else {
                ctx.beginPath(); ctx.arc(cx, cy, 2, 0, Math.PI * 2); ctx.fill()
            }
        }
        Connections { target: Theme; function onDarkChanged() { cv.requestPaint() } }
        Connections { target: control; function onHoveredChanged() { cv.requestPaint() } }
    }
}
