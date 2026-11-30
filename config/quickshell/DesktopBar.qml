pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Hyprland
import Quickshell.Wayland

PanelWindow {
    id: root
    required property var desktop
    readonly property string edge: desktop.prefs.barEdge ?? "left"
    readonly property bool vertical: edge === "left" || edge === "right"
    readonly property bool glyph: desktop.components.bar === "nothing"
    readonly property int size: desktop.prefs.barSize ?? 46

    WlrLayershell.namespace: "cerelac-rice-bar"
    anchors.top: vertical || edge === "top"
    anchors.bottom: vertical || edge === "bottom"
    anchors.left: !vertical || edge === "left"
    anchors.right: !vertical || edge === "right"
    implicitWidth: vertical ? size : 0
    implicitHeight: vertical ? 0 : size
    color: desktop.colors.background

    SystemClock { id: clock; precision: SystemClock.Minutes }

    Flow {
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.margins: 4
        width: root.vertical ? root.size - 8 : parent.width * 0.68
        height: root.vertical ? parent.height * 0.7 : root.size - 8
        flow: root.vertical ? Flow.TopToBottom : Flow.LeftToRight
        spacing: 3

        DesktopButton {
            colors: root.desktop.colors
            id: launcher
            width: root.size - 8
            height: width
            text: root.glyph ? "⠿" : "◈"
            ToolTip.visible: hovered
            ToolTip.text: "Applications"
            onClicked: root.desktop.launcher()
        }
        Repeater {
            model: Hyprland.workspaces.values.filter(workspace => workspace.monitor?.name === root.screen?.name && workspace.id > 0)
            delegate: DesktopButton {
                colors: root.desktop.colors
                required property var modelData
                width: root.size - 8
                height: width
                text: modelData.name
                highlighted: modelData.focused
                palette.highlight: root.desktop.colors.accent
                onClicked: modelData.activate()
            }
        }
    }

    Flow {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 4
        width: root.vertical ? root.size - 8 : Math.min(275, parent.width / 3)
        height: root.vertical ? childrenRect.height : root.size - 8
        spacing: 3
        layoutDirection: root.vertical ? Qt.LeftToRight : Qt.RightToLeft

        DesktopButton {
            colors: root.desktop.colors
            width: root.vertical ? root.size - 8 : 65
            height: root.size - 8
            text: Qt.formatDateTime(clock.date, root.vertical ? "HH\nmm" : "HH:mm")
            font.family: root.glyph ? "monospace" : "sans-serif"
            onClicked: root.desktop.quick()
        }
        DesktopButton {
            colors: root.desktop.colors
            visible: root.desktop.battery?.isPresent ?? false
            width: root.size - 8
            height: width
            text: Math.round((root.desktop.battery?.percentage ?? 0) * 100) + "%"
            onClicked: root.desktop.quick()
        }
        DesktopButton {
            colors: root.desktop.colors
            width: root.size - 8
            height: width
            text: root.desktop.notices.length ? String(root.desktop.notices.length) : "≡"
            ToolTip.visible: hovered
            ToolTip.text: "Quick settings"
            onClicked: root.desktop.quick()
        }
    }
}
