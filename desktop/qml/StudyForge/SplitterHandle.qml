import QtQuick
import QtQuick.Controls

// Visible native SplitView drag handle with the correct resize cursor.
Rectangle {
    id: handle
    property bool verticalSplit: false
    property bool active: true
    implicitWidth: 8
    implicitHeight: 8
    color: "transparent"
    enabled: active
    visible: active

    HoverHandler {
        id: hover
        cursorShape: handle.verticalSplit ? Qt.SplitVCursor : Qt.SplitHCursor
    }

    Rectangle {
        anchors.centerIn: parent
        width: handle.verticalSplit ? 34 : 3
        height: handle.verticalSplit ? 3 : 34
        radius: 1.5
        color: hover.hovered || activeFocus ? Theme.accent : Theme.border
        visible: handle.active
    }
}
