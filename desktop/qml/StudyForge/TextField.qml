import QtQuick
import QtQuick.Controls

// Themed single-line field with a visible focus ring.
TextField {
    id: field
    color: Theme.textColor
    placeholderTextColor: Theme.textMuted
    font.family: Theme.fontUi
    font.pixelSize: Theme.fsBody
    selectByMouse: true
    leftPadding: Theme.s3
    rightPadding: Theme.s3
    topPadding: Theme.s2
    bottomPadding: Theme.s2
    background: Rectangle {
        radius: Theme.rMd
        color: Theme.surfaceSunken
        border.width: field.activeFocus ? 2 : 1
        border.color: field.activeFocus ? Theme.accent : Theme.border
    }
}
