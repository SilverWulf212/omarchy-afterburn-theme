import QtQuick
import QtTest
import "../../extras/typing"

TestCase {
    name: "Typing"
    when: windowShown
    width: 720
    height: 302

    Glow { id: glow; anchors.fill: parent }

    function test_strength() {
        glow.source = Qt.resolvedUrl("../../extras/typing/voltage.webp")
        tryCompare(glow, "status", Image.Ready)
        glow.strength = 0.55
        glow.pulse()
        tryVerify(() => glow.opacity > 0.21, 500)
        verify(glow.opacity < 0.25)
        glow.strength = 1.6
        glow.pulse()
        tryVerify(() => glow.opacity > 0.8, 500)
        glow.pulse()
        tryCompare(glow, "opacity", 1, 500)
        glow.source = ""
        glow.strength = 1
    }

    function test_burst() {
        for (const name of ["cyber", "ember", "horizon", "lite", "nozzle", "overdrive", "phantom", "redline", "voltage"]) {
            glow.source = Qt.resolvedUrl("../../extras/typing/" + name + ".webp")
            tryCompare(glow, "status", Image.Ready)
            compare(glow.opacity, 0)
            glow.pulse()
            tryVerify(() => glow.opacity > 0.4, 500)
            verify(glow.opacity <= 0.43)
        }
        glow.pulse()
        tryVerify(() => glow.opacity > 0.75, 500)
        verify(glow.opacity <= 0.86)
        tryCompare(glow, "active", false, 1500)
        compare(glow.opacity, 0)
        glow.source = ""
        glow.pulse()
        verify(!glow.active)
    }
}
