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
                        width: Math.min(parent.width - Theme.s5 * 2, 560)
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
                            Layout.fillWidth: true
                            spacing: Theme.s1
                            Text {
                                Layout.fillWidth: true
                                text: root.dropActive ? root.tr("dropActiveTitle") : root.tr("dropTitle")
                                color: Theme.textColor
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsTitle
                                font.bold: true
                                elide: Text.ElideRight
                            }
                            Text {
                                Layout.fillWidth: true
                                text: root.tr("dropHint")
                                color: Theme.textMuted
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsLabel
                                elide: Text.ElideRight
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
                        Item { Layout.fillWidth: true }
                        AppButton {
                            text: root.tr("retryNewRequest")
                            variant: "primary"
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
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: root.failed ? root.app.errorText : root.tr("cancelledMessage")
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
                        objectName: "validationErrorsText"
                        Layout.fillWidth: true
                        visible: root.failed && root.app.validationErrors.length > 0
                        text: root.app && root.app.validationErrors.length > 0
                              ? root.tr("validationErrorsHeader") + "\n" + root.app.validationErrors.join("\n") : ""
                        color: Theme.danger
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fsLabel
                        wrapMode: Text.Wrap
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

                Repeater {
                    model: root.app ? root.app.history : []
                    delegate: ItemDelegate {
                        id: card
                        objectName: "recentCard"
                        required property var modelData
                        required property int index
                        width: Math.max(180, (recentFlow.width - Theme.s3 * (recentFlow.columns - 1)) / recentFlow.columns)
                        implicitHeight: 212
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
                                        verticalAlignment: Image.AlignTop
                                        horizontalAlignment: Image.AlignHCenter
                                        smooth: true
                                        visible: String(thumbImage.source).length > 0
                                        Accessible.ignored: true
                                    }
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: Theme.s1
                                    Text {
                                        Layout.fillWidth: true
                                        text: card.modelData.title || ""
                                        color: Theme.textColor
                                        font.family: Theme.fontUi
                                        font.pixelSize: Theme.fsBody
                                        font.bold: true
                                        elide: Text.ElideRight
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
                                        text: card.modelData.lastPage >= 0 && card.modelData.pageCount > 0
                                              ? root.tr("readingProgressCard", {
                                                    percent: Math.round((card.modelData.progress || 0) * 100),
                                                    current: card.modelData.lastPage + 1,
                                                    total: card.modelData.pageCount
                                                })
                                              : root.tr("unread")
                                        color: Theme.textMuted
                                        font.family: Theme.fontUi
                                        font.pixelSize: Theme.fsLabel
                                        elide: Text.ElideRight
                                    }
                                    Flow {
                                        Layout.fillWidth: true
                                        spacing: Theme.s1
                                        visible: (card.modelData.warnings ? card.modelData.warnings.length : 0) > 0
                                              || (card.modelData.validationErrors ? card.modelData.validationErrors.length : 0) > 0
                                              || (card.modelData.latexErrors || 0) > 0
                                        StatusChip {
                                            visible: card.modelData.warnings && card.modelData.warnings.length > 0
                                            kind: "warning"
                                            label: root.tr("chipWarnings", { n: card.modelData.warnings ? card.modelData.warnings.length : 0 })
                                        }
                                        StatusChip {
                                            visible: card.modelData.validationErrors && card.modelData.validationErrors.length > 0
                                            kind: "error"
                                            label: root.tr("chipValidationErrors", { n: card.modelData.validationErrors ? card.modelData.validationErrors.length : 0 })
                                        }
                                        StatusChip {
                                            visible: (card.modelData.latexErrors || 0) > 0
                                            kind: "error"
                                            label: root.tr("chipLatexErrors", { n: card.modelData.latexErrors || 0 })
                                        }
                                    }
                                }
                            }
                        }
                        onClicked: if (root.app && !root.app.busy) root.app.openHistory(index)
                    }
                }
            }
        }
    }
}
