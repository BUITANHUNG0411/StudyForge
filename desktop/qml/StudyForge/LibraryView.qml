pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// "Thư viện" tab: the generated-document list lives here, not in the left rail.
Item {
    id: root
    objectName: "libraryView"
    property var app

    function tr(key, args) {
        var s = root.app ? root.app.tr(key) : key
        if (args) {
            for (let k in args)
                s = s.split("{" + k + "}").join(String(args[k]))
        }
        return s
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Theme.s4
        spacing: Theme.s3

        RowLayout {
            Layout.fillWidth: true
            spacing: Theme.s2
            ColumnLayout {
                Layout.fillWidth: true
                spacing: Theme.s1
                Text {
                    Layout.fillWidth: true
                    text: root.tr("libraryTitle")
                    color: Theme.textColor
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsDisplay
                    font.bold: true
                    elide: Text.ElideRight
                }
                Text {
                    Layout.fillWidth: true
                    text: root.tr("librarySubtitle")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsBody
                    wrapMode: Text.WordWrap
                }
            }
            Text {
                visible: root.app && root.app.history.length > 0
                text: root.app ? root.tr("docCount", { n: root.app.history.length }) : ""
                color: Theme.textMuted
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsLabel
                Layout.alignment: Qt.AlignTop
            }
        }

        ListView {
            id: libraryList
            objectName: "libraryList"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: Theme.s2
            model: root.app ? root.app.history : []
            enabled: root.app ? !root.app.busy : false
            Accessible.name: root.tr("libraryTitle")
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            delegate: ItemDelegate {
                id: entry
                required property var modelData
                required property int index
                width: libraryList.width
                implicitHeight: 116
                hoverEnabled: true
                padding: 0
                Accessible.name: root.tr("libraryOpenAccessible", { title: modelData.title || "" })
                background: Rectangle {
                    radius: Theme.rMd
                    color: entry.hovered ? Theme.surfaceAlt : Theme.surface
                    border.width: entry.visualFocus ? 2 : 1
                    border.color: entry.visualFocus ? Theme.accent : Theme.border
                }
                contentItem: Item {
                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: Theme.s2
                        spacing: Theme.s3

                        Rectangle {
                            Layout.preferredWidth: 108
                            Layout.preferredHeight: 68
                            Layout.alignment: Qt.AlignVCenter
                            radius: Theme.rSm
                            color: Theme.surfaceSunken
                            clip: true
                            Image {
                                id: libraryThumb
                                anchors.fill: parent
                                source: entry.modelData.thumbnail ? entry.modelData.thumbnail : ""
                                fillMode: Image.PreserveAspectCrop
                                verticalAlignment: Image.AlignVCenter
                                horizontalAlignment: Image.AlignHCenter
                                smooth: true
                                visible: String(libraryThumb.source).length > 0
                                Accessible.ignored: true
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignVCenter
                            spacing: Theme.s1
                            Text {
                                Layout.fillWidth: true
                                text: entry.modelData.title || ""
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
                                    text: entry.modelData.pageCount > 0
                                          ? root.tr("pageCount", { n: entry.modelData.pageCount }) : ""
                                    color: Theme.textMuted
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fsLabel
                                }
                                Item { Layout.fillWidth: true }
                                Text {
                                    text: entry.modelData.when || ""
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
                                    width: parent.width * Math.max(0, Math.min(1, entry.modelData.progress || 0))
                                    height: parent.height
                                    radius: parent.radius
                                    color: Theme.accent
                                }
                            }
                            Text {
                                Layout.fillWidth: true
                                text: entry.modelData.lastPage >= 0 && entry.modelData.pageCount > 0
                                      ? root.tr("readingProgressCard", {
                                            percent: Math.round((entry.modelData.progress || 0) * 100),
                                            current: entry.modelData.lastPage + 1,
                                            total: entry.modelData.pageCount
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
                                visible: (entry.modelData.warnings ? entry.modelData.warnings.length : 0) > 0
                                      || (entry.modelData.validationErrors ? entry.modelData.validationErrors.length : 0) > 0
                                      || (entry.modelData.latexErrors || 0) > 0
                                StatusChip {
                                    visible: entry.modelData.warnings && entry.modelData.warnings.length > 0
                                    kind: "warning"
                                    label: root.tr("chipWarnings", { n: entry.modelData.warnings ? entry.modelData.warnings.length : 0 })
                                }
                                StatusChip {
                                    visible: entry.modelData.validationErrors && entry.modelData.validationErrors.length > 0
                                    kind: "error"
                                    label: root.tr("chipValidationErrors", { n: entry.modelData.validationErrors ? entry.modelData.validationErrors.length : 0 })
                                }
                                StatusChip {
                                    visible: (entry.modelData.latexErrors || 0) > 0
                                    kind: "error"
                                    label: root.tr("chipLatexErrors", { n: entry.modelData.latexErrors || 0 })
                                }
                            }
                        }
                    }
                }
                onClicked: if (root.app && !root.app.busy) root.app.openHistory(index)
            }
        }
    }

        Text {
            anchors.centerIn: parent
            visible: !root.app || root.app.history.length === 0
            width: Math.min(root.width - Theme.s6 * 2, 420)
            horizontalAlignment: Text.AlignHCenter
            text: root.tr("libraryEmpty")
            color: Theme.textMuted
            font.family: Theme.fontUi
            font.pixelSize: Theme.fsBody
            wrapMode: Text.Wrap
        }
}
