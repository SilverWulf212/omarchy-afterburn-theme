import QtQuick

Image {
    id: glow
    readonly property bool active: envelope.running
    property real strength: 1
    opacity: 0
    fillMode: Image.PreserveAspectCrop
    onSourceChanged: { envelope.stop(); opacity = 0 }

    // Rise from the current brightness. A burst builds to a soft ceiling
    // instead of flashing back to black at each press.
    function pulse() {
        if (status !== Image.Ready) return
        envelope.stop()
        attack.to = Math.min(1, 0.86 * strength, opacity + 0.43 * strength)
        envelope.start()
    }

    SequentialAnimation {
        id: envelope
        NumberAnimation { id: attack; target: glow; property: "opacity"; duration: 85; easing.type: Easing.OutQuad }
        PauseAnimation { duration: 75 }
        NumberAnimation { target: glow; property: "opacity"; to: 0; duration: 790; easing.type: Easing.OutCubic }
    }
}
