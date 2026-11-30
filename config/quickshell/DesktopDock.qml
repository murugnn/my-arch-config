pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland

PanelWindow {
    id: root
    required property var desktop
    WlrLayershell.namespace: "cerelac-rice-dock"
    anchors.bottom: true
    margins.bottom: desktop.prefs.barEdge === "bottom" ? desktop.prefs.barSize + 7 : 7
    implicitHeight: 50
    implicitWidth: Math.max(50, row.implicitWidth + 14)
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    Rectangle {
        anchors.fill: parent
        color: root.desktop.colors.surface
        radius: 14
        RowLayout {
            id: row
            anchors.centerIn: parent
            Button { text: "⠿"; onClicked: root.desktop.launcher() }
            Repeater {
                model: (root.desktop.prefs.dockApps ?? []).map(id => root.desktop.appById(id)).filter(Boolean)
                delegate: Button {
                    required property var modelData
                    icon.source: Quickshell.iconPath(modelData.icon, "application-x-executable")
                    ToolTip.visible: hovered
                    ToolTip.text: modelData.name
                    onClicked: modelData.execute()
                }
            }
        }
    }
}
