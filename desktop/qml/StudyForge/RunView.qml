pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Run state: vertical five-step timeline from pipeline step events, a short
// collapsible event log, Cancel and the master prompt section on the right.
Item {
    id: root
    objectName: "runView"
    property var app
    property bool logOpen: false
    property real nowTick: Date.now() / 1000

    Timer {
        interval: 500
        repeat: true
        running: root.app ? root.app.busy : false
        onTriggered: root.nowTick = Date.now() / 1000
    }

    function elapsedText(job) {
        if (!job || job.status === "queued")
            return ""
        const end = job.endedAt > 0 ? job.endedAt
                  : Math.max(job.startedAt + (job.elapsed || 0), root.nowTick)
        const seconds = Math.max(0, end - job.startedAt)
        if (seconds < 60)
            return seconds.toFixed(1) + " s"
        const total = Math.floor(seconds)
        return Math.floor(total / 60) + ":" + ("0" + (total % 60)).slice(-2)
    }

    function activeCount() {
        if (!root.app)
            return 0
        return root.app.jobs.filter(function(job) { return job.active }).length
    }

    function selectedStatus() {
        if (!root.app)
            return ""
        for (const job of root.app.jobs) {
            if (job.id === root.app.selectedJobId)
                return job.status
        }
        return ""
    }

    function tr(key, args) {
        var s = root.app ? root.app.tr(key) : key
        if (args) {
            for (let k in args)
                s = s.split("{" + k + "}").join(String(args[k]))
        }
        return s
    }

    function batchMode() {
        return root.app && root.app.jobs.length > 1
    }

    function headingText() {
        if (!root.app)
            return ""
        if (root.batchMode()) {
            if (root.app.busy)
                return root.tr("runHeadingBatchRunning", { n: root.app.jobs.length })
            const jobs = root.app.jobs
            if (jobs.length > 0 && jobs.every(function(job) { return job.status === "failed" }))
                return root.tr("runHeadingFailed")
            if (jobs.length > 0 && jobs.every(function(job) { return job.status === "done" }))
                return root.tr("runHeadingBatchDone", { n: jobs.length })
            let done = 0, failed = 0, cancelled = 0
            for (const job of jobs) {
                if (job.status === "done") done += 1
                else if (job.status === "failed") failed += 1
                else if (job.status === "cancelled") cancelled += 1
            }
            let text = root.tr("runHeadingBatchPartial", { done: done, total: jobs.length })
            if (failed > 0)
                text += " · " + root.tr("jobsCountFailed", { n: failed })
            if (cancelled > 0)
                text += " · " + root.tr("jobsCountCancelled", { n: cancelled })
            return text
        }
        if (app.state === Controller.Failed) return root.tr("runHeadingFailed")
        if (app.state === Controller.Cancelled) return root.tr("runHeadingCancelled")
        if (app.state === Controller.Done) return root.tr("runHeadingDone")
        return root.tr("runHeading")
    }

    function statusLabel(status) {
        if (status === "done") return root.tr("stepStatusDone")
        if (status === "running") return root.tr("stepStatusRunning")
        if (status === "failed") return root.tr("stepStatusFailed")
        if (status === "cancelled") return root.tr("stepStatusCancelled")
        return root.tr("stepStatusPending")
    }

    component StepIcon: Item {
        id: icon
        property string status: "pending"
        implicitWidth: 24
        implicitHeight: 24
        width: 24
        height: 24
        Accessible.ignored: true

        onStatusChanged: canvas.requestPaint()
        Canvas {
            id: canvas
            anchors.fill: parent
            onPaint: {
                var ctx = getContext("2d")
                ctx.reset()
                var cx = width / 2
                var cy = height / 2
                ctx.lineWidth = 2
                ctx.lineCap = "round"
                ctx.lineJoin = "round"
                if (icon.status === "done") {
                    ctx.fillStyle = Theme.success
                    ctx.beginPath(); ctx.arc(cx, cy, 9, 0, Math.PI * 2); ctx.fill()
                    ctx.strokeStyle = Theme.accentText
                    ctx.beginPath()
                    ctx.moveTo(cx - 4, cy); ctx.lineTo(cx - 1, cy + 3); ctx.lineTo(cx + 5, cy - 4)
                    ctx.stroke()
                } else if (icon.status === "running") {
                    ctx.strokeStyle = Theme.working
                    ctx.beginPath(); ctx.arc(cx, cy, 8, 0, Math.PI * 2); ctx.stroke()
                    ctx.fillStyle = Theme.working
                    ctx.beginPath(); ctx.arc(cx, cy, 3, 0, Math.PI * 2); ctx.fill()
                } else if (icon.status === "failed") {
                    ctx.fillStyle = Theme.danger
                    ctx.beginPath(); ctx.arc(cx, cy, 9, 0, Math.PI * 2); ctx.fill()
                    ctx.strokeStyle = Theme.accentText
                    ctx.beginPath()
                    ctx.moveTo(cx - 4, cy - 4); ctx.lineTo(cx + 4, cy + 4)
                    ctx.moveTo(cx + 4, cy - 4); ctx.lineTo(cx - 4, cy + 4)
                    ctx.stroke()
                } else if (icon.status === "cancelled") {
                    ctx.fillStyle = Theme.warning
                    ctx.beginPath(); ctx.arc(cx, cy, 9, 0, Math.PI * 2); ctx.fill()
                    ctx.strokeStyle = Theme.accentText
                    ctx.beginPath(); ctx.moveTo(cx - 4, cy); ctx.lineTo(cx + 4, cy); ctx.stroke()
                } else {
                    ctx.strokeStyle = Theme.border
                    ctx.beginPath(); ctx.arc(cx, cy, 8, 0, Math.PI * 2); ctx.stroke()
                }
            }
            Connections {
                target: Theme
                function onDarkChanged() { canvas.requestPaint() }
            }
        }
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
                Layout.minimumWidth: 120
                spacing: Theme.s1
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        objectName: "runHeadingText"
                        text: root.headingText()
                        color: Theme.textColor
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsTitle
                        font.bold: true
                    }
                    Text {
                        objectName: "overallProgressText"
                        Layout.fillWidth: true
                        visible: root.app && root.app.jobsOverallText.length > 0
                        text: root.app ? root.app.jobsOverallText : ""
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        elide: Text.ElideRight
                    }
                }
                Text {
                    objectName: "runHintText"
                    Layout.fillWidth: true
                    text: root.batchMode()
                          ? root.tr("runHintBatch")
                          : (root.app && root.app.revalidating
                             ? root.tr("revalidateHint") : root.tr("runHint"))
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    elide: Text.ElideRight
                }
            }
            AppButton {
                objectName: "runCancelButton"
                text: root.batchMode() ? root.tr("cancelAll") : root.tr("cancel")
                variant: "danger"
                visible: root.app ? root.app.busy : false
                onClicked: if (root.app) root.app.cancel()
            }
        }
        RowLayout {
            objectName: "runFailedActions"
            Layout.fillWidth: true
            spacing: Theme.s2
            visible: root.app ? (!root.batchMode()
                                 && (root.selectedStatus() === "failed"
                                     || root.selectedStatus() === "cancelled")) : false
            Text {
                objectName: "runValidationErrorText"
                Layout.fillWidth: true
                Layout.minimumWidth: 120
                visible: root.app && root.app.plainValidationError.length > 0
                text: root.app ? root.app.plainValidationError : ""
                color: Theme.danger
                font.family: Theme.fontUi
                font.pixelSize: Theme.fsLabel
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
            }
            AppButton {
                objectName: "runRevalidateButton"
                text: root.tr("revalidateAction")
                variant: "primary"
                visible: root.app ? (root.selectedStatus() === "failed"
                                            && root.app.canRevalidate) : false
                onClicked: if (root.app) root.app.revalidate()
            }
            AppButton {
                objectName: "runRetryButton"
                text: root.tr("retryNewRequest")
                variant: "ghost"
                visible: root.app ? (root.selectedStatus() === "failed"
                                            || root.selectedStatus() === "cancelled") : false
                onClicked: if (root.app) root.app.retry()
            }
        }
        Text {
            objectName: "runUnverifiedNote"
            Layout.fillWidth: true
            visible: root.app && root.app.sourceUnverified
            text: root.tr("revalidateUnverifiedSource")
            color: Theme.warning
            font.family: Theme.fontUi
            font.pixelSize: Theme.fsLabel
            wrapMode: Text.Wrap
        }

        // ----- compact job list (left/top); selecting a job shows its detail below -----
        Rectangle {
            objectName: "jobsPanel"
            visible: root.app && root.app.jobs.length > 0
            Layout.fillWidth: true
            Layout.preferredHeight: jobsList.height + Theme.s2 * 2
            color: Theme.surfaceAlt
            radius: Theme.rMd
            border.width: 1
            border.color: Theme.border
            clip: true

            ListView {
                id: jobsList
                objectName: "jobsList"
                x: Theme.s2
                y: Theme.s2
                width: parent.width - Theme.s4
                height: 90
                orientation: ListView.Horizontal
                spacing: Theme.s2
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.horizontal: ScrollBar { policy: ScrollBar.AsNeeded }
                model: root.app ? root.app.jobs : []

                delegate: ItemDelegate {
                    id: jobCard
                    objectName: "jobCard_" + modelData.id
                    required property var modelData
                    required property int index
                    width: 228
                    height: 82
                    padding: 0
                    hoverEnabled: true
                    Accessible.name: root.tr("jobSelectAccessible", {
                        title: modelData.title || ""
                    }) + " · " + (modelData.stepText || "")
                    background: Rectangle {
                        radius: Theme.rMd
                        color: jobCard.modelData.selected ? Theme.surface : Theme.surfaceAlt
                        border.width: jobCard.modelData.selected || jobCard.hovered ? 2 : 1
                        border.color: jobCard.modelData.selected || jobCard.hovered
                                      ? Theme.accent : Theme.border
                    }
                    contentItem: Item {
                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: Theme.s2
                            spacing: Theme.s1
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s2
                                Rectangle {
                                    objectName: "jobTone_" + jobCard.modelData.id
                                    implicitWidth: 10
                                    implicitHeight: 10
                                    Layout.preferredWidth: 10
                                    Layout.preferredHeight: 10
                                    radius: 5
                                    color: Theme.stateTone(jobCard.modelData.toneState)
                                    Accessible.ignored: true
                                }
                                Text {
                                    objectName: "jobTitle_" + jobCard.modelData.id
                                    Layout.fillWidth: true
                                    text: jobCard.modelData.title || ""
                                    color: Theme.textColor
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fsLabel
                                    font.bold: true
                                    elide: Text.ElideRight
                                }
                                IconButton {
                                    objectName: "jobCancel_" + jobCard.modelData.id
                                    visible: jobCard.modelData.active && !jobCard.modelData.cancelling
                                    glyph: "x"
                                    tint: Theme.textMuted
                                    implicitWidth: 22
                                    implicitHeight: 22
                                    Layout.preferredWidth: 22
                                    Layout.preferredHeight: 22
                                    Accessible.name: root.tr("cancelJobAccessible", {
                                        title: jobCard.modelData.title || ""
                                    })
                                    onClicked: if (root.app) root.app.cancelJob(jobCard.modelData.id)
                                }
                            }
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: Theme.s2
                                Text {
                                    objectName: "jobStep_" + jobCard.modelData.id
                                    Layout.fillWidth: true
                                    text: jobCard.modelData.stepText || ""
                                    color: jobCard.modelData.status === "failed"
                                           ? Theme.danger : Theme.textMuted
                                    font.family: Theme.fontUi
                                    font.pixelSize: Theme.fsLabel
                                    elide: Text.ElideRight
                                }
                                Text {
                                    objectName: "jobElapsed_" + jobCard.modelData.id
                                    text: root.elapsedText(jobCard.modelData)
                                    color: Theme.textMuted
                                    font.family: Theme.fontMono
                                    font.pixelSize: Theme.fsLabel
                                }
                            }
                        }
                    }
                    onClicked: if (root.app) root.app.selectJob(jobCard.modelData.id)
                }
            }
        }

        // ----- all-finished summary for a multi-lesson batch -----
        Rectangle {
            objectName: "batchSummary"
            visible: root.app && root.app.allJobsFinished && root.app.jobs.length > 1
                     && !root.app.busy
            Layout.fillWidth: true
            implicitHeight: summaryColumn.implicitHeight + Theme.s3 * 2
            color: Theme.surfaceAlt
            radius: Theme.rMd
            border.width: 1
            border.color: Theme.border
            ColumnLayout {
                id: summaryColumn
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: Theme.s3
                spacing: Theme.s1
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    Text {
                        objectName: "batchSummaryTitle"
                        text: root.tr("batchSummaryTitle", { total: root.app ? root.app.jobs.length : 0 })
                        color: Theme.textColor
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsBody
                        font.bold: true
                        Layout.fillWidth: true
                    }
                    Text {
                        objectName: "batchSummaryCounts"
                        text: {
                            if (!root.app)
                                return ""
                            let done = 0, failed = 0, cancelled = 0
                            for (const job of root.app.jobs) {
                                if (job.status === "done") done += 1
                                else if (job.status === "failed") failed += 1
                                else if (job.status === "cancelled") cancelled += 1
                            }
                            return root.tr("batchSummaryCounts", {
                                done: done, failed: failed, cancelled: cancelled
                            })
                        }
                        color: Theme.textMuted
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                    }
                }
                Text {
                    Layout.fillWidth: true
                    text: root.tr("batchSummaryHint")
                    color: Theme.textMuted
                    font.family: Theme.fontUi
                    font.pixelSize: Theme.fsLabel
                    wrapMode: Text.Wrap
                }
                Repeater {
                    model: root.app ? root.app.jobs : []
                    delegate: RowLayout {
                        id: summaryRow
                        objectName: "summaryRow_" + modelData.id
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        Rectangle {
                            implicitWidth: 8
                            implicitHeight: 8
                            Layout.preferredWidth: 8
                            Layout.preferredHeight: 8
                            radius: 4
                            color: Theme.stateTone(summaryRow.modelData.toneState)
                        }
                        Text {
                            Layout.fillWidth: true
                            text: summaryRow.modelData.title || ""
                            color: Theme.textColor
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            elide: Text.ElideRight
                        }
                        Text {
                            visible: summaryRow.modelData.plainValidationError.length > 0
                            Layout.maximumWidth: 220
                            text: summaryRow.modelData.plainValidationError || ""
                            color: Theme.danger
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            elide: Text.ElideRight
                        }
                        AppButton {
                            objectName: "summaryOpenPdf_" + summaryRow.modelData.id
                            visible: summaryRow.modelData.status === "done"
                                     && String(summaryRow.modelData.pdfPath).length > 0
                            implicitHeight: 28
                            font.pixelSize: Theme.fsLabel
                            text: root.tr("batchOpenPdf")
                            Accessible.name: root.tr("batchOpenPdfAccessible", {
                                title: summaryRow.modelData.title || ""
                            })
                            onClicked: if (root.app) root.app.openJobPdf(summaryRow.modelData.id)
                        }
                        AppButton {
                            objectName: "summaryRevalidate_" + summaryRow.modelData.id
                            visible: summaryRow.modelData.status === "failed"
                                     && summaryRow.modelData.canRevalidate
                            variant: "primary"
                            implicitHeight: 28
                            font.pixelSize: Theme.fsLabel
                            text: root.tr("batchRevalidate")
                            onClicked: if (root.app) root.app.revalidateJob(summaryRow.modelData.id)
                        }
                        AppButton {
                            objectName: "summaryRetry_" + summaryRow.modelData.id
                            visible: summaryRow.modelData.status === "failed"
                                     || summaryRow.modelData.status === "cancelled"
                            variant: "ghost"
                            implicitHeight: 28
                            font.pixelSize: Theme.fsLabel
                            text: root.tr("batchRetry")
                            onClicked: if (root.app) root.app.retryJob(summaryRow.modelData.id)
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Theme.s3

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: Theme.s3

                RowLayout {
                    objectName: "runDetailFailedActions"
                    Layout.fillWidth: true
                    spacing: Theme.s2
                    visible: root.batchMode() && (root.selectedStatus() === "failed"
                                                  || root.selectedStatus() === "cancelled")
                    Text {
                        objectName: "runDetailErrorText"
                        Layout.fillWidth: true
                        Layout.minimumWidth: 120
                        visible: root.app && root.app.plainValidationError.length > 0
                        text: root.app ? root.app.plainValidationError : ""
                        color: Theme.danger
                        font.family: Theme.fontUi
                        font.pixelSize: Theme.fsLabel
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }
                    AppButton {
                        objectName: "runDetailRevalidateButton"
                        text: root.tr("revalidateAction")
                        variant: "primary"
                        implicitHeight: 30
                        font.pixelSize: Theme.fsLabel
                        visible: root.app && root.selectedStatus() === "failed"
                                 && root.app.canRevalidate
                        onClicked: if (root.app) root.app.revalidate()
                    }
                    AppButton {
                        objectName: "runDetailRetryButton"
                        text: root.tr("retryNewRequest")
                        variant: "ghost"
                        implicitHeight: 30
                        font.pixelSize: Theme.fsLabel
                        visible: root.app && (root.selectedStatus() === "failed"
                                              || root.selectedStatus() === "cancelled")
                        onClicked: if (root.app) root.app.retry()
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 150
                    color: Theme.surfaceAlt
                    radius: Theme.rMd
                    border.width: 1
                    border.color: Theme.border
                    clip: true

                    Flickable {
                        anchors.fill: parent
                        anchors.margins: Theme.s3
                        clip: true
                        contentWidth: width
                        contentHeight: timeline.implicitHeight
                        boundsBehavior: Flickable.StopAtBounds
                        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                        ColumnLayout {
                            id: timeline
                            width: parent.width
                            spacing: 0
                            objectName: "runTimeline"
                            Accessible.name: root.tr("runTimelineAccessible")

                            Repeater {
                                model: root.app ? root.app.steps : []
                                delegate: Item {
                                    id: stepRow
                                    required property var modelData
                                    required property int index
                                    objectName: "runStep_" + stepRow.modelData.id
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 78

                                    Rectangle {
                                        visible: stepRow.index < (root.app ? root.app.steps.length - 1 : false)
                                        x: Theme.s3 + 11
                                        y: 46
                                        width: 2
                                        height: stepRow.height - 24
                                        color: Theme.border
                                        z: 0
                                    }

                                    Rectangle {
                                        anchors.fill: parent
                                        anchors.leftMargin: -Theme.s2
                                        anchors.rightMargin: -Theme.s2
                                        radius: Theme.rMd
                                        color: stepRow.modelData.status === "running" ? Theme.surface
                                             : "transparent"
                                        border.width: stepRow.modelData.status === "running" ? 1 : 0
                                        border.color: Theme.border
                                    }

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: Theme.s3
                                        anchors.rightMargin: Theme.s3
                                        spacing: Theme.s3

                                        StepIcon {
                                            Layout.alignment: Qt.AlignVCenter
                                            status: stepRow.modelData.status
                                        }

                                        ColumnLayout {
                                            Layout.fillWidth: true
                                            Layout.alignment: Qt.AlignVCenter
                                            spacing: 2
                                            Text {
                                                text: stepRow.modelData.label
                                                color: Theme.textColor
                                                font.family: Theme.fontUi
                                                font.pixelSize: Theme.fsBody
                                                font.bold: stepRow.modelData.status === "running"
                                                           || stepRow.modelData.status === "failed"
                                                           || stepRow.modelData.status === "cancelled"
                                                elide: Text.ElideRight
                                                Layout.fillWidth: true
                                            }
                                            Text {
                                                id: stepDetail
                                                objectName: "runStepDetail_" + stepRow.modelData.id
                                                text: stepRow.modelData.detail.length > 0
                                                      ? stepRow.modelData.detail
                                                      : root.tr("stepStatusPending")
                                                color: stepRow.modelData.status === "failed"
                                                       || stepRow.modelData.status === "cancelled"
                                                       ? Theme.danger : Theme.textMuted
                                                font.family: Theme.fontUi
                                                font.pixelSize: Theme.fsLabel
                                                wrapMode: Text.WordWrap
                                                maximumLineCount: 2
                                                elide: Text.ElideRight
                                                Layout.fillWidth: true
                                                HoverHandler { id: detailHover }
                                            }
                                            ToolTip {
                                                visible: detailHover.hovered
                                                        && stepRow.modelData.detail.length > 0
                                                delay: 350
                                                text: stepRow.modelData.detail.length > 0
                                                      ? stepRow.modelData.detail : stepDetail.text
                                            }
                                        }

                                        Text {
                                            objectName: "runStepDuration_" + stepRow.modelData.id
                                            text: stepRow.modelData.duration
                                            color: Theme.textMuted
                                            font.family: Theme.fontMono
                                            font.pixelSize: Theme.fsLabel
                                            visible: text.length > 0
                                            Layout.alignment: Qt.AlignVCenter
                                        }
                                    }

                                    Accessible.name: stepRow.modelData.label + " · "
                                                     + root.statusLabel(stepRow.modelData.status)
                                                     + (stepRow.modelData.detail.length > 0
                                                        ? " · " + stepRow.modelData.detail : "")
                                }
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: logColumn.implicitHeight + Theme.s3 * 2
                    visible: !(root.app && root.app.allJobsFinished && root.app.jobs.length > 1
                               && !root.app.busy)
                    color: Theme.surfaceAlt
                    radius: Theme.rMd
                    border.width: 1
                    border.color: Theme.border

                    ColumnLayout {
                        id: logColumn
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.margins: Theme.s3
                        spacing: Theme.s1

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: Theme.s1
                            IconButton {
                                objectName: "eventLogToggle"
                                implicitWidth: 26
                                implicitHeight: 26
                                Layout.preferredWidth: 26
                                Layout.preferredHeight: 26
                                glyph: root.logOpen ? "chevronDown" : "chevronRight"
                                text: root.logOpen ? root.tr("eventLogHide") : root.tr("eventLogShow")
                                onClicked: root.logOpen = !root.logOpen
                            }
                            Text {
                                Layout.fillWidth: true
                                text: root.tr("eventLogTitle")
                                color: Theme.textMuted
                                font.family: Theme.fontUi
                                font.pixelSize: Theme.fsLabel
                                font.capitalization: Font.AllUppercase
                                elide: Text.ElideRight
                            }
                        }

                        Rectangle {
                            visible: root.logOpen
                            Layout.fillWidth: true
                            Layout.preferredHeight: Math.min(132, Math.max(36, eventLogText.implicitHeight + Theme.s2))
                            color: Theme.surfaceSunken
                            radius: Theme.rSm
                            clip: true

                            Flickable {
                                anchors.fill: parent
                                anchors.margins: Theme.s2
                                clip: true
                                contentWidth: width
                                contentHeight: Math.max(height, eventLogText.implicitHeight)
                                boundsBehavior: Flickable.StopAtBounds
                                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                                Text {
                                    id: eventLogText
                                    objectName: "eventLogText"
                                    width: parent.width
                                    text: root.app && root.app.eventLog.length > 0
                                          ? root.app.eventLog.join("\n")
                                          : root.tr("eventLogEmpty")
                                    color: Theme.textColor
                                    font.family: Theme.fontMono
                                    font.pixelSize: Theme.fsLabel
                                    wrapMode: Text.WrapAnywhere
                                }
                            }
                        }
                    }
                }
            }

            // ----- master prompt section on the right -----
            Rectangle {
                objectName: "runPromptPanel"
                Layout.fillHeight: true
                Layout.preferredWidth: Math.min(460, Math.max(250, root.width * 0.38))
                Layout.minimumWidth: 230
                Layout.maximumWidth: 480
                color: Theme.surfaceAlt
                radius: Theme.rMd
                border.width: 1
                border.color: Theme.border
                clip: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Theme.s3
                    spacing: Theme.s2

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Theme.s2
                        Text {
                            objectName: "runPromptHeaderText"
                            text: root.tr("promptHeader")
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            Layout.fillWidth: true
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                        }
                        Text {
                            text: root.app && root.app.prompt.length > 0
                                  ? root.tr("promptChars", { n: root.app.prompt.length })
                                  : (root.app && root.app.busy ? root.tr("promptWaitingStage1")
                                                               : root.tr("notAvailable"))
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                        }
                        AppButton {
                            text: root.tr("copy")
                            enabled: root.app && root.app.prompt.length > 0
                            onClicked: if (root.app) root.app.copyPrompt()
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        color: Theme.surfaceSunken
                        radius: Theme.rSm
                        border.width: runPromptArea.activeFocus ? 2 : 1
                        border.color: runPromptArea.activeFocus ? Theme.accent : Theme.border
                        clip: true

                        Flickable {
                            id: runPromptFlick
                            anchors.fill: parent
                            anchors.margins: Theme.s2
                            clip: true
                            contentWidth: width
                            contentHeight: Math.max(height, runPromptArea.paintedHeight)
                            boundsBehavior: Flickable.StopAtBounds
                            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                            TextEdit {
                                id: runPromptArea
                                objectName: "runPromptArea"
                                width: runPromptFlick.width
                                readOnly: true
                                activeFocusOnTab: true
                                selectByMouse: true
                                wrapMode: TextEdit.Wrap
                                text: root.app ? root.app.prompt : ""
                                color: Theme.textColor
                                selectionColor: Theme.accent
                                selectedTextColor: Theme.accentText
                                font.family: Theme.fontMono
                                font.pixelSize: Theme.fsMono
                            }
                        }

                        Text {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: Theme.s2
                            visible: !root.app || root.app.prompt.length === 0
                            text: root.app && root.app.busy ? root.tr("promptAppearsAfterStage1")
                                                       : root.tr("noPromptYet")
                            color: Theme.textMuted
                            font.family: Theme.fontUi
                            font.pixelSize: Theme.fsLabel
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }
        }
    }
}
