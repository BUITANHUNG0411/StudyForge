import QtQuick

// Status pill. Never relies on color alone — always shows a label and a dot.
Rectangle {
    id: chip
    property string state: "idle"   // idle | working | success | warning | error
    property string label: ""
    readonly property color roleColor: state === "working" ? Theme.working
                                      : state === "success" ? Theme.success
                                      : state === "warning" ? Theme.warning
                                      : state === "error" ? Theme.danger
                                      : Theme.textMuted
    implicitHeight: 24
    implicitWidth: row.implicitWidth + Theme.s3 * 2
    radius: height / 2
    color: Qt.rgba(roleColor.r, roleColor.g, roleColor.b, Theme.dark ? 0.18 : 0.12)
    border.width: 1
    border.color: Qt.rgba(roleColor.r, roleColor.g, roleColor.b, 0.5)
    Row {
        id: row
        anchors.centerIn: parent
        spacing: Theme.s2
        Rectangle { width: 8; height: 8; radius: 4; color: chip.roleColor; anchors.verticalCenter: parent.verticalCenter }
        Text {
            text: chip.label
            color: Theme.textColor
            font.family: Theme.fontUi
            font.pixelSize: Theme.fsLabel
            anchors.verticalCenter: parent.verticalCenter
        }
    }
}
