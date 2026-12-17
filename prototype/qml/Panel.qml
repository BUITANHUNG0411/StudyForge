import QtQuick
import QtQuick.Layouts

// Titled card surface (elevation e1). Children go into `content`.
Rectangle {
    id: panel
    property string title: ""
    default property alias content: inner.data
    color: Theme.surface
    radius: Theme.rLg
    border.width: 1
    border.color: Theme.border

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.s4
        spacing: Theme.s3
        Text {
            visible: panel.title.length > 0
            text: panel.title
            color: Theme.textMuted
            font.family: Theme.fontUi
            font.pixelSize: Theme.fsLabel
            font.capitalization: Font.AllUppercase
            Layout.fillWidth: true
        }
        Item {
            id: inner
            Layout.fillWidth: true
            Layout.fillHeight: true
        }
    }
}
