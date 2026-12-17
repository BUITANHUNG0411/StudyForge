pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Collapsible side rail: resizable History / Model & usage panels.
Item {
    id: railRoot
    objectName: persistLayout ? "sideRail" : "narrowSideRail"
    property var app
    property bool persistLayout: true
    property real usageHeight: 264
    Timer { id: saveTimer; interval: 250; onTriggered: railRoot.saveLayout() }

    function resetLayout() {
        usageHeight = 264
        workshopPanel.expanded = true
        if (app && persistLayout) app.setSetting("usageHeight", String(usageHeight))
    }

    function wakeMascot() {
        workshopPanel.wakeMascot()
    }

    function saveLayout() {
        if (!app || !persistLayout) return
        if (usagePanel.visible && usagePanel.height >= 120)
            usageHeight = usagePanel.height
        app.setSetting("usageHeight", String(Math.round(usageHeight)))
    }

    Component.onCompleted: {
        if (app && persistLayout) {
            const v = Number(app.setting("usageHeight", "264"))
            if (isFinite(v) && v >= 120 && v <= 460) usageHeight = v
        }
    }

    HoverHandler {
        onPointChanged: railRoot.wakeMascot()
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.s2

        WorkshopPanel {
            id: workshopPanel
            objectName: railRoot.persistLayout ? "workshopPanel" : "drawerWorkshopPanel"
            mascotObjectName: railRoot.persistLayout ? "mascot" : "drawerMascot"
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            visible: railRoot.app ? railRoot.app.showMascot : true
            app: railRoot.app
        }

        SplitView {
            id: railSplit
            Layout.fillWidth: true
            Layout.fillHeight: true
            orientation: Qt.Vertical
            handle: SplitterHandle {
                objectName: railRoot.persistLayout ? "railSplitHandle" : "drawerRailSplitHandle"
                verticalSplit: true
                active: true
            }

        Panel {
            title: "Document history"
            objectName: railRoot.persistLayout ? "historyPanel" : "drawerHistoryPanel"
            SplitView.fillHeight: true
            SplitView.minimumHeight: 120

            ListView {
                id: historyList
                objectName: railRoot.persistLayout ? "historyList" : "drawerHistoryList"
                anchors.fill: parent
                clip: true
                focus: true
                spacing: Theme.s1
                model: railRoot.app ? railRoot.app.history : []
                enabled: railRoot.app ? !railRoot.app.busy : false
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
                    onClicked: railRoot.app.openHistory(index)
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
            id: usagePanel
            title: "Model & usage"
            objectName: railRoot.persistLayout ? "usagePanel" : "drawerUsagePanel"
            SplitView.preferredHeight: railRoot.usageHeight
            SplitView.minimumHeight: 120
            SplitView.maximumHeight: 460
            onHeightChanged: {
                if (visible && height >= 120 && Math.abs(height - railRoot.usageHeight) > 1)
                    railRoot.usageHeight = height
                if (visible && railRoot.persistLayout) saveTimer.restart()
            }

            Flickable {
                id: usageFlick
                anchors.fill: parent
                clip: true
                contentWidth: width
                contentHeight: usage.height
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                ColumnLayout {
                    id: usage
                    width: usageFlick.width
                    spacing: 4
                    Repeater {
                        model: [
                            { k: "Model",
                              v: railRoot.app && railRoot.app.model.length ? railRoot.app.model : "—",
                              tip: railRoot.app && railRoot.app.model.length ? railRoot.app.model : "No model configured" },
                            { k: "Actual model",
                              v: railRoot.app && railRoot.app.actualModel.length ? railRoot.app.actualModel : "—",
                              tip: railRoot.app && railRoot.app.actualModel.length ? railRoot.app.actualModel
                                    : "Not reported by the provider for this run" },
                            { k: "Pipeline req.",
                              v: railRoot.app && railRoot.app.requests >= 0 ? "" + railRoot.app.requests : "—",
                              tip: "AI generation requests issued by the StudyForge pipeline" },
                            { k: "Auxiliary req.",
                              v: railRoot.app && railRoot.app.auxiliaryRequests >= 0 ? "" + railRoot.app.auxiliaryRequests : "—",
                              tip: "Auxiliary provider requests (e.g. title utility). — means not reported or unavailable." },
                            { k: "Tokens in / out",
                              v: railRoot.app && (railRoot.app.tokensInput >= 0 || railRoot.app.tokensOutput >= 0)
                                    ? (railRoot.app.tokensInput >= 0 ? "" + railRoot.app.tokensInput : "—") + " / "
                                      + (railRoot.app.tokensOutput >= 0 ? "" + railRoot.app.tokensOutput : "—")
                                    : "—",
                              tip: "Input / output tokens reported by the provider" },
                            { k: "Reasoning tok.",
                              v: railRoot.app && railRoot.app.tokensReasoning >= 0 ? "" + railRoot.app.tokensReasoning : "—",
                              tip: "Reasoning tokens reported by the provider" },
                            { k: "Elapsed",
                              v: railRoot.app && railRoot.app.elapsedSeconds >= 0 ? railRoot.app.elapsedSeconds.toFixed(1) + " s" : "—",
                              tip: "Elapsed run time" },
                            { k: "Corrections",
                              v: railRoot.app && railRoot.app.fixRounds >= 0 ? "" + railRoot.app.fixRounds : "—",
                              tip: "Correction rounds used during generation" },
                            { k: "Reported cost",
                              v: railRoot.app && railRoot.app.reportedCost >= 0 ? "" + railRoot.app.reportedCost : "—",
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
                                TapHandler { onTapped: railRoot.app.copyText(valueText.text) }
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
        }
    }

}
