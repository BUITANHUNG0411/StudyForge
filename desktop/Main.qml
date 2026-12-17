import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Pdf

ApplicationWindow {
    id: window
    visible: true
    width: 1200; height: 850
    minimumWidth: 760; minimumHeight: 600
    title: "StudyForge"
    property bool dark: false
    palette.window: dark ? "#20242b" : "#f2f3f5"
    palette.base: dark ? "#282d36" : "#ffffff"
    palette.text: dark ? "#f0f2f5" : "#20242b"
    palette.windowText: palette.text
    palette.button: dark ? "#353d49" : "#e6e9ed"
    palette.buttonText: palette.text
    palette.placeholderText: dark ? "#aab4c2" : "#596373"
    palette.highlight: "#477dd6"
    palette.highlightedText: "#ffffff"
    onClosing: function(close) {
        if (controller.busy) {
            close.accepted = false
            closingDialog.open()
        }
    }
    Shortcut { sequence: "Ctrl++"; onActivated: reader.renderScale = Math.min(4, reader.renderScale * 1.2) }
    Shortcut { sequence: "Ctrl+-"; onActivated: reader.renderScale = Math.max(0.25, reader.renderScale / 1.2) }
    Shortcut { sequence: "Alt+Right"; enabled: reader.currentPage + 1 < document.pageCount; onActivated: reader.goToPage(reader.currentPage + 1) }
    Shortcut { sequence: "Alt+Left"; enabled: reader.currentPage > 0; onActivated: reader.goToPage(reader.currentPage - 1) }
    Dialog {
        id: closingDialog
        title: "A lesson is being processed"
        anchors.centerIn: parent
        standardButtons: Dialog.Ok
        Label { text: "Cancel the run, then close after cleanup finishes." }
    }
    FileDialog { id: filePicker; nameFilters: ["Markdown (*.md)"]; onAccepted: path.text = selectedFile.toString() }
    FolderDialog { id: folderPicker; onAccepted: path.text = selectedFolder.toString() }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: 16; spacing: 10
        RowLayout {
            Label { text: "StudyForge"; font.pixelSize: 24; font.bold: true; Layout.fillWidth: true }
            Switch { text: "Dark theme"; onToggled: window.dark = checked }
        }
        RowLayout {
            Layout.fillWidth: true
            TextField { id: path; Layout.fillWidth: true; placeholderText: "Local Markdown file or folder"; placeholderTextColor: window.palette.placeholderText; enabled: !controller.busy; Accessible.name: "Lesson path"; onAccepted: controller.start(text) }
            Button { text: "File…"; enabled: !controller.busy; onClicked: filePicker.open() }
            Button { text: "Folder…"; enabled: !controller.busy; onClicked: folderPicker.open() }
            Button { text: controller.busy ? "Working…" : "Run / Retry"; enabled: !controller.busy; onClicked: controller.start(path.text) }
        }
        Button { text: "Cancel run"; visible: controller.busy; onClicked: controller.cancel() }
        DropArea {
            Layout.fillWidth: true; implicitHeight: 32
            onDropped: function(drop) { if (!controller.busy && drop.urls.length === 1) path.text = drop.urls[0] }
            Label { anchors.centerIn: parent; text: "Drop one local lesson or folder here" }
        }
        SplitView {
            Layout.fillWidth: true; Layout.fillHeight: true
            ColumnLayout {
                SplitView.preferredWidth: 350; SplitView.minimumWidth: 240
                RowLayout {
                    Label { text: "Checked master prompt"; font.bold: true }
                    Button { text: "Copy"; enabled: controller.prompt.length > 0; onClicked: controller.copy_prompt() }
                }
                ScrollView { Layout.fillWidth: true; Layout.fillHeight: true
                    TextArea { text: controller.prompt; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; placeholderText: "The checked prompt appears after Stage 1."; placeholderTextColor: window.palette.placeholderText }
                }
                Label { text: "Progress and diagnostics"; font.bold: true }
                ScrollView { Layout.fillWidth: true; Layout.preferredHeight: 210
                    TextArea { text: controller.status; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap }
                }
            }
            ColumnLayout {
                SplitView.fillWidth: true
                Flow {
                    Layout.fillWidth: true; spacing: 4
                    Button { text: "Previous"; enabled: reader.currentPage > 0; onClicked: reader.goToPage(reader.currentPage - 1) }
                    Label { text: document.pageCount ? (reader.currentPage + 1) + " / " + document.pageCount : "No PDF" }
                    Button { text: "Next"; enabled: reader.currentPage + 1 < document.pageCount; onClicked: reader.goToPage(reader.currentPage + 1) }
                    Button { text: "−"; onClicked: reader.renderScale = Math.max(0.25, reader.renderScale / 1.2) }
                    Button { text: "+"; onClicked: reader.renderScale = Math.min(4, reader.renderScale * 1.2) }
                    Button { text: "Fit"; onClicked: { reader.fitWidth = true; reader.renderScale = reader.width / document.pagePointSize(0).width } }
                }
                PdfDocument { id: document; source: controller.pdf; onStatusChanged: { if (status === PdfDocument.Ready) { reader.fitWidth = true; reader.renderScale = reader.width / document.pagePointSize(0).width } } }
                PdfMultiPageView { id: reader; objectName: "pdfReader"; clip: true; property bool fitWidth: true; onWidthChanged: { if (fitWidth && document.pageCount) renderScale = width / document.pagePointSize(0).width } Layout.fillWidth: true; Layout.fillHeight: true; document: document }
                Label { visible: document.status === PdfDocument.Error; text: "PDF load error: " + document.error; color: "red" }
                RowLayout {
                    Button { text: "Open PDF"; enabled: controller.pdf.length > 0; onClicked: controller.open_pdf() }
                    Button { text: "Open output folder"; enabled: controller.pdf.length > 0; onClicked: controller.open_folder() }
                }
            }
        }
    }
}
