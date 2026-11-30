pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland

PanelWindow {
    id: root
    required property var desktop
    implicitWidth: Math.min(380, screen?.width ?? 380)
    implicitHeight: Math.min(570, screen?.height ?? 570)
    visible: false
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "cerelac-rice-controls"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: visible ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
    color: desktop.colors.surface

    function showAt(output): void {
        screen = output;
        visible = true;
        closeButton.forceActiveFocus();
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 10
        Keys.onEscapePressed: root.visible = false

        RowLayout {
            Label { Layout.fillWidth: true; text: "Quick settings"; color: root.desktop.colors.foreground; font.pixelSize: 23 }
            DesktopButton { colors: root.desktop.colors; id: closeButton; text: "Close"; onClicked: root.visible = false }
        }

        RowLayout {
            visible: Boolean(root.desktop.components.control)
            Slider {
                Layout.fillWidth: true
                enabled: root.desktop.audio !== null
                value: root.desktop.audio?.volume ?? 0
                onMoved: if (root.desktop.audio) root.desktop.audio.volume = value
                ToolTip.visible: hovered
                ToolTip.text: "Playback volume"
            }
            DesktopButton {
                colors: root.desktop.colors
                text: root.desktop.audio?.muted ? "Unmute" : "Mute"
                enabled: root.desktop.audio !== null
                onClicked: root.desktop.audio.muted = !root.desktop.audio.muted
            }
        }

        RowLayout {
            visible: Boolean(root.desktop.components.control)
            DesktopButton { colors: root.desktop.colors; text: "Brightness −"; onClicked: root.desktop.tool("desktop", "bright-down") }
            DesktopButton { colors: root.desktop.colors; text: "Brightness +"; onClicked: root.desktop.tool("desktop", "bright-up") }
            DesktopButton { colors: root.desktop.colors; text: "Settings"; onClicked: root.desktop.tool("settings") }
        }

        RowLayout {
            visible: root.desktop.player !== null
            Label {
                Layout.fillWidth: true
                color: root.desktop.colors.foreground
                text: root.desktop.player?.trackTitle ?? ""
                elide: Text.ElideRight
            }
            DesktopButton {
                colors: root.desktop.colors
                text: root.desktop.player?.isPlaying ? "Pause" : "Play"
                enabled: root.desktop.player?.canTogglePlaying ?? false
                onClicked: root.desktop.player?.togglePlaying()
            }
        }

        Label {
            visible: Boolean(root.desktop.components.notifications)
            text: root.desktop.prefs.dnd ? "Notifications · Do not disturb" : "Notifications"
            color: root.desktop.colors.foreground
            font.pixelSize: 18
        }

        ListView {
            id: notices
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: root.visible ? root.desktop.notices.slice().reverse() : []
            clip: true
            ScrollBar.vertical: ScrollBar {}
            delegate: RowLayout {
                required property var modelData
                width: notices.width
                Label {
                    Layout.fillWidth: true
                    color: root.desktop.colors.foreground
                    text: parent.modelData.summary
                    wrapMode: Text.WordWrap
                    textFormat: Text.PlainText
                }
                DesktopButton { colors: root.desktop.colors; text: "Dismiss"; onClicked: parent.modelData.dismiss() }
            }
        }
    }
}
