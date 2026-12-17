pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Collapsible side rail: persisted document history and actual run usage.
ColumnLayout {
    id: rail
    property var app
    spacing: Theme.s3

    Panel {
        title: "Document history"
        Layout.fillWidth: true
        Layout.fillHeight: true

        ListView {
            id: historyList
            objectName: "historyList"
            anchors.fill: parent
            clip: true
            focus: true
            spacing: Theme.s1
            model: rail.app ? rail.app.history : []
            enabled: rail.app ? !rail.app.busy : false
            Accessible.name: "Document history"

            delegate: ItemDelegate {
                id: row
                required property var modelData
                required property int index
                width: ListView.view.width
                implicitHeight: 54
                hoverEnabled: true
                padding: 0
                Accessible.name: modelData.title + ", " + modelData.when
                background: Rectangle {
                    radius: Theme.rMd
                    color: row.hovered ? Theme.surfaceAlt : "transparent"
                    border.width: row.visualFocus ? 2 : 0
                    border.color: Theme.accent
                }
                contentItem: Column {
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: Theme.s2
                    anchors.rightMargin: Theme.s2
                    spacing: 2
                    Text {
                        text: row.modelData.title
                        color: Theme.textColor
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsBody
                        elide: Text.ElideRight
                        width: parent.width
                    }
                    Text {
                        text: row.modelData.when
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                    }
                }
                onClicked: rail.app.openHistory(index)
            }
            Text {
                anchors.centerIn: parent
                visible: historyList.count === 0
                text: "No generated documents yet."
                color: Theme.textMuted
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsLabel
            }
        }
    }

    Panel {
        title: "Model & usage"
        Layout.fillWidth: true
        implicitHeight: usage.implicitHeight + Theme.s4 * 3 + Theme.s4
        Column {
            id: usage
            anchors.left: parent.left
            anchors.right: parent.right
            spacing: Theme.s2
            Repeater {
                model: [
                    { k: "Model (requested)", v: rail.app && rail.app.model.length ? rail.app.model : "unknown" },
                    { k: "Actual model", v: rail.app && rail.app.actualModel.length ? rail.app.actualModel : "unknown" },
                    { k: "Pipeline requests", v: rail.app && rail.app.requests >= 0 ? "" + rail.app.requests : "unknown" },
                    { k: "Auxiliary requests", v: rail.app && rail.app.auxiliaryRequests >= 0 ? "" + rail.app.auxiliaryRequests : "unknown" },
                    { k: "Tokens in / out", v: rail.app
                            ? (rail.app.tokensInput >= 0 || rail.app.tokensOutput >= 0
                               ? (rail.app.tokensInput >= 0 ? "" + rail.app.tokensInput : "—") + " / "
                                 + (rail.app.tokensOutput >= 0 ? "" + rail.app.tokensOutput : "—")
                               : "unknown")
                            : "unknown" },
                    { k: "Reasoning tokens", v: rail.app && rail.app.tokensReasoning >= 0 ? "" + rail.app.tokensReasoning : "unknown" },
                    { k: "Elapsed", v: rail.app && rail.app.elapsedSeconds >= 0 ? rail.app.elapsedSeconds.toFixed(1) + " s" : "unknown" },
                    { k: "Correction rounds", v: rail.app && rail.app.fixRounds >= 0 ? "" + rail.app.fixRounds : "unknown" },
                    { k: "Reported cost", v: rail.app && rail.app.reportedCost >= 0 ? "" + rail.app.reportedCost : "unknown" }
                ]
                delegate: RowLayout {
                    id: usageRow
                    required property var modelData
                    width: usage.width
                    Text {
                        text: usageRow.modelData.k
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        Layout.fillWidth: true
                    }
                    Text {
                        text: usageRow.modelData.v
                        color: Theme.textColor
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fsLabel
                        elide: Text.ElideRight
                        Layout.maximumWidth: 180
                        horizontalAlignment: Text.AlignRight
                    }
                }
            }
        }
    }
}
