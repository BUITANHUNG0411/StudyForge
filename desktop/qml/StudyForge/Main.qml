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
    readonly property string activeNav: sf.mainView === "Read" ? "read"
                                        : sf.mainView === "Run" ? ""
                                        : (navSection === "library" ? "library" : "home")
    property bool railOpen: true
    property bool promptOpen: false
    property bool outlineOpen: true
    property bool pendingClose: false
    property real railWidth: 300
    property real promptHeight: 200
    property bool layoutReady: false
    property bool readerReady: false
    property string navSection: "home"

    Timer { id: layoutTimer; interval: 250; onTriggered: win.saveLayout() }

    function loadLayout() {
        var rw = Number(sf.setting("railWidth", "300"))
        var ph = Number(sf.setting("promptHeight", "200"))
        if (isFinite(rw) && rw >= 220 && rw <= 480) railWidth = rw
        if (isFinite(ph) && ph >= 140 && ph <= 520) promptHeight = ph
        layoutReady = true
    }

    function saveLayout() {
        if (!layoutReady) return
        sf.setSetting("railWidth", String(Math.round(railWidth)))
        sf.setSetting("promptHeight", String(Math.round(promptHeight)))
    }

    function resetWorkspace() {
        sf.clearLayout()
        railWidth = 300
        promptHeight = 200
        railOpen = true
        outlineOpen = true
        promptOpen = false
        navSection = "home"
        if (rail) rail.resetLayout()
        layoutReady = true
        layoutTimer.stop()
    }

    function goHome() {
        navSection = "home"
        sf.showHome()
        if (win.narrow) narrowRail.close()
    }

    function goLibrary() {
        navSection = "library"
        sf.showHome()
        if (win.narrow) narrowRail.close()
    }

    function goRead() {
        if (sf.pdfSource.length > 0) {
            sf.showRead()
            if (win.narrow) narrowRail.close()
        }
    }

    function selectLessonUrls(urls) {
        var paths = []
        for (let i = 0; i < urls.length; ++i)
            paths.push(urls[i].toString())
        sf.selectPaths(paths)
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

    function tr(key, args) {
        var s = sf.tr(key)
        if (args) {
            for (let k in args)
                s = s.split("{" + k + "}").join(String(args[k]))
        }
        return s
    }

    function stateLabel() {
        if (sf.state === Controller.Failed) return win.tr("stateFailed")
        if (sf.state === Controller.Cancelled) return win.tr("stateCancelled")
        if (sf.state === Controller.Stage1) return win.tr("stateStage1")
        if (sf.state === Controller.Stage2) return win.tr("stateStage2")
        if (sf.state === Controller.Render) return win.tr("stateRender")
        if (sf.state === Controller.Doctor) return win.tr("stateDoctor")
        if (sf.state === Controller.Done) return win.tr("stateDone")
        return win.tr("stateIdle")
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
        function onStateChanged() {
            if (sf.state === Controller.Failed || sf.state === Controller.Cancelled)
                win.navSection = "home"
        }
    }

    // ---- keyboard shortcuts ----
    Shortcut { sequence: "Ctrl+O"; onActivated: filePicker.open() }
    Shortcut { sequence: "Ctrl+Return"; enabled: !sf.busy; onActivated: sf.state === Controller.Failed || sf.state === Controller.Cancelled ? sf.retry() : sf.run() }
    Shortcut { sequence: "Esc"; enabled: sf.busy; onActivated: sf.cancel() }
    Shortcut { sequence: "Ctrl+D"; onActivated: sf.toggleTheme() }
    Shortcut { sequence: "Ctrl+Shift+R"; onActivated: win.resetWorkspace() }
    Shortcut { sequence: "Ctrl+P"; onActivated: win.promptOpen = !win.promptOpen }
    Shortcut { sequence: "Ctrl+Shift+O"; enabled: sf.mainView === "Read" && sf.pdfSource !== ""; onActivated: win.outlineOpen = !win.outlineOpen }
    Shortcut { sequence: "Ctrl+="; enabled: reader.visible; onActivated: reader.zoom(1.15) }
    Shortcut { sequence: "Ctrl++"; enabled: reader.visible; onActivated: reader.zoom(1.15) }
    Shortcut { sequence: "Ctrl+-"; enabled: reader.visible; onActivated: reader.zoom(1 / 1.15) }
    Shortcut { sequence: "Alt+Left"; enabled: reader.visible && reader.currentPage > 0; onActivated: reader.goToPage(reader.currentPage - 1) }
    Shortcut { sequence: "Alt+Right"; enabled: reader.visible && reader.currentPage + 1 < doc.pageCount; onActivated: reader.goToPage(reader.currentPage + 1) }

    // ---- native import ----
    DropArea {
        id: dropArea
        anchors.fill: parent
        onDropped: function(drop) {
            if (!drop.hasUrls || drop.urls.length === 0) return
            if (drop.urls.length === 1) sf.setPath(drop.urls[0].toString())
            else win.selectLessonUrls(drop.urls)
        }
    }
    FileDialog {
        id: filePicker
        objectName: "filePicker"
        title: win.tr("chooseLessonTitle")
        fileMode: FileDialog.OpenFiles
        nameFilters: ["Markdown (*.md)"]
        onAccepted: win.selectLessonUrls(selectedFiles)
    }
    FileDialog {
        id: pdfPicker
        objectName: "pdfPicker"
        title: win.tr("choosePdfTitle")
        nameFilters: ["PDF (*.pdf)"]
        onAccepted: sf.openLocalPdf(selectedFile.toString())
    }
    FolderDialog {
        id: folderPicker
        objectName: "folderPicker"
        title: win.tr("chooseFolderTitle")
        onAccepted: sf.selectFolder(selectedFolder.toString())
    }
    Connections {
        target: sf
        function onChecklistChanged() {
            if (sf.checklist.length > 0) checklistDialog.open()
            else checklistDialog.close()
        }
    }
    Popup {
        id: checklistDialog
        objectName: "checklistDialog"
        modal: true
        anchors.centerIn: Overlay.overlay
        width: Math.min(680, win.width - Theme.s6 * 2)
        height: Math.min(560, win.height - Theme.s6 * 2)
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
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s2
                Text {
                    objectName: "checklistTitle"
                    text: win.tr("checklistTitle")
                    color: Theme.textColor
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsTitle
                    font.bold: true
                    Layout.fillWidth: true
                }
                Text {
                    objectName: "checklistCount"
                    text: win.tr("checklistCheckedCount", {
                        selected: sf.checklist.filter(function(item) { return item.checked }).length,
                        total: sf.checklist.length
                    })
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                }
            }
            Text {
                Layout.fillWidth: true
                text: win.tr("checklistHint")
                color: Theme.textMuted
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsLabel
                wrapMode: Text.Wrap
            }
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: Theme.surfaceAlt
                radius: Theme.rMd
                border.width: 1
                border.color: Theme.border
                clip: true
                Item {
                    anchors.fill: parent
                    anchors.margins: Theme.s2
                    Flickable {
                        id: checklistFlick
                        anchors.fill: parent
                        clip: true
                        contentWidth: width
                        contentHeight: checklistColumn.implicitHeight
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                        ColumnLayout {
                            id: checklistColumn
                            width: checklistFlick.width
                            spacing: 0
                            Repeater {
                                model: sf.checklist
                                delegate: ItemDelegate {
                                    id: checklistRow
                                    objectName: "checklistRow_" + index
                                    required property var modelData
                                    required property int index
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 48
                                    padding: 0
                                    hoverEnabled: true
                                    Accessible.name: win.tr("checklistAccessible", {
                                        title: checklistRow.modelData.title || ""
                                    })
                                    background: Rectangle {
                                        radius: Theme.rSm
                                        color: checklistRow.hovered ? Theme.surface
                                               : checklistRow.modelData.checked ? Theme.surface
                                               : "transparent"
                                    }
                                    contentItem: RowLayout {
                                        anchors.leftMargin: Theme.s2
                                        anchors.rightMargin: Theme.s2
                                        spacing: Theme.s3
                                        Rectangle {
                                            objectName: "checklistBox_" + checklistRow.index
                                            implicitWidth: 18
                                            implicitHeight: 18
                                            Layout.preferredWidth: 18
                                            Layout.preferredHeight: 18
                                            radius: Theme.rSm
                                            color: checklistRow.modelData.checked ? Theme.accent : "transparent"
                                            border.width: 1
                                            border.color: checklistRow.modelData.checked ? Theme.accent : Theme.border
                                            Canvas {
                                                id: checklistCheckCanvas
                                                anchors.centerIn: parent
                                                width: 12
                                                height: 12
                                                visible: checklistRow.modelData.checked
                                                onPaint: {
                                                    var ctx = getContext("2d")
                                                    ctx.reset()
                                                    ctx.strokeStyle = Theme.accentText
                                                    ctx.lineWidth = 2
                                                    ctx.lineCap = "round"
                                                    ctx.lineJoin = "round"
                                                    ctx.beginPath()
                                                    ctx.moveTo(1, 6); ctx.lineTo(4.5, 9.5); ctx.lineTo(11, 2.5)
                                                    ctx.stroke()
                                                }
                                                Connections {
                                                    target: Theme
                                                    function onDarkChanged() { checklistCheckCanvas.requestPaint() }
                                                }
                                            }
                                        }
                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            spacing: 1
                                            Text {
                                                Layout.fillWidth: true
                                                text: checklistRow.modelData.title || ""
                                                color: Theme.textColor
                                                font.family: Theme.fontUi
                                                font.pixelSize: Theme.fsBody
                                                font.bold: true
                                                elide: Text.ElideRight
                                            }
                                            Text {
                                                Layout.fillWidth: true
                                                text: checklistRow.modelData.path || ""
                                                color: Theme.textMuted
                                                font.family: Theme.fontMono
                                                font.pixelSize: Theme.fsLabel
                                                elide: Text.ElideMiddle
                                            }
                                        }
                                    }
                                    onClicked: sf.setChecklistChecked(
                                        checklistRow.index, !checklistRow.modelData.checked)
                                }
                            }
                        }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s2
                AppButton {
                    objectName: "checklistSelectAll"
                    text: win.tr("checklistSelectAll")
                    onClicked: {
                        for (let i = 0; i < sf.checklist.length; ++i)
                            sf.setChecklistChecked(i, true)
                    }
                }
                AppButton {
                    objectName: "checklistClearAll"
                    text: win.tr("checklistClearAll")
                    onClicked: {
                        for (let i = 0; i < sf.checklist.length; ++i)
                            sf.setChecklistChecked(i, false)
                    }
                }
                Item { Layout.fillWidth: true }
                AppButton {
                    objectName: "checklistCancel"
                    text: win.tr("cancel")
                    onClicked: sf.closeChecklist()
                }
                AppButton {
                    objectName: "checklistStart"
                    text: win.tr("checklistStart")
                    variant: "primary"
                    enabled: sf.checklist.filter(function(item) { return item.checked }).length > 0
                    onClicked: sf.startChecklist()
                }
            }
        }
    }
    FolderDialog {
        id: outPicker
        title: win.tr("chooseOutputFolderTitle")
        onAccepted: sf.setOutputRoot(selectedFolder.toString())
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.s4
        spacing: Theme.s3

        HoverHandler {
            onPointChanged: if (win.railOpen && !win.narrow) rail.wakeMascot()
        }

        // ---------- top import + run bar (constant) ----------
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
                    IconButton {
                        visible: win.narrow
                        glyph: "chevronRight"
                        rotation: (win.narrow ? narrowRail.opened : win.railOpen) ? 180 : 0
                        text: win.narrow
                              ? (narrowRail.opened ? win.tr("sidePanelHide") : win.tr("sidePanelShow"))
                              : (win.railOpen ? win.tr("sidePanelHide") : win.tr("sidePanelShow"))
                        onClicked: {
                            if (win.narrow) { if (narrowRail.opened) narrowRail.close(); else narrowRail.open() }
                            else win.railOpen = !win.railOpen
                        }
                    }
                    IconButton {
                        glyph: sf.dark ? "sun" : "moon"
                        text: sf.dark ? win.tr("themeToLight") : win.tr("themeToDark")
                        onClicked: sf.toggleTheme()
                    }
                    IconButton {
                        glyph: "settings"
                        text: win.tr("settings")
                        onClicked: settings.open()
                    }
                }
                RowLayout {
                    id: topBarControls
                    objectName: "topBarControls"
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    visible: sf.lessonPath.length > 0
                    TextField {
                        id: pathField
                        Layout.fillWidth: true
                        Layout.minimumWidth: 140
                        text: sf.lessonPath
                        placeholderText: win.tr("lessonPathPlaceholder")
                        enabled: !sf.busy
                        Accessible.name: win.tr("lessonPathAccessible")
                        onTextChanged: if (text !== sf.lessonPath) sf.setPath(text)
                        onAccepted: if (!sf.busy) sf.run()
                    }
                    AppButton { objectName: "topChooseLesson"; text: win.tr("chooseLesson"); onClicked: filePicker.open() }
                    AppButton { objectName: "topChooseFolder"; text: win.tr("chooseFolder"); onClicked: folderPicker.open() }
                    AppButton {
                        id: runButton
                        objectName: "runButton"
                        text: sf.busy ? win.tr("running") : win.tr("run")
                        variant: "primary"
                        visible: sf.mainView !== "Run"
                        enabled: !sf.busy
                        onClicked: sf.run()
                    }
                }
                Text {
                    objectName: "queueNoticeText"
                    Layout.fillWidth: true
                    visible: sf.queueNotice.length > 0
                    text: sf.queueNotice
                    color: Theme.warning
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    wrapMode: Text.Wrap
                }
            }
        }

        // ---------- main split: left column | one centre view ----------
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
                readerItem: reader
                bookmarkModelItem: bookmarkModel
                reading: sf.mainView === "Read"
                outlineOpen: win.outlineOpen
                showUsage: sf.mainView === "Run"
                activeNav: win.activeNav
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
                onHomeRequested: win.goHome()
                onLibraryRequested: win.goLibrary()
                onReadRequested: win.goRead()
                onOutlineCloseRequested: win.outlineOpen = false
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
                    active: win.promptOpen && promptPanel.visible
                }

                // ----- one centre view: Home / Run / Read -----
                Rectangle {
                    id: centerCard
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
                        onSourceChanged: win.readerReady = false
                        onStatusChanged: {
                            if (status === PdfDocument.Ready) {
                                win.readerReady = false
                                reader.fitWidth()
                                const saved = sf.lastPage(sf.pdfSource, doc.pageCount)
                                Qt.callLater(function() {
                                    if (doc.status !== PdfDocument.Ready)
                                        return
                                    if (saved >= 0 && saved < doc.pageCount) {
                                        if (reader.currentPage !== saved)
                                            reader.goToPage(saved)
                                    } else if (reader.currentPage !== 0) {
                                        reader.goToPage(0)
                                    }
                                    win.readerReady = true
                                    rail.expandOutline()
                                    if (win.narrow) narrowRailView.expandOutline()
                                })
                            } else {
                                win.readerReady = false
                            }
                        }
                    }
                    PdfBookmarkModel {
                        id: bookmarkModel
                        document: doc
                    }

                    Item {
                        anchors.fill: parent
                        clip: true

                        HomeView {
                            id: homeView
                            anchors.fill: parent
                            visible: sf.mainView === "Home" && win.navSection === "home"
                            app: sf
                            dropActive: dropArea.containsDrag
                            onChooseLesson: filePicker.open()
                            onChooseFolder: folderPicker.open()
                            onChoosePdf: pdfPicker.open()
                        }

                        LibraryView {
                            id: libraryView
                            anchors.fill: parent
                            visible: sf.mainView === "Home" && win.navSection === "library"
                            app: sf
                        }

                        // ----- Run state: vertical step timeline + right prompt section -----
                        RunView {
                            id: runView
                            anchors.fill: parent
                            visible: sf.mainView === "Run"
                            app: sf
                        }

                        // ----- Read state: PDF reader + right context pane -----
                        Item {
                            id: readView
                            objectName: "readView"
                            anchors.fill: parent
                            visible: sf.mainView === "Read"

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: Theme.s2
                                spacing: Theme.s2

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    spacing: Theme.s2

                                    Text {
                                        objectName: "sourceUnverifiedNote"
                                        Layout.fillWidth: true
                                        visible: sf.sourceUnverified
                                        text: win.tr("revalidateUnverifiedSource")
                                        color: Theme.warning
                                        font.family: Theme.fontUi
                                        font.pixelSize: Theme.fsLabel
                                        wrapMode: Text.Wrap
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        spacing: Theme.s2
                                        Text {
                                            id: documentTitleText
                                            objectName: "documentTitle"
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 120
                                            text: sf.documentTitle
                                            color: Theme.textColor
                                            font.family: Theme.fontUi
                                            font.pixelSize: Theme.fsTitle
                                            font.bold: true
                                            wrapMode: Text.NoWrap
                                            maximumLineCount: 1
                                            elide: Text.ElideRight
                                            HoverHandler { id: documentTitleHover }
                                        }
                                        ToolTip {
                                            objectName: "documentTitleToolTip"
                                            visible: documentTitleHover.hovered && sf.documentTitle.length > 0
                                            delay: 350
                                            text: sf.documentTitle
                                        }
                                        AppButton {
                                            text: win.outlineOpen ? win.tr("hideOutline") : win.tr("showOutline")
                                            Accessible.name: win.outlineOpen ? win.tr("hideOutlineAccessible")
                                                              : win.tr("showOutlineAccessible")
                                            onClicked: win.outlineOpen = !win.outlineOpen
                                        }
                                        AppButton { text: win.tr("openPdfShort"); onClicked: sf.openPdf() }
                                        AppButton { text: win.tr("openOutputFolder"); onClicked: sf.openFolder() }
                                    }

                                    Rectangle {
                                        id: readerArea
                                        objectName: "readerSurface"
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        color: Theme.surfaceSunken
                                        radius: Theme.rMd
                                        border.width: 1
                                        border.color: Theme.border
                                        clip: true

                                        Rectangle {
                                            anchors.fill: parent
                                            anchors.margins: 1
                                            radius: Theme.rMd - 1
                                            color: "transparent"
                                            border.width: 1
                                            border.color: Theme.border
                                            opacity: 0.45
                                            Accessible.ignored: true
                                        }

                                        PdfMultiPageView {
                                            id: reader
                                            objectName: "pdfReader"
                                            anchors.fill: parent
                                            anchors.margins: Theme.s2
                                            visible: sf.mainView === "Read" && sf.pdfSource !== ""
                                                     && doc.status === PdfDocument.Ready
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
                                            onCurrentPageChanged: {
                                                if (visible && win.readerReady && doc.status === PdfDocument.Ready
                                                        && sf.pdfSource !== "")
                                                    sf.setLastPage(sf.pdfSource, currentPage)
                                            }
                                        }

                                        ColumnLayout {
                                            anchors.centerIn: parent
                                            width: Math.min(parent.width - Theme.s6 * 2, 460)
                                            spacing: Theme.s3
                                            visible: sf.mainView === "Read" && !reader.visible

                                            readonly property bool docError: doc.status === PdfDocument.Error
                                            StatusChip {
                                                Layout.alignment: Qt.AlignHCenter
                                                kind: parent.docError ? "error" : "working"
                                                label: parent.docError ? win.tr("pdfErrorChip") : win.tr("loadingPdf")
                                            }
                                            BusyIndicator {
                                                Layout.alignment: Qt.AlignHCenter
                                                visible: !parent.docError
                                                running: visible
                                            }
                                            Text {
                                                Layout.fillWidth: true
                                                horizontalAlignment: Text.AlignHCenter
                                                wrapMode: Text.Wrap
                                                visible: parent.docError
                                                color: Theme.danger
                                                font.family: Theme.fontUi
                                                font.pixelSize: Theme.fsBody
                                                text: parent.docError
                                                      ? win.tr("pdfLoadError", { error: doc.error }) : ""
                                            }
                                        }
                                    }

                                    // ----- bottom bar: page x / y, reading progress, zoom -----
                                    Rectangle {
                                        id: readerBottomBar
                                        objectName: "readerBottomBar"
                                        visible: reader.visible
                                        Layout.fillWidth: true
                                        implicitHeight: 44
                                        radius: Theme.rMd
                                        color: Theme.surfaceAlt
                                        border.width: 1
                                        border.color: Theme.border
                                        RowLayout {
                                            anchors.fill: parent
                                            anchors.margins: Theme.s2
                                            spacing: Theme.s1
                                            IconButton {
                                                glyph: "chevronRight"
                                                rotation: 180
                                                text: win.tr("previousPage")
                                                enabled: reader.currentPage > 0
                                                onClicked: reader.goToPage(Math.max(0, reader.currentPage - 1))
                                            }
                                            Text {
                                                objectName: "pageLabel"
                                                text: win.tr("pageOf", { current: reader.currentPage + 1,
                                                                        total: Math.max(1, doc.pageCount) })
                                                color: Theme.textColor
                                                font.family: Theme.fontUi
                                                font.pixelSize: Theme.fsLabel
                                                Layout.minimumWidth: 52
                                                horizontalAlignment: Text.AlignHCenter
                                            }
                                            IconButton {
                                                glyph: "chevronRight"
                                                text: win.tr("nextPage")
                                                enabled: reader.currentPage + 1 < doc.pageCount
                                                onClicked: reader.goToPage(Math.min(Math.max(0, doc.pageCount - 1), reader.currentPage + 1))
                                            }
                                            Rectangle {
                                                implicitWidth: 1
                                                implicitHeight: 20
                                                Layout.preferredWidth: 1
                                                Layout.preferredHeight: 20
                                                color: Theme.border
                                            }
                                            ProgressBar {
                                                id: readingProgressBar
                                                objectName: "readingProgressBar"
                                                Layout.fillWidth: true
                                                Layout.minimumWidth: 60
                                                Layout.preferredHeight: 6
                                                implicitHeight: 6
                                                padding: 0
                                                from: 0
                                                to: Math.max(1, doc.pageCount)
                                                value: doc.pageCount > 0 ? reader.currentPage + 1 : 0
                                                Accessible.name: win.tr("readingProgress")
                                                background: Rectangle {
                                                    implicitHeight: 6
                                                    radius: 3
                                                    color: Theme.surfaceSunken
                                                }
                                                contentItem: Item {
                                                    implicitHeight: 6
                                                    clip: true
                                                    Rectangle {
                                                        width: parent.width * readingProgressBar.visualPosition
                                                        height: parent.height
                                                        radius: 3
                                                        color: Theme.accent
                                                    }
                                                }
                                            }
                                            Rectangle {
                                                implicitWidth: 1
                                                implicitHeight: 20
                                                Layout.preferredWidth: 1
                                                Layout.preferredHeight: 20
                                                color: Theme.border
                                            }
                                            IconButton { glyph: "minus"; text: win.tr("zoomOut"); onClicked: reader.zoom(1 / 1.15) }
                                            IconButton { glyph: "plus"; text: win.tr("zoomIn"); onClicked: reader.zoom(1.15) }
                                            IconButton { glyph: "fit"; text: win.tr("fitWidth"); onClicked: reader.fitWidth() }
                                        }
                                    }
                                }

                                ReadContextPane {
                                    id: readContext
                                    Layout.fillHeight: true
                                    Layout.preferredWidth: win.width < 900 ? 220 : 264
                                    Layout.minimumWidth: 200
                                    Layout.maximumWidth: 320
                                    app: sf
                                    readerItem: reader
                                }
                            }
                        }
                    }
                }

                // ----- collapsible, resizable prompt inspector -----
                Rectangle {
                    id: promptPanel
                    objectName: "promptPanel"
                    visible: sf.mainView !== "Run"
                             && (sf.state === Controller.Failed || sf.state === Controller.Cancelled)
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
                                text: win.promptOpen ? win.tr("promptCollapse") : win.tr("promptExpand")
                                onClicked: win.promptOpen = !win.promptOpen
                            }
                            Text {
                                objectName: "promptHeaderText"
                                text: win.tr("promptHeader")
                                color: Theme.textMuted
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsLabel
                                Layout.fillWidth: true
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                            }
                            Text {
                                text: sf.prompt.length > 0 ? win.tr("promptChars", { n: sf.prompt.length })
                                      : sf.busy ? win.tr("promptWaitingStage1") : win.tr("notAvailable")
                                color: Theme.textMuted
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsLabel
                            }
                            AppButton {
                                text: win.tr("copy")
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
                                    text: sf.busy ? win.tr("promptAppearsAfterStage1") : win.tr("noPromptYet")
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
                objectName: "bottomStatusText"
                Layout.fillWidth: true
                text: (sf.mainView === "Read" && reader.visible && doc.pageCount > 0)
                      ? win.tr("readingPageStatus", { current: reader.currentPage + 1,
                                                      total: doc.pageCount })
                      : ((rail.workshopSettledIdle
                          && (sf.state === Controller.Done || sf.state === Controller.Cancelled))
                         ? win.tr("initialStatus")
                         : (((sf.state === Controller.Failed || sf.state === Controller.Cancelled)
                             && sf.plainError.length > 0)
                            ? sf.plainError : win.lastLine(sf.statusText)))
                color: Theme.textMuted
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsLabel
                elide: Text.ElideRight
            }
            AppButton { objectName: "detailsButton"; text: win.tr("details"); onClicked: details.open() }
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
        contentItem: SideRail {
            id: narrowRailView
            app: sf
            persistLayout: false
            readerItem: reader
            bookmarkModelItem: bookmarkModel
            reading: sf.mainView === "Read"
            outlineOpen: win.outlineOpen
            showUsage: sf.mainView === "Run"
            activeNav: win.activeNav
            onHomeRequested: win.goHome()
            onLibraryRequested: win.goLibrary()
            onReadRequested: win.goRead()
            onOutlineCloseRequested: win.outlineOpen = false
        }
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
                    text: win.tr("settingsTitle")
                    color: Theme.textColor
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsTitle
                    font.bold: true
                    Layout.fillWidth: true
                }
                Text {
                    text: win.tr("versionLabel")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { text: win.tr("themeLabel"); color: Theme.textMuted; font.family: Theme.fontUi; font.pixelSize: Theme.fsBody; Layout.fillWidth: true }
                AppButton { text: sf.dark ? win.tr("themeDark") : win.tr("themeLight"); onClicked: sf.toggleTheme() }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { text: win.tr("showMascotLabel"); color: Theme.textMuted; font.family: Theme.fontUi; font.pixelSize: Theme.fsBody; Layout.fillWidth: true }
                AppButton {
                    objectName: "showMascotToggle"
                    text: sf.showMascot ? win.tr("on") : win.tr("off")
                    Accessible.name: sf.showMascot ? win.tr("mascotHideAccessible") : win.tr("mascotShowAccessible")
                    onClicked: sf.setShowMascot(!sf.showMascot)
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { text: win.tr("reduceMotionLabel"); color: Theme.textMuted; font.family: Theme.fontUi; font.pixelSize: Theme.fsBody; Layout.fillWidth: true }
                AppButton {
                    objectName: "reducedMotionToggle"
                    text: sf.reducedMotion ? win.tr("on") : win.tr("off")
                    Accessible.name: sf.reducedMotion ? win.tr("reduceMotionDisable") : win.tr("reduceMotionEnable")
                    onClicked: sf.setReducedMotion(!sf.reducedMotion)
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Text { text: win.tr("modelLabel"); color: Theme.textMuted; font.family: Theme.fontUi; font.pixelSize: Theme.fsBody; Layout.fillWidth: true }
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
                Text { text: win.tr("outputFolderLabel"); color: Theme.textMuted; font.family: Theme.fontUi; font.pixelSize: Theme.fsBody; Layout.fillWidth: true }
                AppButton { text: win.tr("change"); enabled: !sf.busy; onClicked: outPicker.open() }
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
                text: win.tr("runWarnings", { n: sf.warnings.length })
                color: Theme.warning
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsLabel
                wrapMode: Text.Wrap
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: Theme.s2
                AppButton {
                    text: win.tr("resetLayout")
                    onClicked: { win.resetWorkspace(); settings.close() }
                }
                Item { Layout.fillWidth: true }
                AppButton {
                    text: win.tr("close")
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
                text: win.tr("detailsTitle")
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
                        text: sf.statusText + (sf.validationErrors.length > 0
                              ? "\n" + win.tr("validationErrorsHeader") + "\n"
                                + sf.validationErrors.join("\n") : "")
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
                text: sf.logPath.length > 0 ? win.tr("logPrefix", { path: sf.logPath }) : ""
                color: Theme.textMuted
                font.family: Theme.fontMono
                font.pixelSize: Theme.fsLabel
                elide: Text.ElideMiddle
            }
            RowLayout {
                Layout.fillWidth: true
                AppButton {
                    text: win.tr("openOutputFolder")
                    enabled: sf.outputDir.length > 0 || sf.outputRoot.length > 0
                    onClicked: sf.openFolder()
                }
                Item { Layout.fillWidth: true }
                AppButton { text: win.tr("close"); variant: "primary"; onClicked: details.close() }
            }
        }
    }
}
