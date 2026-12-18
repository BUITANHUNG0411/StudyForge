pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Left rail: navigation, outline-first reading layout with a compact Workshop
// strip, or the full Workshop panel on Home/Library/Run.
Item {
    id: railRoot
    objectName: persistLayout ? "sideRail" : "narrowSideRail"
    property var app
    property bool persistLayout: true
    property var readerItem: null
    property var bookmarkModelItem: null
    property bool reading: false
    property bool outlineOpen: false
    property bool showUsage: false
    property string activeNav: "home"
    property int currentOutlineRow: 0
    readonly property alias workshopSettledIdle: workshopPanel.settledIdle
    signal homeRequested()
    signal libraryRequested()
    signal readRequested()
    signal outlineCloseRequested()

    function tr(key, args) {
        var s = railRoot.app ? railRoot.app.tr(key) : key
        if (args) {
            for (let k in args)
                s = s.split("{" + k + "}").join(String(args[k]))
        }
        return s
    }

    function resetLayout() {
        workshopPanel.expanded = true
    }

    function wakeMascot() {
        workshopPanel.wakeMascot()
    }

    function expandOutline() {
        try { outlineTree.expandRecursively(0) } catch (e) {}
        Qt.callLater(railRoot.syncOutlineToPage)
    }

    function syncOutlineToPage() {
        if (!outlineTree || !railRoot.bookmarkModelItem || !railRoot.readerItem)
            return
        const total = outlineTree.rows
        if (total <= 0)
            return
        const page = railRoot.readerItem.currentPage
        let fallback = 0
        let matched = -1
        for (let index = 0; index < total; ++index) {
            const modelIndex = outlineTree.modelIndex(index, 0)
            if (!modelIndex || !modelIndex.valid)
                continue
            const bookmarkPage = railRoot.bookmarkModelItem.data(modelIndex, 258)
            if (bookmarkPage === undefined || bookmarkPage === null)
                continue
            if (bookmarkPage <= page)
                fallback = index
            if (bookmarkPage === page) {
                matched = index
                break
            }
        }
        railRoot.currentOutlineRow = matched >= 0 ? matched : fallback
    }

    function navObjectName(key) {
        const prefix = persistLayout ? "nav" : "drawerNav"
        if (key === "home") return prefix + "Home"
        if (key === "library") return prefix + "Library"
        return prefix + "Read"
    }

    function groupDigits(value) {
        let s = String(Math.round(Number(value) || 0))
        let out = ""
        while (s.length > 3) {
            out = "." + s.slice(-3) + out
            s = s.slice(0, -3)
        }
        return s + out
    }

    component NavButton: ItemDelegate {
        id: navItem
        property string navKey: ""
        property string labelKey: ""
        objectName: railRoot.navObjectName(navKey)
        Layout.fillWidth: true
        Layout.preferredHeight: 32
        padding: 0
        hoverEnabled: true
        enabled: navKey !== "read" || (railRoot.app && railRoot.app.pdfSource.length > 0)
        readonly property bool active: railRoot.activeNav === navKey
        Accessible.name: railRoot.tr(labelKey)
        background: Rectangle {
            radius: Theme.rMd
            color: navItem.active
                   ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b,
                             Theme.dark ? 0.18 : 0.12)
                   : navItem.hovered ? Theme.surfaceAlt : "transparent"
            border.width: navItem.visualFocus ? 2 : (navItem.active ? 1 : 0)
            border.color: navItem.visualFocus || navItem.active ? Theme.accent : Theme.border
        }
        contentItem: Text {
            text: railRoot.tr(navItem.labelKey)
            color: navItem.active ? Theme.accent : Theme.textColor
            font.family: Theme.fontUi
            font.pixelSize: Theme.fsLabel
            font.bold: navItem.active
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        onClicked: {
            if (navKey === "home") railRoot.homeRequested()
            else if (navKey === "library") railRoot.libraryRequested()
            else if (navKey === "read") railRoot.readRequested()
        }
    }

    Connections {
        target: railRoot.readerItem
        enabled: railRoot.readerItem !== null
        function onCurrentPageChanged() { Qt.callLater(railRoot.syncOutlineToPage) }
    }

    HoverHandler {
        onPointChanged: railRoot.wakeMascot()
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: Theme.s2

        // ----- navigation -----
        RowLayout {
            objectName: "sideNav"
            Layout.fillWidth: true
            spacing: Theme.s1
            NavButton { navKey: "home"; labelKey: "navHome" }
            NavButton { navKey: "library"; labelKey: "navLibrary" }
            NavButton { navKey: "read"; labelKey: "navRead" }
        }

        // ----- Read: outline first, then the compact Workshop strip -----
        Panel {
            id: outlinePanel
            objectName: railRoot.persistLayout ? "outlinePanel" : "drawerOutlinePanel"
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: railRoot.reading && railRoot.outlineOpen
            title: ""

            ColumnLayout {
                anchors.fill: parent
                spacing: Theme.s1

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.s1
                    Text {
                        Layout.fillWidth: true
                        text: railRoot.tr("outlineTitle")
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        font.capitalization: Font.AllUppercase
                        elide: Text.ElideRight
                    }
                    IconButton {
                        glyph: "x"
                        text: railRoot.tr("closeOutline")
                        onClicked: railRoot.outlineCloseRequested()
                    }
                }

                TreeView {
                    id: outlineTree
                    objectName: railRoot.persistLayout ? "pdfOutline" : "drawerPdfOutline"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: railRoot.bookmarkModelItem
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    columnWidthProvider: function(column) { return Math.max(80, outlineTree.width - 2) }
                    rowHeightProvider: function(row) { return 32 }
                    onWidthChanged: forceLayout()
                    onRowsChanged: Qt.callLater(railRoot.syncOutlineToPage)
                    delegate: ItemDelegate {
                        id: outlineRow
                        required property string title
                        required property int page
                        required property int level
                        required property int row
                        readonly property bool current: outlineRow.row === railRoot.currentOutlineRow
                        implicitHeight: 34
                        width: outlineTree.width
                        padding: 0
                        hoverEnabled: true
                        Accessible.name: railRoot.tr("outlineRowAccessible", { title: title, page: page + 1 })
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
                            font.bold: outlineRow.current
                            elide: Text.ElideRight
                            leftPadding: Theme.s2 + outlineRow.level * Theme.s3
                            verticalAlignment: Text.AlignVCenter
                        }
                        onClicked: {
                            railRoot.currentOutlineRow = outlineRow.row
                            if (railRoot.readerItem) railRoot.readerItem.goToPage(outlineRow.page)
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    visible: railRoot.readerItem && railRoot.bookmarkModelItem
                             && outlineTree.rows === 0
                    text: railRoot.tr("noBookmarks")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    wrapMode: Text.WordWrap
                }
            }
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: railRoot.reading && !railRoot.outlineOpen
        }

        WorkshopPanel {
            id: workshopPanel
            objectName: railRoot.persistLayout ? "workshopPanel" : "drawerWorkshopPanel"
            mascotObjectName: railRoot.persistLayout ? "mascot" : "drawerMascot"
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            visible: railRoot.app ? railRoot.app.showMascot : true
            compact: railRoot.reading
            app: railRoot.app
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: !railRoot.reading
        }

        // ----- compact Model & usage: only while a run is active -----
        Rectangle {
            id: usagePanel
            objectName: railRoot.persistLayout ? "usagePanel" : "drawerUsagePanel"
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            implicitHeight: usageColumn.implicitHeight + Theme.s4 * 2
            visible: !railRoot.reading && railRoot.showUsage
            color: Theme.surface
            radius: Theme.rLg
            border.width: 1
            border.color: Theme.border

            ColumnLayout {
                id: usageColumn
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: Theme.s4
                spacing: Theme.s1

                Text {
                    Layout.fillWidth: true
                    text: railRoot.tr("usageTitle")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    font.capitalization: Font.AllUppercase
                    elide: Text.ElideRight
                }

                RowLayout {
                    visible: railRoot.app && railRoot.app.model.length > 0
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        text: railRoot.tr("modelLabel")
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    Text {
                        id: compactModel
                        text: railRoot.app ? railRoot.app.model : ""
                        color: Theme.textColor
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fsLabel
                        elide: Text.ElideMiddle
                        Layout.maximumWidth: Math.max(60, usagePanel.width * 0.5)
                        Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                        horizontalAlignment: Text.AlignRight
                        HoverHandler { id: compactModelHover }
                        TapHandler { onTapped: if (railRoot.app) railRoot.app.copyText(compactModel.text) }
                    }
                    ToolTip {
                        visible: compactModelHover.hovered
                        delay: 350
                        text: railRoot.tr("clickToCopy")
                    }
                }

                RowLayout {
                    objectName: railRoot.persistLayout ? "environmentRow" : "drawerEnvironmentRow"
                    visible: railRoot.app && railRoot.app.environmentStatus.length > 0
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        text: railRoot.tr("environmentLabel")
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    Text {
                        objectName: railRoot.persistLayout ? "environmentStatusText" : "drawerEnvironmentStatusText"
                        text: railRoot.app ? railRoot.app.environmentStatus : ""
                        color: text === "OK" ? Theme.success : Theme.danger
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        elide: Text.ElideMiddle
                        Layout.maximumWidth: Math.max(60, usagePanel.width * 0.55)
                        Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                        horizontalAlignment: Text.AlignRight
                    }
                }

                RowLayout {
                    visible: railRoot.app && railRoot.app.requests >= 0
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        text: railRoot.tr("requestsLabel")
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    Text {
                        objectName: railRoot.persistLayout ? "usageRequests" : "drawerUsageRequests"
                        text: railRoot.app && railRoot.app.requests >= 0 ? "" + railRoot.app.requests : ""
                        color: Theme.textColor
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fsLabel
                        Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                        horizontalAlignment: Text.AlignRight
                    }
                }

                RowLayout {
                    visible: railRoot.app && railRoot.app.tokensInput >= 0
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        text: railRoot.tr("tokensInLabel")
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    Text {
                        objectName: railRoot.persistLayout ? "usageTokensIn" : "drawerUsageTokensIn"
                        text: railRoot.app && railRoot.app.tokensInput >= 0
                              ? railRoot.groupDigits(railRoot.app.tokensInput) : ""
                        color: Theme.textColor
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fsLabel
                        Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                        horizontalAlignment: Text.AlignRight
                    }
                }

                RowLayout {
                    visible: railRoot.app && railRoot.app.tokensOutput >= 0
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        text: railRoot.tr("tokensOutLabel")
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    Text {
                        objectName: railRoot.persistLayout ? "usageTokensOut" : "drawerUsageTokensOut"
                        text: railRoot.app && railRoot.app.tokensOutput >= 0
                              ? railRoot.groupDigits(railRoot.app.tokensOutput) : ""
                        color: Theme.textColor
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fsLabel
                        Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                        horizontalAlignment: Text.AlignRight
                    }
                }

                RowLayout {
                    visible: railRoot.app && railRoot.app.elapsedSeconds >= 0
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        text: railRoot.tr("elapsedLabel")
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    Text {
                        objectName: railRoot.persistLayout ? "usageElapsed" : "drawerUsageElapsed"
                        text: railRoot.app && railRoot.app.elapsedSeconds >= 0
                              ? railRoot.app.elapsedSeconds.toFixed(1) + " s" : ""
                        color: Theme.textColor
                        font.family: Theme.fontMono
                        font.pixelSize: Theme.fsLabel
                        Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                        horizontalAlignment: Text.AlignRight
                    }
                }
            }
        }
    }
}
