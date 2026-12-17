import QtQuick

// "Bit" the hippo engineer: decorative pixel-art mascot driven by the run
// lifecycle. Frame timing, dimensions, looping and state mapping come from
// mascot.json through the Controller; no durations are duplicated here.
Item {
    id: root
    objectName: "mascot"
    property var manifest: ({})
    property string assetBase: ""
    property string lifecycle: "Idle"
    property string step: ""
    property bool reducedMotion: false
    property int scaleFactor: 6
    // 5 minutes: long enough not to sleep while reading or reviewing a lesson,
    // short enough to settle after the user has actually walked away.
    property int idleTimeoutMs: 300000
    // Settle time after a one-shot done/cancelled animation before returning
    // to idle; UI behaviour, not sprite-sheet timing.
    property int returnToIdleDelay: 1000
    property string baseState: "idle"
    property string currentState: "idle"

    readonly property var stateDefs: manifest && manifest.states ? manifest.states : ({})
    readonly property int frameWidth: manifest && manifest.frameWidth ? manifest.frameWidth : 24
    readonly property int frameHeight: manifest && manifest.frameHeight ? manifest.frameHeight : 16
    readonly property var stateInfo: stateDefs[currentState] || ({})
    readonly property string spriteSource: stateInfo.source && assetBase.length ? assetBase + stateInfo.source : ""
    readonly property int spriteFrameCount: stateInfo.frameCount || 1
    readonly property int spriteFrameDuration: stateInfo.frameDuration || 1000
    readonly property bool spriteLoop: stateInfo.loop !== false

    implicitWidth: frameWidth * scaleFactor
    implicitHeight: frameHeight * scaleFactor
    width: implicitWidth
    height: implicitHeight

    Accessible.ignored: true

    function stateForLifecycle(name) {
        const all = stateDefs
        for (const key in all) {
            const info = all[key]
            if (info && !info.reserved && info.lifecycle === name)
                return key
        }
        return "idle"
    }

    function stateForStep(name) {
        if (!name)
            return ""
        const all = stateDefs
        for (const key in all) {
            const info = all[key]
            if (info && !info.reserved && info.step === name)
                return key
        }
        return ""
    }

    function restartSprite() {
        sprite.stop()
        sprite.currentFrame = 0
        if (root.reducedMotion || !root.spriteSource)
            return
        sprite.start()
    }

    function applyState(name) {
        currentState = name
        returnTimer.stop()
        idleTimer.stop()
        if (name === "idle") {
            idleTimer.restart()
        } else if (name === "done" || name === "cancelled") {
            const info = stateDefs[name] || ({})
            const playMs = root.reducedMotion ? 0
                : (info.frameCount || 0) * (info.frameDuration || 0)
            returnTimer.interval = playMs + root.returnToIdleDelay
            returnTimer.restart()
        }
        root.restartSprite()
    }

    function applyLifecycle() {
        var mapped = stateForStep(step) || stateForLifecycle(lifecycle)
        baseState = mapped
        returnTimer.stop()
        applyState(mapped)
    }

    function wake() {
        if (currentState === "resting") {
            applyState("idle")
        } else if (currentState === "idle") {
            idleTimer.restart()
        }
    }

    onLifecycleChanged: applyLifecycle()
    onStepChanged: applyLifecycle()
    onReducedMotionChanged: {
        if (reducedMotion) {
            sprite.stop()
            sprite.currentFrame = 0
        } else {
            restartSprite()
        }
    }
    onManifestChanged: Qt.callLater(root.restartSprite)
    onAssetBaseChanged: Qt.callLater(root.restartSprite)

    Component.onCompleted: applyLifecycle()

    Timer {
        id: idleTimer
        interval: root.idleTimeoutMs
        repeat: false
        onTriggered: {
            if (root.currentState === "idle")
                root.applyState("resting")
        }
    }

    Timer {
        id: returnTimer
        repeat: false
        onTriggered: {
            if (root.baseState === "done" || root.baseState === "cancelled") {
                root.baseState = "idle"
                root.applyState("idle")
            }
        }
    }

    AnimatedSprite {
        id: sprite
        objectName: "mascotSprite"
        anchors.centerIn: parent
        width: root.frameWidth * root.scaleFactor
        height: root.frameHeight * root.scaleFactor
        source: root.spriteSource
        frameCount: root.spriteFrameCount
        frameDuration: root.spriteFrameDuration
        frameWidth: root.frameWidth
        frameHeight: root.frameHeight
        loops: root.spriteLoop ? AnimatedSprite.Infinite : 1
        finishBehavior: root.spriteLoop ? AnimatedSprite.FinishAtInitialFrame
                                        : AnimatedSprite.FinishAtFinalFrame
        smooth: false
        interpolate: false
    }
}
