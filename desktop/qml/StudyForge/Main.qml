pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import QtQuick.Pdf
import StudyForge

ApplicationWindow {
    id: win
    visible: true
    width: 1180
    height: 760
    minimumWidth: 720
    minimumHeight: 520
    title: "StudyForge"
    color: Theme.canvas

    readonly property bool narrow: width < 900
    property bool railOpen: true
    property bool promptOpen: false
    property bool outlineOpen: false
    property bool pendingClose: false
    property real railWidth: 300
    property real outlineWidth: 244
    property real promptHeight: 200
    property bool layoutReady: false

    Timer { id: layoutTimer; interval: 250; onTriggered: win.saveLayout() }

    function loadLayout() {
        var rw = Number(sf.setting("railWidth", "300"))
        var ow = Number(sf.setting("outlineWidth", "244"))
        var ph = Number(sf.setting("promptHeight", "200"))
        if (isFinite(rw) && rw >= 220 && rw <= 480) railWidth = rw
        if (isFinite(ow) && ow >= 180 && ow <= 420) outlineWidth = ow
        if (isFinite(ph) && ph >= 140 && ph <= 520) promptHeight = ph
        layoutReady = true
    }

    function saveLayout() {
        if (!layoutReady) return
        sf.setSetting("railWidth", String(Math.round(railWidth)))
        sf.setSetting("outlineWidth", String(Math.round(outlineWidth)))
        sf.setSetting("promptHeight", String(Math.round(promptHeight)))
    }

    function resetWorkspace() {
        sf.clearLayout()
        railWidth = 300
        outlineWidth = 244
        promptHeight = 200
        railOpen = true
        outlineOpen = false
        promptOpen = false
        if (rail) rail.resetLayout()
        layoutReady = true
        layoutTimer.stop()
    }

    Component.onCompleted: loadLayout()

    Controller {
        id: sf
        objectName: "controller"
    }
    Binding { target: Theme; property: "dark"; value: sf.dark }

    function lastLine(text) {
        var lines = String(text).split("\n")
        for (let i = lines.length - 1; i >= 0; --i)
            if (lines[i].length > 0) return lines[i]
        return ""
    }

    function stateLabel() {
        if (sf.state === Controller.Failed) return "Failed"
        if (sf.state === Controller.Cancelled) return "Cancelled"
        if (sf.state === Controller.Stage1) return "Stage 1"
        if (sf.state === Controller.Stage2) return "Stage 2"
        if (sf.state === Controller.Render) return "Rendering"
        if (sf.state === Controller.Doctor) return "Checking"
        if (sf.state === Controller.Done) return "Ready"
        return "Idle"
    }

    onClosing: function(close) {
        if (sf.busy) {
            close.accepted = false
            pendingClose = true
            sf.requestClose()
        }
    }
    Connections {
        target: sf
        function onCloseReady() {
            if (win.pendingClose) {
                win.pendingClose = false
                win.close()
            }
        }
    }

    // ---- keyboard shortcuts ----
    Shortcut { sequence: "Ctrl+Return"; enabled: !sf.busy; onActivated: sf.state === Controller.Failed || sf.state === Controller.Cancelled ? sf.retry() : sf.run() }
    Shortcut { sequence: "Esc"; enabled: sf.busy; onActivated: sf.cancel() }
    Shortcut { sequence: "Ctrl+D"; onActivated: sf.toggleTheme() }
    Shortcut { sequence: "Ctrl+Shift+R"; onActivated: win.resetWorkspace() }
    Shortcut { sequence: "Ctrl+P"; onActivated: win.promptOpen = !win.promptOpen }
    Shortcut { sequence: "Ctrl+Shift+O"; enabled: reader.visible; onActivated: win.outlineOpen = !win.outlineOpen }
    Shortcut { sequence: "Ctrl+="; enabled: reader.visible; onActivated: reader.zoom(1.15) }
    Shortcut { sequence: "Ctrl++"; enabled: reader.visible; onActivated: reader.zoom(1.15) }
    Shortcut { sequence: "Ctrl+-"; enabled: reader.visible; onActivated: reader.zoom(1 / 1.15) }
    Shortcut { sequence: "Alt+Left"; enabled: reader.visible && reader.currentPage > 0; onActivated: reader.goToPage(reader.currentPage - 1) }
    Shortcut { sequence: "Alt+Right"; enabled: reader.visible && reader.currentPage + 1 < doc.pageCount; onActivated: reader.goToPage(reader.currentPage + 1) }

    // ---- native import ----
    DropArea {
        anchors.fill: parent
        onDropped: function(drop) {
            if (sf.busy) return
            if (drop.hasUrls && drop.urls.length === 1) sf.setPath(drop.urls[0].toString())
        }
    }
    FileDialog {
        id: filePicker
        title: "Choose a Markdown lesson"
        nameFilters: ["Markdown (*.md)"]
        onAccepted: sf.setPath(selectedFile.toString())
    }
    FileDialog {
        id: pdfPicker
        title: "Open a local PDF"
        nameFilters: ["PDF (*.pdf)"]
        onAccepted: sf.openLocalPdf(selectedFile.toString())
    }
    FolderDialog {
        id: folderPicker
        title: "Choose a lesson folder"
        onAccepted: sf.setPath(selectedFolder.toString())
    }
    FolderDialog {
        id: outPicker
        title: "Choose the output folder"
        onAccepted: sf.setOutputRoot(selectedFolder.toString())
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.s4
        spacing: Theme.s3

        HoverHandler {
            onPointChanged: if (win.railOpen && !win.narrow) rail.wakeMascot()
        }

        // ---------- top import + run bar ----------
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: topBar.implicitHeight + Theme.s4 * 2
            radius: Theme.rLg
            color: Theme.surface
            border.width: 1
            border.color: Theme.border
            ColumnLayout {
                id: topBar
                anchors.fill: parent
                anchors.margins: Theme.s4
                spacing: Theme.s3
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        text: "StudyForge"
                        color: Theme.textColor
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsDisplay
                        font.bold: true
                        Layout.fillWidth: true
                    }
                    AppButton {
                        text: "Open PDF…"
                        enabled: !sf.busy
                        onClicked: pdfPicker.open()
                    }
                    IconButton {
                        glyph: "chevronRight"
                        rotation: (win.narrow ? narrowRail.opened : win.railOpen) ? 180 : 0
                        text: win.narrow
                              ? (narrowRail.opened ? "Close history panel" : "Open history panel")
                              : (win.railOpen ? "Hide side panel" : "Show side panel")
                        onClicked: {
                            if (win.narrow) { if (narrowRail.opened) narrowRail.close(); else narrowRail.open() }
                            else win.railOpen = !win.railOpen
                        }
                    }
                    IconButton {
                        glyph: sf.dark ? "sun" : "moon"
                        text: sf.dark ? "Switch to light theme" : "Switch to dark theme"
                        onClicked: sf.toggleTheme()
                    }
                    IconButton {
                        glyph: "settings"
                        text: "Settings"
                        onClicked: settings.open()
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    TextField {
                        id: pathField
                        Layout.fillWidth: true
                        Layout.minimumWidth: 140
                        text: sf.lessonPath
                        placeholderText: "Drop or choose a .md lesson / lesson folder"
                        enabled: !sf.busy
                        Accessible.name: "Lesson path"
                        onTextChanged: if (text !== sf.lessonPath) sf.setPath(text)
                        onAccepted: if (!sf.busy) sf.run()
                    }
                    AppButton { text: "File…"; enabled: !sf.busy; onClicked: filePicker.open() }
                    AppButton { text: "Folder…"; enabled: !sf.busy; onClicked: folderPicker.open() }
                    AppButton {
                        id: runButton
                        objectName: "runButton"
                        text: sf.busy ? "Running…" : ((sf.state === Controller.Failed || sf.state === Controller.Cancelled) ? "Retry" : "Run")
                        variant: "primary"
                        enabled: !sf.busy
                        onClicked: (sf.state === Controller.Failed || sf.state === Controller.Cancelled) ? sf.retry() : sf.run()
                    }
                    AppButton { text: "Cancel"; variant: "danger"; visible: sf.busy; onClicked: sf.cancel() }
                }
            }
        }

        // ---------- working strip ----------
        Rectangle {
            Layout.fillWidth: true
            visible: sf.busy
            implicitHeight: 48
            radius: Theme.rMd
            color: Theme.surface
            border.width: 1
            border.color: Theme.border
            RowLayout {
                anchors.fill: parent
                anchors.margins: Theme.s3
                spacing: Theme.s3
                StatusChip { kind: "working"; label: win.stateLabel() }
                BusyIndicator {
                    running: sf.busy
                    implicitWidth: 22
                    implicitHeight: 22
                }
                Text {
                    Layout.fillWidth: true
                    text: win.lastLine(sf.statusText)
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    elide: Text.ElideRight
                }
                AppButton { text: "Cancel"; variant: "danger"; onClicked: sf.cancel() }
            }
        }

        // ---------- main split: rail | reading workspace ----------
        SplitView {
            id: mainSplit
            Layout.fillWidth: true
            Layout.fillHeight: true
            orientation: Qt.Horizontal
            handle: SplitterHandle {
                objectName: "mainSplitHandle"
                verticalSplit: false
                active: win.railOpen && !win.narrow
            }

            SideRail {
                id: rail
                app: sf
                persistLayout: true
                visible: win.railOpen && !win.narrow
                SplitView.preferredWidth: win.railWidth
                SplitView.minimumWidth: 220
                SplitView.maximumWidth: 480
                onWidthChanged: {
                    if (visible && win.layoutReady && width >= 220) {
                        win.railWidth = width
                        layoutTimer.restart()
                    }
                }
            }

            SplitView {
                id: workspaceSplit
                SplitView.fillWidth: true
                SplitView.minimumWidth: 320
                SplitView.minimumHeight: 280
                orientation: Qt.Vertical
                handle: SplitterHandle {
                    objectName: "promptSplitHandle"
                    verticalSplit: true
                    active: win.promptOpen
                }

                // ----- dominant reading card -----
                Rectangle {
                    SplitView.fillWidth: true
                    SplitView.fillHeight: true
                    SplitView.minimumHeight: 260
                    radius: Theme.rLg
                    color: Theme.surface
                    border.width: 1
                    border.color: Theme.border
                    clip: true

                    PdfDocument {
                        id: doc
                        objectName: "pdfDocument"
                        source: sf.pdfSource
                        onStatusChanged: if (status === PdfDocument.Ready) {
                            reader.fitWidth()
                            Qt.callLater(outlineTree.expandAll)
                        }
                    }
                    PdfBookmarkModel {
                        id: bookmarkModel
                        document: doc
                    }

                    ColumnLayout {
                        anchors.fill: parent
                        spacing: 0

                        RowLayout {
                            visible: reader.visible
                            Layout.fillWidth: true
                            Layout.margins: Theme.s3
                            spacing: Theme.s2
                            Text {
                                Layout.fillWidth: true
                                text: "Generated lesson"
                                color: Theme.textMuted
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsLabel
                                elide: Text.ElideRight
                            }
                            AppButton {
                                text: win.outlineOpen ? "Hide outline" : "Outline"
                                Accessible.name: win.outlineOpen ? "Hide PDF outline" : "Show PDF outline"
                                onClicked: win.outlineOpen = !win.outlineOpen
                            }
                            AppButton { text: "Open PDF"; onClicked: sf.openPdf() }
                            AppButton { text: "Open output folder"; onClicked: sf.openFolder() }
                        }

                        SplitView {
                            id: readerSplit
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            orientation: Qt.Horizontal
                            handle: SplitterHandle {
                                objectName: "outlineSplitHandle"
                                verticalSplit: false
                                active: win.outlineOpen && reader.visible
                            }

                            Rectangle {
                                id: outlinePanel
                                objectName: "outlinePanel"
                                visible: win.outlineOpen && reader.visible
                                SplitView.preferredWidth: win.outlineWidth
                                SplitView.minimumWidth: 180
                                SplitView.maximumWidth: 420
                                SplitView.fillHeight: true
                                radius: Theme.rMd
                                color: Theme.surfaceAlt
                                border.width: 1
                                border.color: Theme.border
                                clip: true
                                onWidthChanged: {
                                    if (visible && win.layoutReady && width >= 180) {
                                        win.outlineWidth = width
                                        layoutTimer.restart()
                                    }
                                }
                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: Theme.s2
                                    spacing: Theme.s1
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Text {
                                            text: "Outline"
                                            color: Theme.textMuted
                                            font.family: Theme.fontUi
                                            font.pixelSize: Theme.fsLabel
                                            font.capitalization: Font.AllUppercase
                                            Layout.fillWidth: true
                                        }
                                        IconButton { glyph: "x"; text: "Close outline"; onClicked: win.outlineOpen = false }
                                    }
                                    TreeView {
                                        id: outlineTree
                                        objectName: "pdfOutline"
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        model: bookmarkModel
                                        clip: true
                                        boundsBehavior: Flickable.StopAtBounds
                                        columnWidthProvider: function(column) { return Math.max(80, outlineTree.width - 2) }
                                        rowHeightProvider: function(row) { return 32 }
                                        onWidthChanged: forceLayout()
                                        function expandAll() {
                                            try { outlineTree.expandRecursively(0) } catch (e) {}
                                        }
                                        delegate: ItemDelegate {
                                            id: outlineRow
                                            required property string title
                                            required property int page
                                            required property int level
                                            readonly property bool current: reader.currentPage === outlineRow.page
                                            implicitHeight: 34
                                            width: outlineTree.width
                                            padding: 0
                                            hoverEnabled: true
                                            Accessible.name: title + ", page " + (page + 1)
                                            background: Rectangle {
                                                radius: Theme.rSm
                                                color: outlineRow.current ? Theme.surface
                                                     : outlineRow.hovered ? Theme.surfaceSunken : "transparent"
                                                border.width: outlineRow.visualFocus ? 2 : 0
                                                border.color: Theme.accent
                                            }
                                            contentItem: Text {
                                                text: outlineRow.title
                                                color: outlineRow.current ? Theme.accent : Theme.textColor
                                                font.family: Theme.fontUi
                                                font.pixelSize: Theme.fsLabel
                                                font.bold: outlineRow.level === 0 || outlineRow.current
                                                elide: Text.ElideRight
                                                leftPadding: Theme.s2 + outlineRow.level * Theme.s3
                                                verticalAlignment: Text.AlignVCenter
                                            }
                                            onClicked: reader.goToPage(outlineRow.page)
                                        }
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        visible: doc.pageCount > 0 && bookmarkModel.rowCount === 0
                                        text: "No bookmarks in this PDF."
                                        color: Theme.textMuted
                                        font.family: Theme.fontUi
                                        font.pixelSize: Theme.fsLabel
                                        wrapMode: Text.Wrap
                                    }
                                }
                            }

                            ColumnLayout {
                                SplitView.fillWidth: true
                                SplitView.minimumWidth: 280
                                spacing: Theme.s2

                            Item {
                                id: readerArea
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                clip: true

                                PdfMultiPageView {
                                    id: reader
                                    objectName: "pdfReader"
                                    anchors.fill: parent
                                    anchors.margins: Theme.s2
                                    visible: sf.pdfSource !== "" && doc.status === PdfDocument.Ready
                                    clip: true
                                    document: doc
                                    function fitWidth() {
                                        if (doc.pageCount > 0)
                                            renderScale = Math.max(0.2, Math.min(5, (width - Theme.s5) / doc.pagePointSize(0).width))
                                    }
                                    function zoom(f) {
                                        renderScale = Math.max(0.2, Math.min(5, renderScale * f))
                                    }
                                    onWidthChanged: {
                                        if (doc.status === PdfDocument.Ready && width > 0) {
                                            const page = currentPage
                                            fitWidth()
                                            Qt.callLater(function() {
                                                if (reader.currentPage !== page)
                                                    reader.goToPage(page)
                                            })
                                        }
                                    }
                                }

                                // ----- empty / working / loading / error overlay -----
                                ColumnLayout {
                                    anchors.centerIn: parent
                                    width: Math.min(parent.width - Theme.s6 * 2, 480)
                                    spacing: Theme.s3
                                    visible: !reader.visible

                                readonly property bool docError: sf.pdfSource !== "" && doc.status === PdfDocument.Error
                                readonly property bool failed: sf.state === Controller.Failed || docError
                                readonly property bool cancelled: sf.state === Controller.Cancelled
                                readonly property bool loadingPdf: !sf.busy && !failed && !cancelled
                                                                   && sf.pdfSource !== "" && doc.status !== PdfDocument.Ready

                                StatusChip {
                                    Layout.alignment: Qt.AlignHCenter
                                    kind: parent.failed ? "error"
                                         : parent.cancelled ? "warning"
                                         : sf.busy ? "working"
                                         : parent.loadingPdf ? "working" : "idle"
                                    label: parent.failed ? "Failed"
                                         : parent.cancelled ? "Cancelled"
                                         : sf.busy ? win.stateLabel()
                                         : parent.loadingPdf ? "Loading PDF" : "No document yet"
                                }
                                BusyIndicator {
                                    Layout.alignment: Qt.AlignHCenter
                                    visible: sf.busy || parent.loadingPdf
                                    running: visible
                                }
                                Text {
                                    Layout.fillWidth: true
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.Wrap
                                    color: parent.failed ? Theme.danger : Theme.textMuted
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fsBody
                                    text: parent.docError ? "Could not load PDF: " + doc.error
                                        : parent.failed ? sf.errorText
                                        : parent.cancelled ? "Run cancelled. You can start again."
                                        : sf.busy ? "Generating your lesson — one request, no automatic retries."
                                        : parent.loadingPdf ? "Loading PDF…"
                                        : "Drop a Markdown lesson here, or use File…, then press Run (Ctrl+Enter)."
                                }
                                Text {
                                    Layout.fillWidth: true
                                    horizontalAlignment: Text.AlignHCenter
                                    visible: parent.failed && sf.errorKind !== ""
                                    text: sf.errorKind === "doctor" ? "Environment check failed (doctor)"
                                        : sf.errorKind === "input" ? "Input error"
                                        : sf.errorKind === "validation" ? "Generation output failed validation"
                                        : sf.errorKind === "render" ? "PDF rendering failed"
                                        : sf.errorKind === "generation" ? "Generation failed"
                                        : ""
                                    color: Theme.textMuted
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fsLabel
                                }
                                Text {
                                    objectName: "validationErrorsText"
                                    Layout.fillWidth: true
                                    horizontalAlignment: Text.AlignHCenter
                                    visible: parent.failed && sf.validationErrors.length > 0
                                    text: "Validation errors:\n" + sf.validationErrors.join("\n")
                                    color: Theme.danger
                                    font.family: Theme.fontMono
                                    font.pixelSize: Theme.fsLabel
                                    wrapMode: Text.Wrap
                                }
                                Text {
                                    Layout.fillWidth: true
                                    horizontalAlignment: Text.AlignHCenter
                                    visible: parent.failed && sf.logPath.length > 0
                                    text: "Log: " + sf.logPath
                                    color: Theme.textMuted
                                    font.family: Theme.fontMono
                                    font.pixelSize: Theme.fsLabel
                                    elide: Text.ElideMiddle
                                }
                                RowLayout {
                                    Layout.alignment: Qt.AlignHCenter
                                    visible: parent.failed || parent.cancelled
                                    spacing: Theme.s2
                                    AppButton {
                                        text: "Retry (new request)"
                                        variant: "primary"
                                        enabled: sf.lessonPath.length > 0 && !sf.busy
                                        onClicked: sf.retry()
                                    }
                                    AppButton {
                                        text: "Open output folder"
                                        enabled: sf.outputDir.length > 0
                                        onClicked: sf.openFolder()
                                    }
                                }
                            }

                            }

                            Rectangle {
                                id: toolbar
                                visible: reader.visible
                                implicitHeight: 40
                                implicitWidth: trow.implicitWidth + Theme.s4 * 2
                                radius: Theme.rMd
                                color: Theme.surfaceAlt
                                border.width: 1
                                border.color: Theme.border
                                Layout.alignment: Qt.AlignHCenter
                                Layout.bottomMargin: Theme.s2
                                RowLayout {
                                    id: trow
                                    anchors.centerIn: parent
                                    spacing: Theme.s1
                                    IconButton {
                                        glyph: "chevronRight"
                                        rotation: 180
                                        text: "Previous page"
                                        enabled: reader.currentPage > 0
                                        onClicked: reader.goToPage(Math.max(0, reader.currentPage - 1))
                                    }
                                    Text {
                                        text: (reader.currentPage + 1) + " / " + Math.max(1, doc.pageCount)
                                        color: Theme.textColor
                                        font.family: Theme.fontUi
                                        font.pixelSize: Theme.fsLabel
                                        Layout.minimumWidth: 52
                                        horizontalAlignment: Text.AlignHCenter
                                    }
                                    IconButton {
                                        glyph: "chevronRight"
                                        text: "Next page"
                                        enabled: reader.currentPage + 1 < doc.pageCount
                                        onClicked: reader.goToPage(Math.min(Math.max(0, doc.pageCount - 1), reader.currentPage + 1))
                                    }
                                    Rectangle { implicitWidth: 1; implicitHeight: 20; Layout.preferredWidth: 1; Layout.preferredHeight: 20; color: Theme.border }
                                    IconButton { glyph: "minus"; text: "Zoom out"; onClicked: reader.zoom(1 / 1.15) }
                                    IconButton { glyph: "plus"; text: "Zoom in"; onClicked: reader.zoom(1.15) }
                                    IconButton { glyph: "fit"; text: "Fit width"; onClicked: reader.fitWidth() }
                                }
                            }
                            }
                        }
                    }
                }

                // ----- collapsible, resizable prompt inspector -----
                Rectangle {
                    id: promptPanel
                    objectName: "promptPanel"
                    SplitView.fillWidth: true
                    SplitView.preferredHeight: win.promptOpen ? win.promptHeight
                        : promptHeader.implicitHeight + Theme.s4 * 2
                    SplitView.minimumHeight: win.promptOpen ? 140
                        : promptHeader.implicitHeight + Theme.s4 * 2
                    SplitView.maximumHeight: win.promptOpen ? Math.max(240, win.height * 0.55)
                        : promptHeader.implicitHeight + Theme.s4 * 2
                    radius: Theme.rLg
                    color: Theme.surface
                    border.width: 1
                    border.color: Theme.border
                    clip: true
                    onHeightChanged: {
                        if (win.promptOpen && visible && height >= 140) {
                            win.promptHeight = height
                            layoutTimer.restart()
                        }
                    }
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: Theme.s4
                        spacing: Theme.s2
                        RowLayout {
                            id: promptHeader
                            Layout.fillWidth: true
                            spacing: Theme.s2
                            IconButton {
                                glyph: win.promptOpen ? "chevronDown" : "chevronRight"
                                text: win.promptOpen ? "Collapse master prompt" : "Expand master prompt"
                                onClicked: win.promptOpen = !win.promptOpen
                            }
                            Text {
                                text: "MASTER PROMPT (READ-ONLY)"
                                color: Theme.textMuted
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsLabel
                                Layout.fillWidth: true
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                            }
                            Text {
                                text: sf.prompt.length > 0 ? sf.prompt.length + " chars"
                                      : sf.busy ? "Waiting for Stage 1…" : "Not available"
                                color: Theme.textMuted
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsLabel
                            }
                            AppButton {
                                text: "Copy"
                                enabled: sf.prompt.length > 0
                                onClicked: sf.copyPrompt()
                            }
                        }
                        Rectangle {
                            visible: win.promptOpen
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            color: Theme.surfaceSunken
                            radius: Theme.rMd
                            border.width: promptArea.activeFocus ? 2 : 1
                            border.color: promptArea.activeFocus ? Theme.accent : Theme.border
                            clip: true
                            Flickable {
                                id: promptFlick
                                anchors.fill: parent
                                anchors.margins: Theme.s3
                                clip: true
                                contentWidth: width
                                contentHeight: Math.max(height, promptArea.paintedHeight)
                                boundsBehavior: Flickable.StopAtBounds
                                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                                TextEdit {
                                    id: promptArea
                                    objectName: "promptArea"
                                    width: promptFlick.width
                                    readOnly: true
                                    activeFocusOnTab: true
                                    selectByMouse: true
                                    wrapMode: TextEdit.Wrap
                                    text: sf.prompt
                                    color: Theme.textColor
                                    selectionColor: Theme.accent
                                    selectedTextColor: Theme.accentText
                                    font.family: Theme.fontMono
                                    font.pixelSize: Theme.fsMono
                                }
                                Text {
                                    visible: promptArea.text.length === 0
                                    text: sf.busy ? "The checked prompt appears after Stage 1." : "No master prompt yet."
                                    color: Theme.textMuted
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fsBody
                                }
                            }
                        }
                    }
                }
            }
        }

        // ---------- status bar ----------
        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.s2
            Text {
                Layout.fillWidth: true
                text: win.lastLine(sf.statusText)
                color: Theme.textMuted
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsLabel
                elide: Text.ElideRight
            }
            AppButton { text: "Details"; onClicked: details.open() }
        }
    }

    // ---------- narrow history drawer ----------
    Drawer {
        id: narrowRail
        width: Math.min(340, win.width * 0.85)
        height: win.height
        edge: Qt.LeftEdge
        padding: Theme.s4
        background: Rectangle { color: Theme.surfaceSunken }
        contentItem: SideRail { app: sf; persistLayout: false }
    }
    onWidthChanged: if (!narrow) narrowRail.close()

    // ---------- settings sheet ----------
    Popup {
        id: settings
        objectName: "settingsSheet"
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(460, win.width - Theme.s6 * 2)
        padding: Theme.s5
        background: Rectangle {
            color: Theme.surface
            radius: Theme.rLg
            border.width: 1
            border.color: Theme.border
        }
        contentItem: ColumnLayout {
            spacing: Theme.s4
            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: "Settings"
                    color: Theme.textColor
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsTitle
                    font.bold: true
                    Layout.fillWidth: true
                }
                Text {
                    text: "StudyForge 0.1.0"
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { text: "Theme"; color: Theme.textMuted; font.family: Theme.fontUi; font.pixelSize: Theme.fsBody; Layout.fillWidth: true }
                AppButton { text: sf.dark ? "Dark" : "Light"; onClicked: sf.toggleTheme() }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { text: "Show mascot"; color: Theme.textMuted; font.family: Theme.fontUi; font.pixelSize: Theme.fsBody; Layout.fillWidth: true }
                AppButton {
                    objectName: "showMascotToggle"
                    text: sf.showMascot ? "On" : "Off"
                    Accessible.name: sf.showMascot ? "Hide mascot" : "Show mascot"
                    onClicked: sf.setShowMascot(!sf.showMascot)
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { text: "Reduce motion"; color: Theme.textMuted; font.family: Theme.fontUi; font.pixelSize: Theme.fsBody; Layout.fillWidth: true }
                AppButton {
                    objectName: "reducedMotionToggle"
                    text: sf.reducedMotion ? "On" : "Off"
                    Accessible.name: sf.reducedMotion ? "Disable reduced motion" : "Enable reduced motion"
                    onClicked: sf.setReducedMotion(!sf.reducedMotion)
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { text: "Model"; color: Theme.textMuted; font.family: Theme.fontUi; font.pixelSize: Theme.fsBody; Layout.fillWidth: true }
                Text {
                    text: sf.model
                    color: Theme.textColor
                    font.family: Theme.fontMono
                    font.pixelSize: Theme.fsLabel
                    elide: Text.ElideLeft
                    Layout.maximumWidth: 240
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { text: "Output folder"; color: Theme.textMuted; font.family: Theme.fontUi; font.pixelSize: Theme.fsBody; Layout.fillWidth: true }
                AppButton { text: "Change…"; enabled: !sf.busy; onClicked: outPicker.open() }
            }
            Text {
                Layout.fillWidth: true
                text: sf.outputRoot
                color: Theme.textMuted
                font.family: Theme.fontMono
                font.pixelSize: Theme.fsLabel
                elide: Text.ElideMiddle
            }
            Text {
                Layout.fillWidth: true
                visible: sf.warnings.length > 0
                text: sf.warnings.length + " warning(s) in this run; see Details."
                color: Theme.warning
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsLabel
                wrapMode: Text.Wrap
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s2
                AppButton {
                    text: "Reset workspace layout"
                    onClicked: { win.resetWorkspace(); settings.close() }
                }
                Item { Layout.fillWidth: true }
                AppButton {
                    text: "Close"
                    variant: "primary"
                    onClicked: settings.close()
                }
            }
        }
    }

    // ---------- diagnostics sheet ----------
    Popup {
        id: details
        objectName: "detailsSheet"
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(620, win.width - Theme.s6 * 2)
        height: Math.min(460, win.height - Theme.s6 * 2)
        padding: Theme.s5
        background: Rectangle {
            color: Theme.surface
            radius: Theme.rLg
            border.width: 1
            border.color: Theme.border
        }
        contentItem: ColumnLayout {
            spacing: Theme.s3
            Text {
                text: "Run details"
                color: Theme.textColor
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsTitle
                font.bold: true
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: Theme.surfaceSunken
                radius: Theme.rMd
                clip: true
                Flickable {
                    id: detailsFlick
                    anchors.fill: parent
                    anchors.margins: Theme.s3
                    clip: true
                    contentWidth: width
                    contentHeight: Math.max(height, detailsText.paintedHeight)
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    TextEdit {
                        id: detailsText
                        objectName: "detailsText"
                        width: detailsFlick.width
                        readOnly: true
                        activeFocusOnTab: true
                        selectByMouse: true
                        wrapMode: TextEdit.Wrap
                        text: sf.statusText
                        color: Theme.textColor
                        selectionColor: Theme.accent
                        selectedTextColor: Theme.accentText
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fsLabel
                    }
                }
            }
            Text {
                Layout.fillWidth: true
                visible: sf.logPath.length > 0
                text: "Log: " + sf.logPath
                color: Theme.textMuted
                font.family: Theme.fontMono
                font.pixelSize: Theme.fsLabel
                elide: Text.ElideMiddle
            }
            RowLayout {
                Layout.fillWidth: true
                AppButton {
                    text: "Open output folder"
                    enabled: sf.outputDir.length > 0 || sf.outputRoot.length > 0
                    onClicked: sf.openFolder()
                }
                Item { Layout.fillWidth: true }
                AppButton { text: "Close"; variant: "primary"; onClicked: details.close() }
            }
        }
    }
}
