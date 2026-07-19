import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import Quickshell.Wayland
import qs
import qs.components

PanelWindow {
    id: root

    signal opening()

    property int sel: 2
    property real uptime: 0

    FileView {
        id: uptimeFile
        path: "/proc/uptime"
        blockAllReads: true
        printErrors: false
    }

    readonly property var items: [
        ["LOCK", () => Quickshell.execDetached([Quickshell.env("HOME") + "/.config/hypr/scripts/LockScreen.sh"])],
        ["SLEEP", () => Quickshell.execDetached(["systemctl", "suspend"])],
        ["SHUT DOWN", () => Quickshell.execDetached(["systemctl", "poweroff"])],
        ["REBOOT", () => Quickshell.execDetached(["systemctl", "reboot"])],
        ["LOG OUT", () => Quickshell.execDetached([Quickshell.env("HOME") + "/.config/hypr/scripts/Logout.sh"])]
    ]

    function sampleUptime() {
        uptimeFile.reload();
        uptime = parseFloat(uptimeFile.text()) || 0;
    }

    function open() {
        opening();
        sel = 2;
        sampleUptime();
        visible = true;
        stage.forceActiveFocus();
    }
    function close() { visible = false; }
    function toggle() { visible ? close() : open(); }
    function accept() {
        close();
        items[sel][1]();
    }

    onVisibleChanged: if (visible) stage.forceActiveFocus()

    visible: false
    anchors { left: true; right: true; top: true; bottom: true }
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: visible ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    WlrLayershell.namespace: "glyph-power"

    Rectangle {
        anchors.fill: parent
        color: Theme.fade(Theme.bg, 0.96)
        MouseArea { anchors.fill: parent; onClicked: root.close() }
    }

    Stage {
        id: stage
        focus: true
        Keys.onPressed: e => {
            if (e.key === Qt.Key_Up || e.key === Qt.Key_K) root.sel = (root.sel + 4) % 5;
            else if (e.key === Qt.Key_Down || e.key === Qt.Key_J || e.key === Qt.Key_Tab) root.sel = (root.sel + 1) % 5;
            else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) root.accept();
            else if (e.key === Qt.Key_Escape) root.close();
            else return;
            e.accepted = true;
        }

        Column {
            x: 240
            anchors.verticalCenter: parent.verticalCenter
            spacing: 26
            Repeater {
                model: root.items
                Row {
                    id: it
                    required property var modelData
                    required property int index
                    readonly property bool on: root.sel === index
                    spacing: 30
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: it.on
                        width: 30
                        height: 30
                        radius: 15
                        color: Theme.accent
                    }
                    Num {
                        text: it.modelData[0]
                        font.pixelSize: it.on ? 168 : 66
                        color: it.on ? Theme.fg : Theme.mute
                        Behavior on font.pixelSize {
                            NumberAnimation {
                                duration: Theme.t
                                easing.type: Easing.BezierSpline
                                easing.bezierCurve: Theme.glide
                            }
                        }
                        Behavior on color { ColorAnimation { duration: Theme.t } }
                    }
                    HoverHandler { onHoveredChanged: if (hovered) root.sel = it.index }
                    TapHandler { onTapped: { root.sel = it.index; root.accept(); } }
                }
            }
        }

        Item {
            x: stage.width - 200 - 460
            anchors.verticalCenter: parent.verticalCenter
            width: 460
            height: 460
            Ring { anchors.fill: parent; n: 60; dot: 10; f: root.uptime / (6 * 3600) }
            Column {
                anchors.centerIn: parent
                Lb { anchors.horizontalCenter: parent.horizontalCenter; text: "uptime" }
                Num {
                    anchors.horizontalCenter: parent.horizontalCenter
                    topPadding: lead + 10
                    bottomPadding: lead + 10
                    text: `${Math.floor(root.uptime / 3600)}:${String(Math.floor(root.uptime / 60) % 60).padStart(2, "0")}`
                    font.pixelSize: 110
                }
                Lb {
                    anchors.horizontalCenter: parent.horizontalCenter
                    readonly property int n: Hyprland.toplevels.values.length
                    text: `${n} window${n === 1 ? "" : "s"} open`
                }
            }
        }

        Row {
            x: 240
            anchors { bottom: parent.bottom; bottomMargin: 70 }
            spacing: 34
            Lb { text: "↑↓ select" }
            Lb { text: "↵ confirm" }
            Lb { text: "esc cancel" }
        }
    }
}
