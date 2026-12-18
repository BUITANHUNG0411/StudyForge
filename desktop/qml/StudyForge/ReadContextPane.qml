pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Right context pane while reading: collapsible "Chất lượng", "Lần chạy" and "Prompt gốc".
Rectangle {
    id: pane
    objectName: "readContextPane"
    property var app
    property var readerItem: null
    property bool qualityOpen: true
    property bool runOpen: true
    property bool promptOpen: false
    property bool attentionOpen: false
    property bool infoOpen: false
    property int readerPageIndex: 0

    radius: Theme.rMd
    color: Theme.surfaceAlt
    border.width: 1
    border.color: Theme.border

    readonly property var qualityReport: {
        const a = pane.app
        return a && a.quality ? a.quality : ({})
    }
    readonly property string qualityStatus: pane.app ? pane.app.qualityState : "idle"
    readonly property var qualityAiPages: {
        const pages = pane.qualityReport.aiPages
        const out = []
        if (pages) {
            for (let i = 0; i < pages.length; ++i)
                out.push(Number(pages[i]))
        }
        return out
    }
    readonly property var qualityAttention: {
        const items = pane.qualityReport.attention
        const out = []
        if (items) {
            for (let i = 0; i < items.length; ++i)
                out.push(String(items[i]))
        }
        return out
    }
    readonly property var qualityInfo: {
        const items = pane.qualityReport.info
        const out = []
        if (items) {
            for (let i = 0; i < items.length; ++i)
                out.push(String(items[i]))
        }
        return out
    }
    readonly property int qualityAttentionCount: pane.qualityAttention.length
    readonly property int qualityAiCount: pane.qualityAiPages.length
    readonly property int qualityAiPosition: {
        if (pane.qualityAiCount === 0)
            return 0
        const current = pane.readerPageIndex + 1
        for (let i = 0; i < pane.qualityAiPages.length; ++i) {
            if (pane.qualityAiPages[i] === current)
                return i + 1
        }
        for (let i = 0; i < pane.qualityAiPages.length; ++i) {
            if (pane.qualityAiPages[i] > current)
                return i + 1
        }
        return 1
    }

    onReaderItemChanged: {
        pane.readerPageIndex = pane.readerItem ? pane.readerItem.currentPage : 0
    }
    Connections {
        target: pane.readerItem
        enabled: pane.readerItem !== null
        function onCurrentPageChanged() {
            pane.readerPageIndex = pane.readerItem.currentPage
        }
    }

    function jumpToNextAi() {
        const pages = pane.qualityAiPages
        if (pages.length === 0 || !pane.readerItem)
            return
        const current = pane.readerPageIndex + 1
        let target = pages[0]
        for (let i = 0; i < pages.length; ++i) {
            if (pages[i] > current) {
                target = pages[i]
                break
            }
        }
        pane.readerItem.goToPage(Math.max(0, target - 1))
    }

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

            // ----- Chất lượng -----
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s1
                IconButton {
                    objectName: "qualitySectionToggle"
                    implicitWidth: 26
                    implicitHeight: 26
                    Layout.preferredWidth: 26
                    Layout.preferredHeight: 26
                    glyph: pane.qualityOpen ? "chevronDown" : "chevronRight"
                    text: pane.qualityOpen ? pane.tr("qualitySectionCollapse") : pane.tr("qualitySectionExpand")
                    onClicked: pane.qualityOpen = !pane.qualityOpen
                }
                Text {
                    objectName: "qualitySectionTitle"
                    Layout.fillWidth: true
                    text: pane.tr("qualitySectionTitle")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    font.capitalization: Font.AllUppercase
                    elide: Text.ElideRight
                }
            }

            ColumnLayout {
                objectName: "qualitySection"
                Layout.fillWidth: true
                visible: pane.qualityOpen
                spacing: Theme.s2

                Text {
                    objectName: "qualityCheckingText"
                    Layout.fillWidth: true
                    visible: pane.qualityStatus === "checking" || pane.qualityStatus === "idle"
                    text: pane.tr("qualityChecking")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                }
                Text {
                    objectName: "qualityErrorText"
                    Layout.fillWidth: true
                    visible: pane.qualityStatus === "error"
                    text: pane.tr("qualityError")
                    color: Theme.danger
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    wrapMode: Text.WordWrap
                }

                ColumnLayout {
                    id: qualityContent
                    objectName: "qualityContent"
                    Layout.fillWidth: true
                    visible: pane.qualityStatus === "ready"
                    spacing: Theme.s1

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        Text {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            text: pane.tr("qualityPagesLabel")
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            elide: Text.ElideRight
                        }
                        Text {
                            objectName: "qualityPages"
                            text: pane.qualityStatus === "ready" ? String(pane.qualityReport.pages) : ""
                            color: Theme.textColor
                            font.family: Theme.fontMono
                            font.pixelSize: Theme.fsLabel
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        Text {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            text: pane.tr("qualityTocLabel")
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            elide: Text.ElideRight
                        }
                        Text {
                            objectName: "qualityToc"
                            text: pane.qualityStatus !== "ready" ? ""
                                  : (pane.qualityReport.tocEntries >= 0
                                     ? pane.tr("qualityTocValue", { n: pane.qualityReport.tocEntries })
                                     : pane.tr("qualityTocNoData"))
                            color: Theme.textColor
                            font.family: Theme.fontMono
                            font.pixelSize: Theme.fsLabel
                        }
                    }

                    Text {
                        objectName: "qualityTocMatch"
                        Layout.fillWidth: true
                        text: pane.qualityStatus !== "ready" ? ""
                              : (!pane.qualityReport.tocComparable ? pane.tr("qualityTocUnknown")
                                 : pane.qualityReport.tocMatched ? pane.tr("qualityTocMatch")
                                 : pane.tr("qualityTocMismatch"))
                        color: !pane.qualityReport.tocComparable ? Theme.textMuted
                               : pane.qualityReport.tocMatched ? Theme.success : Theme.danger
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        wrapMode: Text.WordWrap
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        Text {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            text: pane.tr("qualityLatexLabel")
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            elide: Text.ElideRight
                        }
                        Text {
                            objectName: "qualityLatexErrors"
                            text: pane.qualityStatus === "ready" ? String(pane.qualityReport.latexErrors) : ""
                            color: pane.qualityReport.latexErrors > 0 ? Theme.danger : Theme.textColor
                            font.family: Theme.fontMono
                            font.pixelSize: Theme.fsLabel
                            font.bold: pane.qualityReport.latexErrors > 0
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        Text {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            text: pane.tr("qualityAiPartsLabel")
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            elide: Text.ElideRight
                        }
                        Text {
                            objectName: "qualityAiParts"
                            text: pane.qualityStatus === "ready" ? String(pane.qualityReport.aiParts) : ""
                            color: Theme.textColor
                            font.family: Theme.fontMono
                            font.pixelSize: Theme.fsLabel
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s1
                        Text {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            text: pane.tr("qualityAttentionLabel")
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            elide: Text.ElideRight
                        }
                        Text {
                            objectName: "qualityAttentionCount"
                            text: pane.qualityStatus === "ready" ? String(pane.qualityReport.attentionCount || 0) : ""
                            color: Theme.textColor
                            font.family: Theme.fontMono
                            font.pixelSize: Theme.fsLabel
                        }
                        IconButton {
                            objectName: "qualityAttentionToggle"
                            visible: pane.qualityStatus === "ready" && pane.qualityAttention.length > 0
                            implicitWidth: 26
                            implicitHeight: 26
                            Layout.preferredWidth: 26
                            Layout.preferredHeight: 26
                            glyph: pane.attentionOpen ? "chevronDown" : "chevronRight"
                            text: pane.attentionOpen ? pane.tr("qualityAttentionCollapse")
                                                     : pane.tr("qualityAttentionExpand")
                            onClicked: pane.attentionOpen = !pane.attentionOpen
                        }
                    }

                    Column {
                        id: attentionColumn
                        objectName: "qualityAttentionList"
                        Layout.fillWidth: true
                        visible: pane.qualityStatus === "ready" && pane.attentionOpen
                                 && pane.qualityAttention.length > 0
                        spacing: Theme.s1
                        Repeater {
                            model: pane.qualityAttention
                            Text {
                                objectName: "qualityAttentionItem"
                                required property var modelData
                                width: attentionColumn.width
                                text: "• " + modelData
                                color: Theme.textColor
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsLabel
                                wrapMode: Text.WordWrap
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s1
                        IconButton {
                            objectName: "qualityInfoToggle"
                            implicitWidth: 26
                            implicitHeight: 26
                            Layout.preferredWidth: 26
                            Layout.preferredHeight: 26
                            glyph: pane.infoOpen ? "chevronDown" : "chevronRight"
                            tint: Theme.textMuted
                            text: pane.infoOpen ? pane.tr("qualityInfoCollapse")
                                                : pane.tr("qualityInfoExpand")
                            onClicked: pane.infoOpen = !pane.infoOpen
                        }
                        Text {
                            objectName: "qualityInfoTitle"
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            text: pane.tr("qualityInfoTitle")
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            elide: Text.ElideRight
                        }
                    }

                    Column {
                        id: infoColumn
                        objectName: "qualityInfoList"
                        Layout.fillWidth: true
                        visible: pane.qualityStatus === "ready" && pane.infoOpen
                                 && pane.qualityInfo.length > 0
                        spacing: Theme.s1
                        Repeater {
                            model: pane.qualityInfo
                            Text {
                                objectName: "qualityInfoItem"
                                required property var modelData
                                width: infoColumn.width
                                text: "• " + modelData
                                color: Theme.textMuted
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsLabel
                                wrapMode: Text.WordWrap
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        AppButton {
                            objectName: "qualityAiJumpButton"
                            Layout.fillWidth: true
                            text: pane.tr("qualityAiJump")
                            font.pixelSize: Theme.fsLabel
                            enabled: pane.qualityStatus === "ready" && pane.qualityAiCount > 0
                            onClicked: pane.jumpToNextAi()
                        }
                        Text {
                            objectName: "qualityAiJumpCount"
                            visible: pane.qualityStatus === "ready" && pane.qualityAiCount > 0
                            text: pane.tr("qualityAiJumpCount", {
                                current: pane.qualityAiPosition,
                                total: pane.qualityAiCount
                            })
                            color: Theme.textColor
                            font.family: Theme.fontMono
                            font.pixelSize: Theme.fsLabel
                        }
                    }

                    Text {
                        objectName: "qualityAiJumpNone"
                        Layout.fillWidth: true
                        visible: pane.qualityStatus === "ready" && pane.qualityAiCount === 0
                        text: pane.tr("qualityAiJumpNone")
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        wrapMode: Text.WordWrap
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: Theme.border
            }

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
