import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Wayland
import qs
import qs.components
import qs.services

// The wallpaper and its decorations repaint independently of the home widgets.
PanelWindow {
    id: root

    anchors { left: true; right: true; top: true; bottom: true }
    exclusionMode: ExclusionMode.Ignore
    color: Theme.bg
    WlrLayershell.layer: WlrLayer.Background
    WlrLayershell.namespace: "glyph-back"

    readonly property bool home: (Hyprland.monitorFor(root.screen)?.activeWorkspace?.toplevels.values.length ?? 0) === 0
    property real phase: 0
    Timer { running: root.home && orb.visible && !Theme.state.lite; interval: 100; repeat: true; onTriggered: root.phase += 0.1 }

    Stage {
        id: stage
        Wall {
            id: wall
            anchors.fill: parent
            path: Theme.wallSrc(Theme.state.wall)
            originalPath: Theme.state.wall
            animate: !Sys.wallOpen && !Theme.state.lite
            beat: Theme.state.wallPulse && root.home ? Cava.bass : 0
        }
        DotGrid { anchors.fill: parent; overWallpaper: wall.hasImage }
        Orb {
            id: orb
            visible: Theme.state.orb
            x: stage.width - 720
            y: stage.height - 580
            phase: root.phase
        }
    }
}
