import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Collapsible "Workshop" card: Bit the mascot, its state label, one status
// line and an indeterminate busy bar. `compact` keeps a small Bit + state
// label strip for the Read state.
Rectangle {
    id: panel
    objectName: "workshopPanel"
    property var app
    property bool expanded: true
    property bool compact: false
    property bool showHeader: true
    property int mascotScale: 6
    property string mascotObjectName: "mascot"
    readonly property alias mascot: mascotItem
    readonly property color tone: Theme.stateTone(mascotItem.currentState)
    readonly property string stateLabel: labelFor(mascotItem.currentState)
    readonly property bool settledIdle: mascotItem.currentState === "idle"
                                          || mascotItem.currentState === "resting"
    readonly property string statusLine: {
        if (!app)
            return ""
        if (panel.settledIdle && (app.stateName === "Done" || app.stateName === "Cancelled"))
            return panel.tr("initialStatus")
        if ((app.stateName === "Failed" || app.stateName === "Cancelled")
                && app.plainError.length > 0)
            return app.plainError
        return lastLine(app.statusText)
    }
    readonly property bool busy: app ? app.busy : false

    implicitHeight: content.implicitHeight + Theme.s3 * 2
    color: Theme.surface
    radius: Theme.rLg
    border.width: 1
    border.color: Theme.border
    clip: true

    function tr(key) {
        return panel.app ? panel.app.tr(key) : key
    }

    function labelFor(state) {
        if (state === "reading") return panel.tr("mascotReading")
        if (state === "validating") return panel.tr("mascotValidating")
        if (state === "diagram") return panel.tr("mascotDiagram")
        if (state === "prompt") return panel.tr("mascotPrompt")
        if (state === "generating") return panel.tr("mascotGenerating")
        if (state === "render") return panel.tr("mascotRender")
        if (state === "done") return panel.tr("mascotDone")
        if (state === "failed") return panel.tr("mascotFailed")
        if (state === "cancelled") return panel.tr("mascotCancelled")
        if (state === "resting") return panel.tr("mascotResting")
        return panel.tr("mascotIdle")
    }

    function lastLine(text) {
        const lines = String(text || "").split("\n")
        for (let i = lines.length - 1; i >= 0; --i) {
            if (lines[i].length > 0)
                return lines[i]
        }
        return ""
    }

    function wakeMascot() {
        mascotItem.wake()
    }

    HoverHandler {
        onHoveredChanged: if (hovered) panel.wakeMascot()
    }
    TapHandler {
        onTapped: panel.wakeMascot()
    }

    ColumnLayout {
        id: content
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: Theme.s3
        spacing: Theme.s2

        RowLayout {
            Layout.fillWidth: true
            visible: panel.showHeader && !panel.compact
            spacing: Theme.s1
            IconButton {
                objectName: panel.mascotObjectName === "mascot" ? "workshopToggle" : "drawerWorkshopToggle"
                implicitWidth: 26
                implicitHeight: 26
                Layout.preferredWidth: 26
                Layout.preferredHeight: 26
                glyph: panel.expanded ? "chevronDown" : "chevronRight"
                text: panel.expanded ? panel.tr("workshopCollapse") : panel.tr("workshopExpand")
                onClicked: panel.expanded = !panel.expanded
            }
            Text {
                Layout.fillWidth: true
                text: panel.tr("workshopTitle")
                color: Theme.textMuted
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsLabel
                font.capitalization: Font.AllUppercase
                elide: Text.ElideRight
            }
        }

        RowLayout {
            Layout.fillWidth: true
            visible: panel.compact || panel.expanded
            spacing: panel.compact ? Theme.s2 : Theme.s3

            Mascot {
                id: mascotItem
                objectName: panel.mascotObjectName
                Layout.alignment: Qt.AlignVCenter
                manifest: panel.app ? panel.app.mascotManifest : ({})
                assetBase: panel.app ? panel.app.mascotAssetBase : ""
                reducedMotion: panel.app ? panel.app.reducedMotion : false
                lifecycle: panel.app ? panel.app.stateName : "Idle"
                step: panel.app ? panel.app.activeStep : ""
                scaleFactor: panel.compact ? 2 : panel.mascotScale
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                spacing: Theme.s1

                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.s1
                    Rectangle {
                        objectName: panel.mascotObjectName === "mascot" ? "mascotToneDot" : "drawerMascotToneDot"
                        implicitWidth: 8
                        implicitHeight: 8
                        Layout.preferredWidth: 8
                        Layout.preferredHeight: 8
                        radius: 4
                        color: panel.tone
                        Accessible.ignored: true
                    }
                    Text {
                        objectName: panel.mascotObjectName === "mascot" ? "mascotStateLabel" : "drawerMascotStateLabel"
                        Layout.fillWidth: true
                        text: panel.stateLabel
                        color: Theme.textColor
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        font.bold: true
                        elide: Text.ElideRight
                    }
                }

                Text {
                    objectName: panel.mascotObjectName === "mascot" ? "mascotStatusLine" : "drawerMascotStatusLine"
                    Layout.fillWidth: true
                    visible: !panel.compact
                    text: panel.statusLine
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    wrapMode: Text.WordWrap
                    maximumLineCount: 5
                    elide: Text.ElideRight
                }
            }
        }

        ProgressBar {
            objectName: panel.mascotObjectName === "mascot" ? "mascotProgress" : "drawerMascotProgress"
            Layout.fillWidth: true
            Layout.preferredHeight: 4
            implicitHeight: 4
            padding: 0
            visible: !panel.compact
            opacity: panel.busy ? 1 : 0
            indeterminate: panel.busy
            Accessible.name: panel.tr("workInProgress")
            background: Rectangle {
                implicitHeight: 4
                radius: 2
                color: Theme.surfaceSunken
            }
            contentItem: Item {
                id: barTrack
                implicitHeight: 4
                clip: true
                Rectangle {
                    id: barFill
                    width: Math.max(24, barTrack.width * 0.35)
                    height: barTrack.height
                    radius: 2
                    color: Theme.ember
                    x: -width
                    NumberAnimation on x {
                        running: panel.busy
                        loops: Animation.Infinite
                        from: -barFill.width
                        to: barTrack.width
                        duration: 1100
                    }
                }
            }
        }
    }
}
