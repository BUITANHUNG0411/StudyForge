pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Home state: choose a lesson, drop target, three steps and recent documents.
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

    function scrollToRecent() {
        var target = recentHeading.y - Theme.s4
        flick.contentY = Math.max(0, Math.min(Math.max(0, flick.contentHeight - flick.height), target))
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
                    Layout.fillWidth: true
                    text: "Học bài thành tài liệu đọc được"
                    color: Theme.textColor
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsDisplay
                    font.bold: true
                    wrapMode: Text.Wrap
                }
                Text {
                    Layout.fillWidth: true
                    text: "Chọn một bài Markdown hoặc thư mục bài học, StudyForge rèn thành PDF có mục lục để bạn đọc và kiểm tra."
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
                    text: "Chọn bài…"
                    variant: "primary"
                    enabled: !root.app || !root.app.busy
                    onClicked: root.chooseLesson()
                }
                AppButton {
                    objectName: "homeChooseFolder"
                    text: "Chọn thư mục…"
                    enabled: !root.app || !root.app.busy
                    onClicked: root.chooseFolder()
                }
                AppButton {
                    objectName: "homeOpenPdf"
                    text: "Mở PDF…"
                    enabled: !root.app || !root.app.busy
                    onClicked: root.choosePdf()
                }
                Item { Layout.fillWidth: true }
                Text {
                    objectName: "homeShortcutHints"
                    text: "Ctrl+O mở bài · Ctrl+Enter chạy"
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    elide: Text.ElideRight
                    Layout.minimumWidth: 0
                }
            }

            // ----- large drop zone (reuses window-wide DropArea) -----
            Button {
                id: dropButton
                objectName: "homeDropZone"
                Layout.fillWidth: true
                Layout.preferredHeight: 88
                padding: 0
                enabled: !root.app || !root.app.busy
                Accessible.name: "Thả hoặc chọn bài học"
                background: Rectangle {
                    radius: Theme.rMd
                    color: root.dropActive ? Theme.surfaceSunken
                         : dropButton.hovered ? Theme.surfaceAlt : Theme.surface
                    border.width: 2
                    border.color: root.dropActive || dropButton.visualFocus ? Theme.accent : Theme.border
                }
                contentItem: Item {
                    ColumnLayout {
                        anchors.centerIn: parent
                        width: Math.min(parent.width - Theme.s5 * 2, 520)
                        spacing: Theme.s1
                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: root.dropActive ? "Thả để chọn bài học" : "Thả bài học vào đây"
                            color: Theme.textColor
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsTitle
                            font.bold: true
                            elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: "Tệp .md hoặc thư mục bài học, hoặc bấm để chọn"
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            elide: Text.ElideRight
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
                    title: "Chọn bài"
                    detail: "Tệp .md hoặc thư mục"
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
                    title: "Rèn"
                    detail: "Một yêu cầu AI duy nhất"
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
                    title: "Đọc & kiểm tra"
                    detail: "PDF có mục lục để kiểm tra"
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
                            label: root.failed ? "Failed" : "Cancelled"
                        }
                        Item { Layout.fillWidth: true }
                        AppButton {
                            text: "Retry (new request)"
                            variant: "primary"
                            enabled: root.app && root.app.lessonPath.length > 0 && !root.app.busy
                            onClicked: root.app.retry()
                        }
                        AppButton {
                            text: "Open output folder"
                            enabled: root.app && root.app.outputDir.length > 0
                            onClicked: root.app.openFolder()
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        text: root.failed ? root.app.errorText : "Run cancelled. You can start again."
                        color: root.failed ? Theme.danger : Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsBody
                    }
                    Text {
                        Layout.fillWidth: true
                        visible: root.failed && root.app.errorKind !== ""
                        text: root.app && root.app.errorKind === "doctor" ? "Environment check failed (doctor)"
                            : root.app && root.app.errorKind === "input" ? "Input error"
                            : root.app && root.app.errorKind === "validation" ? "Generation output failed validation"
                            : root.app && root.app.errorKind === "render" ? "PDF rendering failed"
                            : root.app && root.app.errorKind === "generation" ? "Generation failed"
                            : ""
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                    }
                    Text {
                        objectName: "validationErrorsText"
                        Layout.fillWidth: true
                        visible: root.failed && root.app.validationErrors.length > 0
                        text: root.app && root.app.validationErrors.length > 0
                              ? "Validation errors:\n" + root.app.validationErrors.join("\n") : ""
                        color: Theme.danger
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fsLabel
                        wrapMode: Text.Wrap
                    }
                    Text {
                        Layout.fillWidth: true
                        visible: root.failed && root.app.logPath.length > 0
                        text: root.app && root.app.logPath.length > 0 ? "Log: " + root.app.logPath : ""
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
                    text: "Gần đây"
                    color: Theme.textColor
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsTitle
                    font.bold: true
                    Layout.fillWidth: true
                }
                Text {
                    visible: root.app && root.app.history.length > 0
                    text: root.app ? root.app.history.length + " tài liệu" : ""
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                }
            }

            Text {
                Layout.fillWidth: true
                visible: !root.app || root.app.history.length === 0
                text: "Các tài liệu đã tạo sẽ xuất hiện ở đây."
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
                                        anchors.margins: Theme.s1
                                        source: card.modelData.thumbnail ? card.modelData.thumbnail : ""
                                        fillMode: Image.PreserveAspectFit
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
                                                  ? card.modelData.pageCount + " trang" : ""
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
                                              ? "Đã đọc " + Math.round((card.modelData.progress || 0) * 100)
                                                + "% · Trang " + (card.modelData.lastPage + 1)
                                                + "/" + card.modelData.pageCount
                                              : "Chưa đọc"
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
                                            label: (card.modelData.warnings ? card.modelData.warnings.length : 0) + " cảnh báo"
                                        }
                                        StatusChip {
                                            visible: card.modelData.validationErrors && card.modelData.validationErrors.length > 0
                                            kind: "error"
                                            label: (card.modelData.validationErrors ? card.modelData.validationErrors.length : 0) + " lỗi kiểm tra"
                                        }
                                        StatusChip {
                                            visible: (card.modelData.latexErrors || 0) > 0
                                            kind: "error"
                                            label: (card.modelData.latexErrors || 0) + " lỗi LaTeX"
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
