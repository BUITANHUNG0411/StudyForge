pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Collapsible left rail: navigation, Workshop (Bit), contextual outline/history
// and a compact Model & usage summary.
Item {
    id: railRoot
    objectName: persistLayout ? "sideRail" : "narrowSideRail"
    property var app
    property bool persistLayout: true
    property var readerItem: null
    property var bookmarkModelItem: null
    property bool reading: false
    property bool outlineOpen: false
    property string activeNav: "home"
    signal homeRequested()
    signal libraryRequested()
    signal readRequested()
    signal outlineCloseRequested()

    function resetLayout() {
        workshopPanel.expanded = true
    }

    function wakeMascot() {
        workshopPanel.wakeMascot()
    }

    function expandOutline() {
        try { outlineTree.expandRecursively(0) } catch (e) {}
    }

    function navObjectName(key) {
        const prefix = persistLayout ? "nav" : "drawerNav"
        if (key === "home") return prefix + "Home"
        if (key === "library") return prefix + "Library"
        return prefix + "Read"
    }

    component NavButton: ItemDelegate {
        id: navItem
        property string navKey: ""
        property string navLabel: ""
        objectName: railRoot.navObjectName(navKey)
        Layout.fillWidth: true
        Layout.preferredHeight: 32
        padding: 0
        hoverEnabled: true
        enabled: navKey !== "read" || (railRoot.app && railRoot.app.pdfSource.length > 0)
        readonly property bool active: railRoot.activeNav === navKey
        Accessible.name: navLabel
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
            text: navItem.navLabel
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
            NavButton { navKey: "home"; navLabel: "Trang chủ" }
            NavButton { navKey: "library"; navLabel: "Thư viện" }
            NavButton { navKey: "read"; navLabel: "Đang đọc" }
        }

        WorkshopPanel {
            id: workshopPanel
            objectName: railRoot.persistLayout ? "workshopPanel" : "drawerWorkshopPanel"
            mascotObjectName: railRoot.persistLayout ? "mascot" : "drawerMascot"
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight
            visible: railRoot.app ? railRoot.app.showMascot : true
            app: railRoot.app
        }

        // ----- contextual panel: outline while reading, else library/history -----
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            Panel {
                id: outlinePanel
                objectName: railRoot.persistLayout ? "outlinePanel" : "drawerOutlinePanel"
                anchors.fill: parent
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
                            text: "MỤC LỤC"
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            font.capitalization: Font.AllUppercase
                            elide: Text.ElideRight
                        }
                        IconButton {
                            glyph: "x"
                            text: "Close outline"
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
                        delegate: ItemDelegate {
                            id: outlineRow
                            required property string title
                            required property int page
                            required property int level
                            readonly property bool current: railRoot.readerItem && railRoot.readerItem.currentPage === outlineRow.page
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
                            onClicked: if (railRoot.readerItem) railRoot.readerItem.goToPage(outlineRow.page)
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        visible: railRoot.readerItem && railRoot.bookmarkModelItem
                                 && outlineTree.rows === 0
                        text: "No bookmarks in this PDF."
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        wrapMode: Text.Wrap
                    }
                }
            }

            Panel {
                id: historyPanel
                objectName: railRoot.persistLayout ? "historyPanel" : "drawerHistoryPanel"
                anchors.fill: parent
                visible: !(railRoot.reading && railRoot.outlineOpen)
                title: "Thư viện"

                ListView {
                    id: historyList
                    objectName: railRoot.persistLayout ? "historyList" : "drawerHistoryList"
                    anchors.fill: parent
                    clip: true
                    focus: true
                    spacing: Theme.s1
                    model: railRoot.app ? railRoot.app.history : []
                    enabled: railRoot.app ? !railRoot.app.busy : false
                    Accessible.name: "Document history"

                    delegate: ItemDelegate {
                        id: row
                        required property var modelData
                        required property int index
                        width: ListView.view.width
                        implicitHeight: 54
                        hoverEnabled: true
                        padding: 0
                        Accessible.name: modelData.title + ", " + modelData.when
                        background: Rectangle {
                            radius: Theme.rMd
                            color: row.hovered ? Theme.surfaceAlt : "transparent"
                            border.width: row.visualFocus ? 2 : 0
                            border.color: Theme.accent
                        }
                        contentItem: Column {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.leftMargin: Theme.s2
                            anchors.rightMargin: Theme.s2
                            spacing: 2
                            Text {
                                text: row.modelData.title
                                color: Theme.textColor
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsBody
                                elide: Text.ElideRight
                                width: parent.width
                            }
                            Text {
                                text: (row.modelData.when || "")
                                      + (row.modelData.pageCount > 0 ? " · " + row.modelData.pageCount + " trang" : "")
                                color: Theme.textMuted
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsLabel
                            }
                        }
                        onClicked: railRoot.app.openHistory(index)
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: historyList.count === 0
                        text: "No generated documents yet."
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                    }
                }
            }
        }

        // ----- compact Model & usage: model + environment status only -----
        Panel {
            id: usagePanel
            objectName: railRoot.persistLayout ? "usagePanel" : "drawerUsagePanel"
            Layout.fillWidth: true
            Layout.preferredHeight: 136
            title: "Model & usage"

            ColumnLayout {
                anchors.fill: parent
                spacing: Theme.s1

                RowLayout {
                    visible: railRoot.app && railRoot.app.model.length > 0
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        text: "Model"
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
                        text: "Click to copy"
                    }
                }

                RowLayout {
                    objectName: railRoot.persistLayout ? "environmentRow" : "drawerEnvironmentRow"
                    visible: railRoot.app && railRoot.app.environmentStatus.length > 0
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        text: "Môi trường"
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
            }
        }
    }
}
