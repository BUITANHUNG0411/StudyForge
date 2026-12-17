pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Right context pane while reading: collapsible "Lần chạy" and "Xưởng" sections.
Rectangle {
    id: pane
    objectName: "readContextPane"
    property var app
    property bool runOpen: true
    property bool workshopOpen: true

    radius: Theme.rMd
    color: Theme.surfaceAlt
    border.width: 1
    border.color: Theme.border

    function runRows() {
        const a = pane.app
        if (!a)
            return []
        const rows = []
        if (a.model && a.model.length)
            rows.push({ k: "Model", v: a.model, tip: "Model đã cấu hình" })
        if (a.actualModel && a.actualModel.length)
            rows.push({ k: "Model thực tế", v: a.actualModel, tip: "Model nhà cung cấp báo về" })
        if (a.requests >= 0)
            rows.push({ k: "Yêu cầu", v: "" + a.requests, tip: "Số yêu cầu AI của pipeline" })
        if (a.auxiliaryRequests >= 0)
            rows.push({ k: "Yêu cầu phụ", v: "" + a.auxiliaryRequests, tip: "Yêu cầu phụ do nhà cung cấp báo về" })
        if (a.tokensInput >= 0)
            rows.push({ k: "Token vào", v: "" + a.tokensInput, tip: "Token đầu vào" })
        if (a.tokensOutput >= 0)
            rows.push({ k: "Token ra", v: "" + a.tokensOutput, tip: "Token đầu ra" })
        if (a.tokensReasoning >= 0)
            rows.push({ k: "Token suy luận", v: "" + a.tokensReasoning, tip: "Token suy luận" })
        if (a.tokensCacheRead >= 0)
            rows.push({ k: "Cache đọc", v: "" + a.tokensCacheRead, tip: "Token đọc từ cache" })
        if (a.tokensCacheWrite >= 0)
            rows.push({ k: "Cache ghi", v: "" + a.tokensCacheWrite, tip: "Token ghi vào cache" })
        if (a.contextWindow > 0)
            rows.push({ k: "Ngữ cảnh", v: "" + a.contextWindow, tip: "Giới hạn ngữ cảnh của model" })
        if (a.elapsedSeconds >= 0)
            rows.push({ k: "Thời gian", v: a.elapsedSeconds.toFixed(1) + " s", tip: "Thời gian chạy" })
        if (a.fixRounds >= 0)
            rows.push({ k: "Sửa lỗi", v: "" + a.fixRounds, tip: "Số vòng sửa lỗi" })
        if (a.reportedCost >= 0)
            rows.push({ k: "Chi phí", v: "" + a.reportedCost, tip: "Chi phí nhà cung cấp báo về" })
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
                    text: pane.runOpen ? "Thu gọn Lần chạy" : "Mở Lần chạy"
                    onClicked: pane.runOpen = !pane.runOpen
                }
                Text {
                    Layout.fillWidth: true
                    text: "LẦN CHẠY"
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
                            text: runRow.modelData.tip + "\nClick to copy"
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    visible: pane.runRows().length === 0
                    text: "Chưa có dữ liệu lần chạy cho tài liệu này."
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    wrapMode: Text.Wrap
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
                        label: pane.app ? pane.app.warnings.length + " cảnh báo" : ""
                    }
                    StatusChip {
                        visible: pane.app && pane.app.validationErrors.length > 0
                        kind: "error"
                        label: pane.app ? pane.app.validationErrors.length + " lỗi kiểm tra" : ""
                    }
                    StatusChip {
                        visible: pane.app && pane.app.latexErrors > 0
                        kind: "error"
                        label: pane.app ? pane.app.latexErrors + " lỗi LaTeX" : ""
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: Theme.border
            }

            // ----- Xưởng -----
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s1
                IconButton {
                    objectName: "workshopSectionToggle"
                    implicitWidth: 26
                    implicitHeight: 26
                    Layout.preferredWidth: 26
                    Layout.preferredHeight: 26
                    glyph: pane.workshopOpen ? "chevronDown" : "chevronRight"
                    text: pane.workshopOpen ? "Thu gọn Xưởng" : "Mở Xưởng"
                    onClicked: pane.workshopOpen = !pane.workshopOpen
                }
                Text {
                    Layout.fillWidth: true
                    text: "XƯỞNG"
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    font.capitalization: Font.AllUppercase
                    elide: Text.ElideRight
                }
            }

            WorkshopPanel {
                objectName: "readWorkshopPanel"
                mascotObjectName: "readMascot"
                Layout.fillWidth: true
                visible: pane.workshopOpen
                showHeader: false
                mascotScale: 4
                app: pane.app
            }
        }
    }
}
