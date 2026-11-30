pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland

PanelWindow {
    id: root
    required property var desktop
    implicitWidth: 300
    implicitHeight: Math.max(55, card.implicitHeight + 20)
    anchors.right: true
    anchors.top: true
    margins { top: 16; right: 16 }
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "cerelac-rice-overlay"
    WlrLayershell.layer: WlrLayer.Overlay
    color: "transparent"

    Rectangle {
        anchors.fill: parent
        color: root.desktop.colors.surface
        radius: 11

        ColumnLayout {
            id: card
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 10
            Text {
                Layout.fillWidth: true
                visible: root.desktop.activeNotice !== null
                text: root.desktop.activeNotice?.summary ?? ""
                color: root.desktop.colors.foreground
                textFormat: Text.PlainText
                elide: Text.ElideRight
                font.pixelSize: 16
            }
            Text {
                visible: root.desktop.glyphLabel.length > 0
                text: root.desktop.glyphLabel
                color: root.desktop.colors.foreground
                font.family: "monospace"
                font.pixelSize: 13
                font.letterSpacing: 3
            }
            Grid {
                visible: root.desktop.glyphLabel.length > 0
                columns: 26
                spacing: 3
                Repeater {
                    model: 78
                    Rectangle {
                        required property int index
                        width: 7
                        height: 7
                        radius: 4
                        color: index % 26 < Math.round(root.desktop.glyphLevel * 26)
                            ? root.desktop.colors.accent : root.desktop.colors.muted
                        opacity: index % 26 < Math.round(root.desktop.glyphLevel * 26) ? 1 : 0.23
                        Behavior on opacity {
                            enabled: !root.desktop.prefs.reducedMotion
                            NumberAnimation { duration: 120 }
                        }
                    }
                }
            }
        }
    }
}
