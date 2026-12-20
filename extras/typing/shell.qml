pragma ComponentBehavior: Bound
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import QtQuick

ShellRoot {
    id: root
    readonly property string pulseFile: Quickshell.env("XDG_RUNTIME_DIR") + "/afterburn-typing"
    readonly property string current: Quickshell.env("HOME") + "/.local/state/omarchy/current/"
    property string art: ""
    property real strength: 1
    FileView {
        path: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state")
              + "/afterburn/typing-strength"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: {
            const setting = text().trim()
            root.strength = setting === "soft" ? 0.55 : setting === "vivid" ? 1.6 : 1
        }
    }
    signal pulse()

    // Resolve only on wallpaper changes, never fork a command per key.
    Process {
        id: resolve
        command: [Quickshell.env("HOME") + "/.config/omarchy/themes/afterburn/extras/bin/afterburn", "--typing-art"]
        running: true
        stdout: StdioCollector {
            onStreamFinished: root.art = text.trim()
        }
    }
    Timer {
        id: refresh
        interval: 100
        onTriggered: {
            if (resolve.running) restart()
            else resolve.running = true
        }
    }
    Process {
        command: ["inotifywait", "-qm", "-e", "close_write,create,delete,moved_to,delete_self",
                  "--format", "%e:%w%f", root.pulseFile, root.current]
        running: true
        stdout: SplitParser {
            onRead: line => {
                if (line.startsWith("DELETE_SELF:")) { Qt.quit(); return }
                const data = line.slice(line.indexOf(":") + 1)
                if (data === root.pulseFile) root.pulse()
                else if (data === root.current + "background" || data === root.current + "theme.name") {
                    root.art = ""
                    refresh.restart()
                }
            }
        }
        onExited: Qt.quit()
    }

    Variants {
        model: Quickshell.screens
        PanelWindow {
            required property var modelData
            screen: modelData
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.namespace: "afterburn-typing"
            WlrLayershell.layer: WlrLayer.Bottom
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
            mask: Region {}
            color: "transparent"
            visible: glow.active

            Glow {
                id: glow
                anchors.fill: parent
                strength: root.strength
                source: root.art ? Qt.resolvedUrl(root.art + ".webp") : ""
                Connections {
                    target: root
                    function onPulse() { glow.pulse() }
                }
            }
        }
    }
}
