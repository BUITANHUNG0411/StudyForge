pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Right context pane while reading: collapsible "Lần chạy" and "Prompt gốc".
Rectangle {
    id: pane
    objectName: "readContextPane"
    property var app
    property bool runOpen: true
    property bool promptOpen: false

    radius: Theme.rMd
    color: Theme.surfaceAlt
    border.width: 1
    border.color: Theme.border

    function tr(key, args) {
        var s = pane.app ? pane.app.tr(key) : key
        if (args) {
            for (let k in args)
                s = s.split("{" + k + "}").join(String(args[k]))
        }
        return s
    }

    function groupDigits(value) {
        var s = String(Math.round(Number(value) || 0))
        var out = ""
        while (s.length > 3) {
            out = "." + s.slice(-3) + out
            s = s.slice(0, -3)
        }
        return s + out
    }

    function runRows() {
        const a = pane.app
        if (!a)
            return []
        const rows = []
        if (a.model && a.model.length)
            rows.push({ key: "model", k: pane.tr("modelLabel"), v: a.model, tip: pane.tr("tipModel") })
        if (a.actualModel && a.actualModel.length)
            rows.push({ key: "actualModel", k: pane.tr("modelActual"), v: a.actualModel, tip: pane.tr("tipActualModel") })
        if (a.requests >= 0)
            rows.push({ key: "requests", k: pane.tr("requestsLabel"), v: "" + a.requests, tip: pane.tr("tipRequests") })
        if (a.auxiliaryRequests >= 0)
            rows.push({ key: "auxRequests", k: pane.tr("auxRequestsLabel"), v: "" + a.auxiliaryRequests, tip: pane.tr("tipAuxRequests") })
        if (a.tokensInput >= 0)
            rows.push({ key: "tokensIn", k: pane.tr("tokensInLabel"), v: "" + a.tokensInput, tip: pane.tr("tipTokensIn") })
        if (a.tokensOutput >= 0)
            rows.push({ key: "tokensOut", k: pane.tr("tokensOutLabel"), v: "" + a.tokensOutput, tip: pane.tr("tipTokensOut") })
        if (a.tokensReasoning >= 0)
            rows.push({ key: "tokensReasoning", k: pane.tr("tokensReasoningLabel"), v: "" + a.tokensReasoning, tip: pane.tr("tipTokensReasoning") })
        if (a.tokensCacheRead >= 0)
            rows.push({ key: "cacheRead", k: pane.tr("cacheReadLabel"), v: "" + a.tokensCacheRead, tip: pane.tr("tipCacheRead") })
        if (a.tokensCacheWrite >= 0)
            rows.push({ key: "cacheWrite", k: pane.tr("cacheWriteLabel"), v: "" + a.tokensCacheWrite, tip: pane.tr("tipCacheWrite") })
        if (a.contextWindow > 0)
            rows.push({ key: "contextWindow", k: pane.tr("contextWindowLabel"), v: pane.groupDigits(a.contextWindow),
                        tip: pane.tr("tipContextWindow") })
        if (a.elapsedSeconds >= 0)
            rows.push({ key: "elapsed", k: pane.tr("elapsedLabel"), v: a.elapsedSeconds.toFixed(1) + " s", tip: pane.tr("tipElapsed") })
        if (a.fixRounds >= 0)
            rows.push({ key: "fixRounds", k: pane.tr("fixRoundsLabel"), v: "" + a.fixRounds, tip: pane.tr("tipFixRounds") })
        if (a.reportedCost >= 0)
            rows.push({ key: "cost", k: pane.tr("costLabel"), v: "" + a.reportedCost, tip: pane.tr("tipCost") })
        return rows
    }

    Flickable {
        id: paneFlick
        anchors.fill: parent
        anchors.margins: Theme.s3
        clip: true
        contentWidth: width
        contentHeight: paneColumn.implicitHeight
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: paneColumn
            width: paneFlick.width
            spacing: Theme.s2

            // ----- Lần chạy -----
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s1
                IconButton {
                    objectName: "runSectionToggle"
                    implicitWidth: 26
                    implicitHeight: 26
                    Layout.preferredWidth: 26
                    Layout.preferredHeight: 26
                    glyph: pane.runOpen ? "chevronDown" : "chevronRight"
                    text: pane.runOpen ? pane.tr("runSectionCollapse") : pane.tr("runSectionExpand")
                    onClicked: pane.runOpen = !pane.runOpen
                }
                Text {
                    Layout.fillWidth: true
                    text: pane.tr("runSectionTitle")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    font.capitalization: Font.AllUppercase
                    elide: Text.ElideRight
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                visible: pane.runOpen
                spacing: Theme.s1

                Repeater {
                    model: pane.runRows()
                    delegate: RowLayout {
                        id: runRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        Text {
                            objectName: "contextLabel_" + runRow.modelData.key
                            text: runRow.modelData.k
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                        }
                        Text {
                            id: runValue
                            objectName: "contextValue_" + runRow.modelData.key
                            text: runRow.modelData.v
                            color: Theme.textColor
                            font.family: Theme.fontMono
                            font.pixelSize: Theme.fsLabel
                            elide: Text.ElideMiddle
                            Layout.maximumWidth: Math.min(150, pane.width * 0.52)
                            Layout.minimumWidth: 0
                            Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                            horizontalAlignment: Text.AlignRight
                            HoverHandler { id: runHover }
                            TapHandler { onTapped: if (pane.app) pane.app.copyText(runValue.text) }
                        }
                        ToolTip {
                            visible: runHover.hovered
                            delay: 350
                            text: runRow.modelData.tip + "\n" + pane.tr("clickToCopy")
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    visible: pane.runRows().length === 0
                    text: pane.tr("runEmpty")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    wrapMode: Text.WordWrap
                }

                Flow {
                    objectName: "runStatusChips"
                    Layout.fillWidth: true
                    spacing: Theme.s1
                    visible: pane.app && (pane.app.warnings.length > 0
                                          || pane.app.validationErrors.length > 0
                                          || pane.app.latexErrors > 0)
                    StatusChip {
                        visible: pane.app && pane.app.warnings.length > 0
                        kind: "warning"
                        label: pane.app ? pane.tr("chipWarnings", { n: pane.app.warnings.length }) : ""
                    }
                    StatusChip {
                        visible: pane.app && pane.app.validationErrors.length > 0
                        kind: "error"
                        label: pane.app ? pane.tr("chipValidationErrors", { n: pane.app.validationErrors.length }) : ""
                    }
                    StatusChip {
                        visible: pane.app && pane.app.latexErrors > 0
                        kind: "error"
                        label: pane.app ? pane.tr("chipLatexErrors", { n: pane.app.latexErrors }) : ""
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: Theme.border
            }

            // ----- Prompt gốc (moved from the bottom bar in Read) -----
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s1
                IconButton {
                    objectName: "promptSectionToggle"
                    implicitWidth: 26
                    implicitHeight: 26
                    Layout.preferredWidth: 26
                    Layout.preferredHeight: 26
                    glyph: pane.promptOpen ? "chevronDown" : "chevronRight"
                    text: pane.promptOpen ? pane.tr("promptSectionCollapse") : pane.tr("promptSectionExpand")
                    onClicked: pane.promptOpen = !pane.promptOpen
                }
                Text {
                    Layout.fillWidth: true
                    text: pane.tr("promptSectionTitle")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    font.capitalization: Font.AllUppercase
                    elide: Text.ElideRight
                }
                Text {
                    objectName: "contextPromptMeta"
                    text: pane.app && pane.app.prompt.length > 0
                          ? pane.tr("promptChars", { n: pane.app.prompt.length })
                          : pane.tr("notAvailable")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                visible: pane.promptOpen
                spacing: Theme.s1

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Item { Layout.fillWidth: true }
                    AppButton {
                        objectName: "contextPromptCopy"
                        text: pane.tr("copy")
                        enabled: pane.app && pane.app.prompt.length > 0
                        onClicked: if (pane.app) pane.app.copyPrompt()
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 176
                    color: Theme.surfaceSunken
                    radius: Theme.rSm
                    border.width: contextPromptText.activeFocus ? 2 : 1
                    border.color: contextPromptText.activeFocus ? Theme.accent : Theme.border
                    clip: true

                    Flickable {
                        id: promptFlick
                        anchors.fill: parent
                        anchors.margins: Theme.s2
                        clip: true
                        contentWidth: width
                        contentHeight: Math.max(height, contextPromptText.paintedHeight)
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                        TextEdit {
                            id: contextPromptText
                            objectName: "contextPromptText"
                            width: promptFlick.width
                            readOnly: true
                            activeFocusOnTab: true
                            selectByMouse: true
                            wrapMode: TextEdit.Wrap
                            text: pane.app ? pane.app.prompt : ""
                            color: Theme.textColor
                            selectionColor: Theme.accent
                            selectedTextColor: Theme.accentText
                            font.family: Theme.fontMono
                            font.pixelSize: Theme.fsLabel
                        }
                    }

                    Text {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: Theme.s2
                        visible: !pane.app || pane.app.prompt.length === 0
                        text: pane.tr("promptEmptyForDoc")
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }
    }
}
