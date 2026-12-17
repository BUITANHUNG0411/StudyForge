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
        ColumnLayout {
            id: usage
            anchors.left: parent.left
            anchors.right: parent.right
            spacing: 3
            Repeater {
                model: [
                    { k: "Model",
                      v: rail.app && rail.app.model.length ? rail.app.model : "—",
                      tip: rail.app && rail.app.model.length ? rail.app.model : "No model configured" },
                    { k: "Actual model",
                      v: rail.app && rail.app.actualModel.length ? rail.app.actualModel : "—",
                      tip: rail.app && rail.app.actualModel.length ? rail.app.actualModel
                            : "Not reported by the provider for this run" },
                    { k: "Pipeline req.",
                      v: rail.app && rail.app.requests >= 0 ? "" + rail.app.requests : "—",
                      tip: "AI generation requests issued by the StudyForge pipeline" },
                    { k: "Auxiliary req.",
                      v: rail.app && rail.app.auxiliaryRequests >= 0 ? "" + rail.app.auxiliaryRequests : "—",
                      tip: "Auxiliary provider requests (e.g. title utility). — means not reported or unavailable." },
                    { k: "Tokens in / out",
                      v: rail.app && (rail.app.tokensInput >= 0 || rail.app.tokensOutput >= 0)
                            ? (rail.app.tokensInput >= 0 ? "" + rail.app.tokensInput : "—") + " / "
                              + (rail.app.tokensOutput >= 0 ? "" + rail.app.tokensOutput : "—")
                            : "—",
                      tip: "Input / output tokens reported by the provider" },
                    { k: "Reasoning tok.",
                      v: rail.app && rail.app.tokensReasoning >= 0 ? "" + rail.app.tokensReasoning : "—",
                      tip: "Reasoning tokens reported by the provider" },
                    { k: "Elapsed",
                      v: rail.app && rail.app.elapsedSeconds >= 0 ? rail.app.elapsedSeconds.toFixed(1) + " s" : "—",
                      tip: "Elapsed run time" },
                    { k: "Corrections",
                      v: rail.app && rail.app.fixRounds >= 0 ? "" + rail.app.fixRounds : "—",
                      tip: "Correction rounds used during generation" },
                    { k: "Reported cost",
                      v: rail.app && rail.app.reportedCost >= 0 ? "" + rail.app.reportedCost : "—",
                      tip: "Cost reported by the provider; — means unavailable" }
                ]
                delegate: RowLayout {
                    id: usageRow
                    required property var modelData
                    width: usage.width
                    spacing: Theme.s2

                    Text {
                        text: usageRow.modelData.k
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                    }
                    Text {
                        id: valueText
                        text: usageRow.modelData.v
                        color: Theme.textColor
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fsLabel
                        elide: Text.ElideMiddle
                        Layout.maximumWidth: Math.min(190, usage.width * 0.58)
                        Layout.minimumWidth: 0
                        Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                        horizontalAlignment: Text.AlignRight
                        HoverHandler { id: valueHover }
                        TapHandler { onTapped: rail.app.copyText(valueText.text) }
                    }
                    ToolTip {
                        visible: valueHover.hovered
                        delay: 350
                        text: usageRow.modelData.tip + "\nClick to copy"
                    }
                }
            }
        }
    }
}
