import QtQuick
import QtQuick.Controls

// Reusable button. variant: "primary" | "ghost" | "danger".
Button {
    id: control
    property string variant: "ghost"
    font.family: Theme.fontUi
    font.pixelSize: Theme.fsBody
    padding: Theme.s2
    leftPadding: Theme.s3
    rightPadding: Theme.s3
    Accessible.name: text
    implicitHeight: Math.max(34, font.pixelSize + Theme.s4)

    readonly property color baseColor: variant === "primary" ? Theme.accent
                                     : variant === "danger" ? Theme.danger
                                     : Theme.surfaceAlt
    readonly property color fg: variant === "ghost" ? Theme.textColor : Theme.accentText

    contentItem: Text {
        text: control.text
        font: control.font
        color: control.enabled ? control.fg : Theme.textMuted
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    background: Rectangle {
        radius: Theme.rMd
        color: {
            if (!control.enabled) return "transparent"
            if (control.pressed) return Qt.darker(control.baseColor, 1.15)
            if (control.hovered) return control.variant === "ghost" ? Theme.surfaceSunken
                                      : Qt.lighter(control.baseColor, Theme.dark ? 0.9 : 1.08)
            return control.baseColor
        }
        border.width: control.variant === "ghost" ? 1 : 0
        border.color: Theme.border
        opacity: control.enabled ? 1 : 0.5
        Rectangle {
            anchors.fill: parent
            anchors.margins: -2
            radius: Theme.rMd + 2
            color: "transparent"
            border.width: 2
            border.color: Theme.accent
            visible: control.visualFocus
        }
    }
}
