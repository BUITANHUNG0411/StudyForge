import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Pdf

ApplicationWindow {
    id: win
    width: 1180; height: 760
    minimumWidth: 720; minimumHeight: 520
    visible: true
    title: "StudyForge — prototype"
    color: Theme.surfaceSunken

    // Bind design-system theme to the controller.
    Binding { target: Theme; property: "dark"; value: app.dark }

    readonly property bool narrow: width < 900
    property bool railOpen: true
    property bool promptOpen: false
    readonly property bool showRail: railOpen && !narrow

    // ---- keyboard shortcuts ----
    Shortcut { sequence: "Ctrl+Return"; onActivated: if (!app.busy) app.run() }
    Shortcut { sequence: "Esc"; onActivated: if (app.busy) app.cancel() }
    Shortcut { sequence: "Ctrl+D"; onActivated: app.toggleTheme() }
    Shortcut { sequence: "Ctrl+P"; onActivated: win.promptOpen = !win.promptOpen }
    Shortcut { sequence: "Ctrl+="; onActivated: reader.zoom(1.15) }
    Shortcut { sequence: "Ctrl+-"; onActivated: reader.zoom(1 / 1.15) }

    // ---- drag & drop of a lesson file ----
    DropArea {
        anchors.fill: parent
        onDropped: function(drop) {
            if (drop.hasUrls && drop.urls.length > 0) app.setPath(drop.urls[0].toString())
        }
    }

    FileDialog {
        id: filePicker; nameFilters: ["Markdown (*.md)"]
        onAccepted: app.setPath(selectedFile.toString())
    }
    FolderDialog { id: folderPicker; onAccepted: app.setPath(selectedFolder.toString()) }
    FolderDialog { id: outPicker; onAccepted: app.setOutputDir(selectedFolder.toString()) }

    // ========================= layout =========================
    Rectangle {
        id: captureRoot
        objectName: "captureRoot"
        anchors.fill: parent
        color: Theme.surfaceSunken

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.s4
        spacing: Theme.s3

        // ---------- top import + run bar ----------
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: bar.implicitHeight + Theme.s4 * 2
            radius: Theme.rLg
            color: Theme.surface
            border.width: 1; border.color: Theme.border
            RowLayout {
                id: bar
                anchors.fill: parent
                anchors.margins: Theme.s4
                spacing: Theme.s3
                Text {
                    text: "StudyForge"
                    color: Theme.textColor
                    font.family: Theme.fontUi; font.pixelSize: Theme.fsTitle; font.bold: true
                }
                IconButton {
                    glyph: showRail ? "chevronRight" : "chevronRight"
                    text: win.railOpen ? "Ẩn thanh bên" : "Hiện thanh bên"
                    enabled: !win.narrow
                    onClicked: win.railOpen = !win.railOpen
                }
                TextField {
                    id: pathField
                    Layout.fillWidth: true
                    text: app.lessonPath
                    placeholderText: "Kéo thả, hoặc chọn tệp .md / thư mục bài học"
                    color: Theme.textColor
                    placeholderTextColor: Theme.textMuted
                    font.family: Theme.fontUi; font.pixelSize: Theme.fsBody
                    enabled: !app.busy
                    Accessible.name: "Đường dẫn bài học"
                    background: Rectangle {
                        radius: Theme.rMd; color: Theme.surfaceSunken
                        border.width: pathField.activeFocus ? 2 : 1
                        border.color: pathField.activeFocus ? Theme.accent : Theme.border
                    }
                    onAccepted: if (!app.busy) app.run()
                    onTextChanged: if (text !== app.lessonPath) app.setPath(text)
                }
                AppButton { text: "Tệp…"; enabled: !app.busy; onClicked: filePicker.open() }
                AppButton { text: "Thư mục…"; enabled: !app.busy; onClicked: folderPicker.open() }
                AppButton {
                    text: app.busy ? "Đang chạy…" : (app.stage === "Failed" ? "Thử lại" : "Chạy")
                    variant: "primary"; enabled: !app.busy
                    onClicked: app.stage === "Failed" ? app.retry() : app.run()
                }
                AppButton { text: "Huỷ"; variant: "danger"; visible: app.busy; onClicked: app.cancel() }
                Rectangle { width: 1; Layout.fillHeight: true; color: Theme.border }
                CheckBox {
                    id: failToggle
                    text: "Mô phỏng lỗi"
                    checked: app.failMode
                    enabled: !app.busy
                    onToggled: app.setFailMode(checked)
                    contentItem: Text {
                        text: failToggle.text; color: Theme.textMuted
                        font.family: Theme.fontUi; font.pixelSize: Theme.fsLabel
                        leftPadding: failToggle.indicator.width + Theme.s1
                        verticalAlignment: Text.AlignVCenter
                    }
                }
                IconButton { glyph: app.dark ? "sun" : "moon"; text: "Đổi giao diện sáng/tối"; onClicked: app.toggleTheme() }
                IconButton { glyph: "folder"; text: "Cài đặt"; onClicked: settings.open() }
            }
        }

        // ---------- working strip (only while busy) ----------
        Rectangle {
            Layout.fillWidth: true
            visible: app.busy
            implicitHeight: 48
            radius: Theme.rMd
            color: Theme.surface
            border.width: 1; border.color: Theme.border
            RowLayout {
                anchors.fill: parent; anchors.margins: Theme.s3; spacing: Theme.s3
                StatusChip { state: "working"; label: app.stage }
                ProgressBar {
                    Layout.fillWidth: true
                    from: 0; to: 1; value: app.progress
                    background: Rectangle { implicitHeight: 6; radius: 3; color: Theme.surfaceSunken }
                    contentItem: Item {
                        Rectangle { width: parent.width * app.progress; height: 6; radius: 3; color: Theme.working }
                    }
                }
                Text { text: Math.round(app.progress * 100) + "%"; color: Theme.textMuted
                       font.family: Theme.fontUi; font.pixelSize: Theme.fsLabel }
                AppButton { text: "Huỷ"; variant: "danger"; onClicked: app.cancel() }
            }
        }

        // ---------- main split: rail | reading area ----------
        SplitView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            orientation: Qt.Horizontal

            // ----- left rail: history + usage -----
            ColumnLayout {
                visible: win.showRail
                SplitView.preferredWidth: 300
                SplitView.minimumWidth: 220
                SplitView.maximumWidth: 420
                spacing: Theme.s3

                Panel {
                    title: "Lịch sử tài liệu"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    ListView {
                        anchors.fill: parent
                        clip: true
                        model: app.history
                        spacing: Theme.s1
                        delegate: Rectangle {
                            width: ListView.view.width
                            implicitHeight: 54
                            radius: Theme.rMd
                            color: hover.hovered ? Theme.surfaceAlt : "transparent"
                            HoverHandler { id: hover }
                            Accessible.role: Accessible.Button
                            Accessible.name: modelData.title
                            Column {
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.left: parent.left; anchors.right: parent.right
                                anchors.margins: Theme.s2; spacing: 2
                                Text { text: modelData.title; color: Theme.textColor
                                       font.family: Theme.fontUi; font.pixelSize: Theme.fsBody
                                       elide: Text.ElideRight; width: parent.width }
                                Text { text: modelData.when; color: Theme.textMuted
                                       font.family: Theme.fontUi; font.pixelSize: Theme.fsLabel }
                            }
                            TapHandler { onTapped: app.openHistory(index) }
                        }
                    }
                }

                Panel {
                    title: "Mô hình & mức dùng"
                    Layout.fillWidth: true
                    implicitHeight: usage.implicitHeight + Theme.s6
                    Column {
                        id: usage
                        anchors.left: parent.left; anchors.right: parent.right
                        spacing: Theme.s2
                        function row(k, v) { return k }
                        Repeater {
                            model: [
                                { k: "Mô hình", v: app.model },
                                { k: "Số yêu cầu AI", v: "" + app.requests + " / lần chạy" },
                                { k: "Token vào", v: app.tokensIn ? "" + app.tokensIn : "—" },
                                { k: "Token ra", v: app.tokensOut ? "" + app.tokensOut : "—" },
                                { k: "Chi phí", v: app.cost }
                            ]
                            delegate: RowLayout {
                                width: usage.width
                                Text { text: modelData.k; color: Theme.textMuted
                                       font.family: Theme.fontUi; font.pixelSize: Theme.fsLabel; Layout.fillWidth: true }
                                Text { text: modelData.v; color: Theme.textColor
                                       font.family: Theme.fontMono; font.pixelSize: Theme.fsLabel
                                       elide: Text.ElideLeft; Layout.maximumWidth: 160; horizontalAlignment: Text.AlignRight }
                            }
                        }
                    }
                }
            }

            // ----- right: dominant reading area + prompt inspector -----
            ColumnLayout {
                SplitView.fillWidth: true
                SplitView.minimumWidth: 320
                spacing: Theme.s3

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: Theme.rLg
                    color: Theme.surface
                    border.width: 1; border.color: Theme.border
                    clip: true

                    // --- PDF reader (shown when a document is ready) ---
                    PdfDocument {
                        id: doc
                        source: app.pdfSource
                        onStatusChanged: if (status === PdfDocument.Ready) reader.fitWidth()
                    }
                    PdfMultiPageView {
                        id: reader
                        objectName: "pdfReader"
                        anchors.fill: parent
                        anchors.margins: Theme.s2
                        anchors.bottomMargin: toolbar.height + Theme.s3
                        visible: app.pdfSource !== "" && doc.status === PdfDocument.Ready
                        clip: true
                        document: doc
                        function fitWidth() { if (doc.pageCount > 0) renderScale = (width - Theme.s5) / doc.pagePointSize(0).width }
                        function zoom(f) { renderScale = Math.max(0.2, Math.min(5, renderScale * f)) }
                        onWidthChanged: if (doc.status === PdfDocument.Ready) fitWidth()
                    }

                    // --- empty / working / error overlay ---
                    ColumnLayout {
                        anchors.centerIn: parent
                        width: Math.min(parent.width - Theme.s6 * 2, 460)
                        spacing: Theme.s4
                        visible: app.pdfSource === ""
                        StatusChip {
                            Layout.alignment: Qt.AlignHCenter
                            state: app.stage === "Failed" ? "error" : (app.busy ? "working" : "idle")
                            label: app.busy ? app.stage : (app.stage === "Failed" ? "Thất bại" : "Chưa có tài liệu")
                        }
                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                            color: app.stage === "Failed" ? Theme.danger : Theme.textMuted
                            font.family: Theme.fontUi; font.pixelSize: Theme.fsBody
                            text: app.stage === "Failed" ? app.errorText
                                 : app.busy ? "Đang sinh tài liệu…"
                                 : "Kéo thả một bài học vào đây, hoặc dùng “Tệp…”, rồi nhấn Chạy (Ctrl+Enter)."
                        }
                        RowLayout {
                            Layout.alignment: Qt.AlignHCenter
                            visible: app.stage === "Failed"
                            spacing: Theme.s2
                            AppButton { text: "Thử lại (yêu cầu mới)"; variant: "primary"; onClicked: app.retry() }
                            AppButton { text: "Mở nhật ký"; onClicked: app.openFolder() }
                        }
                    }

                    // --- reader toolbar (page / zoom / fit) ---
                    Rectangle {
                        id: toolbar
                        visible: reader.visible
                        height: 40
                        radius: Theme.rMd
                        color: Theme.surfaceAlt
                        border.width: 1; border.color: Theme.border
                        anchors.bottom: parent.bottom
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottomMargin: Theme.s2
                        width: trow.implicitWidth + Theme.s4 * 2
                        RowLayout {
                            id: trow
                            anchors.centerIn: parent
                            spacing: Theme.s1
                            IconButton { glyph: "chevronRight"; rotation: 180; text: "Trang trước"
                                         onClicked: reader.goToPage(Math.max(0, reader.currentPage - 1)) }
                            Text { text: (reader.currentPage + 1) + " / " + Math.max(1, doc.pageCount)
                                   color: Theme.textColor; font.family: Theme.fontUi; font.pixelSize: Theme.fsLabel
                                   Layout.minimumWidth: 52; horizontalAlignment: Text.AlignHCenter }
                            IconButton { glyph: "chevronRight"; text: "Trang sau"
                                         onClicked: reader.goToPage(Math.min(doc.pageCount - 1, reader.currentPage + 1)) }
                            Rectangle { width: 1; height: 20; color: Theme.border }
                            IconButton { glyph: "minus"; text: "Thu nhỏ"; onClicked: reader.zoom(1 / 1.15) }
                            IconButton { glyph: "plus"; text: "Phóng to"; onClicked: reader.zoom(1.15) }
                            IconButton { glyph: "fit"; text: "Vừa bề ngang"; onClicked: reader.fitWidth() }
                        }
                    }
                }

                // --- collapsible prompt inspector ---
                Rectangle {
                    Layout.fillWidth: true
                    radius: Theme.rLg
                    color: Theme.surface
                    border.width: 1; border.color: Theme.border
                    implicitHeight: win.promptOpen ? 180 : header.implicitHeight + Theme.s4 * 2
                    Behavior on implicitHeight { NumberAnimation { duration: 120 } }
                    clip: true
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: Theme.s4; spacing: Theme.s2
                        RowLayout {
                            id: header
                            Layout.fillWidth: true
                            IconButton { glyph: win.promptOpen ? "chevronDown" : "chevronRight"
                                         text: "Mở/đóng prompt"; onClicked: win.promptOpen = !win.promptOpen }
                            Text { text: "Prompt đã kiểm tra (chỉ đọc)"; color: Theme.textMuted
                                   font.family: Theme.fontUi; font.pixelSize: Theme.fsLabel
                                   font.capitalization: Font.AllUppercase; Layout.fillWidth: true
                                   verticalAlignment: Text.AlignVCenter }
                            AppButton { text: "Sao chép"; enabled: app.prompt.length > 0
                                        onClicked: { promptArea.selectAll(); promptArea.copy(); promptArea.deselect() } }
                        }
                        ScrollView {
                            visible: win.promptOpen
                            Layout.fillWidth: true; Layout.fillHeight: true
                            TextArea {
                                id: promptArea
                                readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap
                                color: Theme.textColor
                                font.family: Theme.fontMono; font.pixelSize: Theme.fsMono
                                text: app.prompt.length > 0 ? app.prompt
                                      : "Prompt sẽ xuất hiện sau khi Stage 1 hoàn tất."
                                background: Rectangle { color: Theme.surfaceSunken; radius: Theme.rMd }
                            }
                        }
                    }
                }
            }
        }

        // ---------- status bar ----------
        Text {
            Layout.fillWidth: true
            text: app.statusText
            color: Theme.textMuted
            font.family: Theme.fontUi; font.pixelSize: Theme.fsLabel
            elide: Text.ElideRight
        }
    }
    }

    // ---------- settings sheet ----------
    Popup {
        id: settings
        modal: true
        anchors.centerIn: Overlay.overlay
        width: 420
        padding: Theme.s5
        background: Rectangle { color: Theme.surface; radius: Theme.rLg; border.width: 1; border.color: Theme.border }
        contentItem: ColumnLayout {
            spacing: Theme.s4
            Text { text: "Cài đặt"; color: Theme.textColor; font.family: Theme.fontUi
                   font.pixelSize: Theme.fsTitle; font.bold: true }
            RowLayout {
                Layout.fillWidth: true
                Text { text: "Giao diện"; color: Theme.textMuted; Layout.fillWidth: true
                       font.family: Theme.fontUi; font.pixelSize: Theme.fsBody }
                AppButton { text: app.dark ? "Tối" : "Sáng"; onClicked: app.toggleTheme() }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { text: "Mô hình"; color: Theme.textMuted; Layout.fillWidth: true
                       font.family: Theme.fontUi; font.pixelSize: Theme.fsBody }
                Text { text: app.model; color: Theme.textColor
                       font.family: Theme.fontMono; font.pixelSize: Theme.fsLabel }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { text: "Thư mục kết quả"; color: Theme.textMuted; Layout.fillWidth: true
                       font.family: Theme.fontUi; font.pixelSize: Theme.fsBody }
                AppButton { text: "Đổi…"; onClicked: outPicker.open() }
            }
            Text { text: app.outputDir; color: Theme.textMuted; font.family: Theme.fontMono
                   font.pixelSize: Theme.fsLabel; Layout.fillWidth: true; elide: Text.ElideMiddle }
            AppButton { text: "Đóng"; variant: "primary"; Layout.alignment: Qt.AlignRight; onClicked: settings.close() }
        }
    }
}
