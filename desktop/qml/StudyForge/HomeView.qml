pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Home state: choose a lesson, draw attention to the drop target, three steps
// and recent documents.
Item {
    id: root
    objectName: "homeView"
    property var app
    property bool dropActive: false
    signal chooseLesson()
    signal chooseFolder()
    signal choosePdf()

    readonly property bool failed: app && app.state === Controller.Failed
    readonly property bool cancelled: app && app.state === Controller.Cancelled

    function tr(key, args) {
        var s = root.app ? root.app.tr(key) : key
        if (args) {
            for (let k in args)
                s = s.split("{" + k + "}").join(String(args[k]))
        }
        return s
    }

    function errorKindText(kind) {
        if (kind === "doctor") return root.tr("errorKindDoctor")
        if (kind === "input") return root.tr("errorKindInput")
        if (kind === "validation") return root.tr("errorKindValidation")
        if (kind === "render") return root.tr("errorKindRender")
        if (kind === "generation") return root.tr("errorKindGeneration")
        return ""
    }

    property var deleteTarget: null
    property bool deleteWholeLesson: false

    function deleteBody() {
        if (!root.deleteTarget)
            return ""
        var title = String(root.deleteTarget.title || "")
        if (root.deleteWholeLesson)
            return root.tr("trashDialogLessonBody", {
                title: title,
                count: root.deleteTarget.runCount || 1
            })
        return root.tr("trashDialogRunBody", {
            title: title,
            when: String(root.deleteTarget.when || "")
        })
    }

    component StepCard: Rectangle {
        id: step
        property string number: ""
        property string title: ""
        property string detail: ""
        Layout.fillWidth: true
        Layout.preferredHeight: 76
        radius: Theme.rMd
        color: Theme.surfaceAlt
        border.width: 1
        border.color: Theme.border
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Theme.s2
            spacing: 2
            Text {
                text: step.number
                color: Theme.teal
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsLabel
                font.bold: true
            }
            Text {
                text: step.title
                color: Theme.textColor
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsBody
                font.bold: true
                Layout.fillWidth: true
                elide: Text.ElideRight
            }
            Text {
                text: step.detail
                color: Theme.textMuted
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsLabel
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        clip: true
        contentWidth: width
        contentHeight: homeColumn.implicitHeight + Theme.s4 * 2
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: homeColumn
            x: Theme.s4
            y: Theme.s4
            width: flick.width - Theme.s4 * 2
            spacing: Theme.s2

            // ----- heading, explanation, actions -----
            ColumnLayout {
                Layout.fillWidth: true
                spacing: Theme.s1
                Text {
                    objectName: "homeHeading"
                    Layout.fillWidth: true
                    text: root.tr("homeHeading")
                    color: Theme.textColor
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsDisplay
                    font.bold: true
                    wrapMode: Text.Wrap
                }
                Text {
                    Layout.fillWidth: true
                    text: root.tr("homeExplanation")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsBody
                    wrapMode: Text.Wrap
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s2
                AppButton {
                    objectName: "homeChooseLesson"
                    text: root.tr("chooseLesson")
                    variant: "primary"
                    enabled: !root.app || !root.app.busy
                    onClicked: root.chooseLesson()
                }
                AppButton {
                    objectName: "homeChooseFolder"
                    text: root.tr("chooseFolder")
                    enabled: !root.app || !root.app.busy
                    onClicked: root.chooseFolder()
                }
                AppButton {
                    objectName: "homeOpenPdf"
                    text: root.tr("openPdf")
                    enabled: !root.app || !root.app.busy
                    onClicked: root.choosePdf()
                }
                Item { Layout.fillWidth: true }
                Text {
                    objectName: "homeShortcutHints"
                    text: root.tr("homeShortcuts")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    elide: Text.ElideRight
                    Layout.minimumWidth: 0
                }
            }

            // ----- large dashed drop zone (reuses window-wide DropArea) -----
            Button {
                id: dropButton
                objectName: "homeDropZone"
                Layout.fillWidth: true
                Layout.preferredHeight: 88
                padding: 0
                enabled: !root.app || !root.app.busy
                Accessible.name: root.tr("dropAccessible")
                background: Rectangle {
                    radius: Theme.rMd
                    color: Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b,
                                    root.dropActive || dropButton.hovered
                                    ? (Theme.dark ? 0.20 : 0.12)
                                    : (Theme.dark ? 0.09 : 0.06))
                    Canvas {
                        id: dropBorder
                        anchors.fill: parent
                        property bool activeDrop: root.dropActive
                        property bool hovered: dropButton.hovered
                        property bool focused: dropButton.visualFocus
                        property bool dark: Theme.dark
                        onActiveDropChanged: requestPaint()
                        onHoveredChanged: requestPaint()
                        onFocusedChanged: requestPaint()
                        onDarkChanged: requestPaint()
                        onPaint: {
                            var ctx = getContext("2d")
                            ctx.reset()
                            var w = width, h = height, r = Theme.rMd
                            var lw = dropButton.visualFocus ? 3 : 2
                            var inset = lw / 2 + 1
                            ctx.clearRect(0, 0, w, h)
                            ctx.lineWidth = lw
                            ctx.strokeStyle = (root.dropActive || dropButton.hovered || dropButton.visualFocus)
                                    ? Theme.accent
                                    : Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b,
                                              Theme.dark ? 0.80 : 0.62)
                            ctx.lineCap = "round"
                            ctx.setLineDash([8, 6])
                            ctx.beginPath()
                            ctx.moveTo(inset + r, inset)
                            ctx.lineTo(w - inset - r, inset)
                            ctx.quadraticCurveTo(w - inset, inset, w - inset, inset + r)
                            ctx.lineTo(w - inset, h - inset - r)
                            ctx.quadraticCurveTo(w - inset, h - inset, w - inset - r, h - inset)
                            ctx.lineTo(inset + r, h - inset)
                            ctx.quadraticCurveTo(inset, h - inset, inset, h - inset - r)
                            ctx.lineTo(inset, inset + r)
                            ctx.quadraticCurveTo(inset, inset, inset + r, inset)
                            ctx.closePath()
                            ctx.stroke()
                            ctx.setLineDash([])
                        }
                    }
                }
                contentItem: Item {
                    RowLayout {
                        anchors.centerIn: parent
                        spacing: Theme.s3
                        Canvas {
                            id: dropIcon
                            implicitWidth: 34
                            implicitHeight: 34
                            Layout.preferredWidth: 34
                            Layout.preferredHeight: 34
                            Layout.alignment: Qt.AlignVCenter
                            onPaint: {
                                var ctx = getContext("2d")
                                ctx.reset()
                                var w = width, h = height, cx = w / 2
                                ctx.strokeStyle = Theme.accent
                                ctx.lineWidth = 2.2
                                ctx.lineCap = "round"
                                ctx.lineJoin = "round"
                                ctx.beginPath()
                                ctx.moveTo(cx, h * 0.62)
                                ctx.lineTo(cx, h * 0.20)
                                ctx.stroke()
                                ctx.beginPath()
                                ctx.moveTo(cx - 7, h * 0.32)
                                ctx.lineTo(cx, h * 0.19)
                                ctx.lineTo(cx + 7, h * 0.32)
                                ctx.stroke()
                                ctx.beginPath()
                                ctx.moveTo(w * 0.20, h * 0.68)
                                ctx.lineTo(w * 0.20, h * 0.85)
                                ctx.lineTo(w * 0.80, h * 0.85)
                                ctx.lineTo(w * 0.80, h * 0.68)
                                ctx.stroke()
                            }
                            Connections {
                                target: Theme
                                function onDarkChanged() { dropIcon.requestPaint() }
                            }
                        }
                        ColumnLayout {
                            Layout.alignment: Qt.AlignVCenter
                            spacing: Theme.s1
                            Text {
                                text: root.dropActive ? root.tr("dropActiveTitle") : root.tr("dropTitle")
                                color: Theme.textColor
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsTitle
                                font.bold: true
                            }
                            Text {
                                text: root.tr("dropHint")
                                color: Theme.textMuted
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsLabel
                            }
                        }
                    }
                }
                onClicked: root.chooseLesson()
            }

            // ----- three short step cards -----
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s2
                StepCard {
                    number: "1"
                    title: root.tr("stepChooseTitle")
                    detail: root.tr("stepChooseDetail")
                }
                Text {
                    text: "→"
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsTitle
                    Layout.alignment: Qt.AlignVCenter
                }
                StepCard {
                    number: "2"
                    title: root.tr("stepForgeTitle")
                    detail: root.tr("stepForgeDetail")
                }
                Text {
                    text: "→"
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsTitle
                    Layout.alignment: Qt.AlignVCenter
                }
                StepCard {
                    number: "3"
                    title: root.tr("stepReadTitle")
                    detail: root.tr("stepReadDetail")
                }
            }

            // ----- failure / cancellation diagnostics -----
            Rectangle {
                objectName: "homeDiagnostics"
                Layout.fillWidth: true
                visible: root.failed || root.cancelled
                implicitHeight: diagnostics.implicitHeight + Theme.s3 * 2
                radius: Theme.rMd
                color: Theme.surfaceAlt
                border.width: 1
                border.color: root.failed ? Theme.danger : Theme.warning
                ColumnLayout {
                    id: diagnostics
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: Theme.s3
                    spacing: Theme.s2
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        StatusChip {
                            kind: root.failed ? "error" : "warning"
                            label: root.failed ? root.tr("failedChip") : root.tr("cancelledChip")
                        }
                        Text {
                            objectName: "homeValidationErrorText"
                            Layout.fillWidth: true
                            visible: root.failed && root.app
                                     && root.app.plainValidationError.length > 0
                            text: root.app ? root.app.plainValidationError : ""
                            color: Theme.danger
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            wrapMode: Text.Wrap
                            maximumLineCount: 2
                            elide: Text.ElideRight
                        }
                        AppButton {
                            objectName: "homeRevalidateButton"
                            text: root.tr("revalidateAction")
                            variant: "primary"
                            visible: root.failed && root.app && root.app.canRevalidate
                            enabled: !root.app.busy
                            onClicked: root.app.revalidate()
                        }
                        AppButton {
                            objectName: "homeRetryButton"
                            text: root.tr("retryNewRequest")
                            variant: "ghost"
                            enabled: root.app && root.app.lessonPath.length > 0 && !root.app.busy
                            onClicked: root.app.retry()
                        }
                        AppButton {
                            text: root.tr("openOutputFolder")
                            enabled: root.app && root.app.outputDir.length > 0
                            onClicked: root.app.openFolder()
                        }
                    }
                    Text {
                        objectName: "homeUnverifiedNote"
                        Layout.fillWidth: true
                        visible: root.app && root.app.sourceUnverified
                        text: root.tr("revalidateUnverifiedSource")
                        color: Theme.warning
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        wrapMode: Text.Wrap
                    }
                    Text {
                        objectName: "homeDiagnosticsText"
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: root.failed
                              ? (root.app.plainError.length > 0 ? root.app.plainError : root.app.errorText)
                              : root.tr("cancelledMessage")
                        color: root.failed ? Theme.danger : Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsBody
                    }
                    Text {
                        Layout.fillWidth: true
                        visible: root.failed && root.app.errorKind !== ""
                        text: root.app ? root.errorKindText(root.app.errorKind) : ""
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                    }
                    Text {
                        Layout.fillWidth: true
                        visible: root.failed && root.app.logPath.length > 0
                        text: root.app && root.app.logPath.length > 0
                              ? root.tr("logPrefix", { path: root.app.logPath }) : ""
                        color: Theme.textMuted
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fsLabel
                        elide: Text.ElideMiddle
                    }
                }
            }

            // ----- recent documents grid -----
            RowLayout {
                id: recentHeading
                Layout.fillWidth: true
                spacing: Theme.s2
                Text {
                    text: root.tr("recentTitle")
                    color: Theme.textColor
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsTitle
                    font.bold: true
                    Layout.fillWidth: true
                }
                Text {
                    visible: root.app && root.app.history.length > 0
                    text: root.app ? root.tr("docCount", { n: root.app.history.length }) : ""
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                }
            }

            Rectangle {
                objectName: "trashNotice"
                Layout.fillWidth: true
                visible: root.app && root.app.trashMessage.length > 0
                implicitHeight: trashNoticeText.implicitHeight + Theme.s3 * 2
                radius: Theme.rMd
                color: Theme.surfaceAlt
                border.width: 1
                border.color: root.app && root.app.trashMessageError ? Theme.danger : Theme.success
                Text {
                    id: trashNoticeText
                    objectName: "trashNoticeText"
                    anchors.fill: parent
                    anchors.margins: Theme.s3
                    text: root.app ? root.app.trashMessage : ""
                    color: root.app && root.app.trashMessageError ? Theme.danger : Theme.success
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsBody
                    wrapMode: Text.Wrap
                    verticalAlignment: Text.AlignVCenter
                }
            }

            Text {
                Layout.fillWidth: true
                visible: !root.app || root.app.history.length === 0
                text: root.tr("recentEmpty")
                color: Theme.textMuted
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsBody
                wrapMode: Text.Wrap
            }

            Flow {
                id: recentFlow
                objectName: "recentGrid"
                Layout.fillWidth: true
                spacing: Theme.s3
                readonly property int columns: Math.max(1, Math.min(3, Math.floor(width / 230)))
                readonly property int normalCardHeight: 240
                readonly property int tallCardHeight: 296

                function cardHeightFor(index) {
                    if (!root.app || index < 0)
                        return normalCardHeight
                    const list = root.app.history
                    const row = Math.floor(index / columns)
                    const start = row * columns
                    const end = Math.min(list.length, start + columns)
                    for (let i = start; i < end; ++i) {
                        if (list[i] && list[i].canRevalidate)
                            return tallCardHeight
                    }
                    return normalCardHeight
                }

                Repeater {
                    model: root.app ? root.app.history : []
                    delegate: ItemDelegate {
                        id: card
                        objectName: "recentCard"
                        required property var modelData
                        required property int index
                        width: Math.max(180, (recentFlow.width - Theme.s3 * (recentFlow.columns - 1)) / recentFlow.columns)
                        implicitHeight: recentFlow.cardHeightFor(card.index)
                        hoverEnabled: true
                        padding: 0
                        enabled: root.app ? !root.app.busy : false
                        Accessible.name: (modelData.title || "") + ", " + (modelData.when || "")
                        background: Rectangle {
                            radius: Theme.rMd
                            color: card.hovered ? Theme.surfaceAlt : Theme.surface
                            border.width: card.visualFocus ? 2 : 1
                            border.color: card.visualFocus ? Theme.accent : Theme.border
                        }
                        contentItem: Item {
                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: Theme.s2
                                spacing: Theme.s2

                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 92
                                    radius: Theme.rSm
                                    color: Theme.surfaceSunken
                                    clip: true
                                    Image {
                                        id: thumbImage
                                        anchors.fill: parent
                                        source: card.modelData.thumbnail ? card.modelData.thumbnail : ""
                                        fillMode: Image.PreserveAspectCrop
                                        verticalAlignment: Image.AlignVCenter
                                        horizontalAlignment: Image.AlignHCenter
                                        smooth: true
                                        visible: String(thumbImage.source).length > 0
                                        Accessible.ignored: true
                                    }
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: Theme.s1
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Theme.s1
                                        Text {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0
                                            text: card.modelData.title || ""
                                            color: Theme.textColor
                                            font.family: Theme.fontUi
                                            font.pixelSize: Theme.fsBody
                                            font.bold: true
                                            elide: Text.ElideRight
                                        }
                                        IconButton {
                                            objectName: "recentDeleteButton"
                                            glyph: "trash"
                                            tint: Theme.textMuted
                                            text: root.tr("deleteAction")
                                            implicitWidth: 26
                                            implicitHeight: 26
                                            Layout.preferredWidth: 26
                                            Layout.preferredHeight: 26
                                            enabled: root.app && !root.app.busy
                                            Accessible.name: root.tr("deleteLessonAccessible", {
                                                title: card.modelData.title || ""
                                            })
                                            onClicked: {
                                                root.deleteTarget = card.modelData
                                                root.deleteWholeLesson = false
                                                trashDialog.open()
                                            }
                                        }
                                    }
                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Theme.s2
                                        Text {
                                            text: card.modelData.pageCount > 0
                                                  ? root.tr("pageCount", { n: card.modelData.pageCount }) : ""
                                            color: Theme.textMuted
                                            font.family: Theme.fontUi
                                            font.pixelSize: Theme.fsLabel
                                        }
                                        Item { Layout.fillWidth: true }
                                        Text {
                                            text: card.modelData.when || ""
                                            color: Theme.textMuted
                                            font.family: Theme.fontUi
                                            font.pixelSize: Theme.fsLabel
                                        }
                                    }
                                    Rectangle {
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 4
                                        visible: card.modelData.failed !== true
                                        radius: 2
                                        color: Theme.surfaceSunken
                                        Rectangle {
                                            width: parent.width * Math.max(0, Math.min(1, card.modelData.progress || 0))
                                            height: parent.height
                                            radius: parent.radius
                                            color: Theme.accent
                                        }
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: card.modelData.failed === true
                                              ? root.tr("failedRunDetail")
                                              : (card.modelData.lastPage >= 0 && card.modelData.pageCount > 0
                                                 ? root.tr("readingProgressCard", {
                                                       percent: Math.round((card.modelData.progress || 0) * 100),
                                                       current: card.modelData.lastPage + 1,
                                                       total: card.modelData.pageCount
                                                   })
                                                 : root.tr("unread"))
                                        color: card.modelData.failed === true ? Theme.danger : Theme.textMuted
                                        font.family: Theme.fontUi
                                        font.pixelSize: Theme.fsLabel
                                        elide: Text.ElideRight
                                    }
                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: Theme.s1
                                        visible: card.modelData.failed === true
                                              || (card.modelData.warnings ? card.modelData.warnings.length : 0) > 0
                                              || (card.modelData.validationErrors ? card.modelData.validationErrors.length : 0) > 0
                                              || (card.modelData.latexErrors || 0) > 0
                                        StatusChip {
                                            visible: card.modelData.failed === true
                                            kind: "error"
                                            label: root.tr("failedChip")
                                        }
                                        StatusChip {
                                            visible: card.modelData.warnings && card.modelData.warnings.length > 0
                                            kind: "warning"
                                            label: root.tr("chipWarnings", { n: card.modelData.warnings ? card.modelData.warnings.length : 0 })
                                        }
                                        StatusChip {
                                            visible: card.modelData.validationErrors && card.modelData.validationErrors.length > 0
                                            kind: "error"
                                            label: card.modelData.failed === true
                                                   ? root.tr("chipValidationErrors", { n: card.modelData.validationErrors ? card.modelData.validationErrors.length : 0 })
                                                   : root.tr("chipQualityAttention", { n: card.modelData.validationErrors ? card.modelData.validationErrors.length : 0 })
                                        }
                                        StatusChip {
                                            visible: (card.modelData.latexErrors || 0) > 0
                                            kind: "error"
                                            label: card.modelData.failed === true
                                                   ? root.tr("chipLatexErrors", { n: card.modelData.latexErrors || 0 })
                                                   : root.tr("chipQualityAttention", { n: card.modelData.latexErrors || 0 })
                                        }
                                    }
                                    AppButton {
                                        objectName: "recentRevalidateButton"
                                        Layout.fillWidth: true
                                        visible: card.modelData.canRevalidate === true
                                        text: root.tr("revalidateAction")
                                        variant: "primary"
                                        implicitHeight: 28
                                        font.pixelSize: Theme.fsLabel
                                        enabled: root.app && !root.app.busy
                                        onClicked: {
                                            if (root.app && !root.app.busy)
                                                root.app.revalidateHistory(card.index)
                                        }
                                    }
                                }
                            }
                        }
                        onClicked: if (root.app && !root.app.busy && card.modelData.pdfPath)
                                       root.app.openHistory(index)
                    }
                }
            }
        }
    }

    Popup {
        id: trashDialog
        objectName: "trashDialog"
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(520, Math.max(320, root.width - Theme.s6 * 2))
        padding: Theme.s5
        closePolicy: Popup.CloseOnEscape
        background: Rectangle {
            color: Theme.surface
            radius: Theme.rLg
            border.width: 1
            border.color: Theme.border
        }
        contentItem: ColumnLayout {
            spacing: Theme.s3
            Text {
                objectName: "trashDialogTitle"
                Layout.fillWidth: true
                text: root.tr("trashDialogTitle")
                color: Theme.textColor
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsTitle
                font.bold: true
            }
            Text {
                objectName: "trashDialogBody"
                Layout.fillWidth: true
                text: root.deleteBody()
                color: Theme.textColor
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsBody
                wrapMode: Text.Wrap
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s2
                AppButton {
                    objectName: "trashScopeRun"
                    Layout.fillWidth: true
                    text: root.tr("trashScopeRun")
                    variant: root.deleteWholeLesson ? "ghost" : "primary"
                    onClicked: root.deleteWholeLesson = false
                }
                AppButton {
                    objectName: "trashScopeLesson"
                    Layout.fillWidth: true
                    text: root.tr("trashScopeLesson", {
                        n: root.deleteTarget ? (root.deleteTarget.runCount || 1) : 1
                    })
                    variant: root.deleteWholeLesson ? "primary" : "ghost"
                    onClicked: root.deleteWholeLesson = true
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s2
                Item { Layout.fillWidth: true }
                AppButton {
                    id: trashCancel
                    objectName: "trashCancelButton"
                    text: root.tr("cancel")
                    focus: true
                    onClicked: trashDialog.close()
                }
                AppButton {
                    objectName: "trashConfirmButton"
                    text: root.tr("trashConfirmAction")
                    variant: "danger"
                    onClicked: {
                        var target = root.deleteTarget || {}
                        var whole = root.deleteWholeLesson
                        var path = whole ? String(target.lessonDir || "")
                                         : String(target.outputDir || "")
                        trashDialog.close()
                        if (!root.app || !path)
                            return
                        if (whole)
                            root.app.trashLesson(path)
                        else
                            root.app.trashRun(path)
                    }
                }
            }
        }
        onOpened: trashCancel.forceActiveFocus()
    }
}
