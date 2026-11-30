//@ pragma Env QT_LOGGING_RULES=qt.qpa.wayland.textinput.warning=false
import QtQuick
import Quickshell
import Quickshell.Io

// Launcher + Power only (used when Waybar + SwayNC handle the bar and notifications)
ShellRoot {
    id: shell

    Launcher {
        id: launcher
        onVisibleChanged: if (visible) power.close()
    }

    Power {
        id: power
        onOpening: launcher.close()
    }

    IpcHandler {
        target: "launcher"
        function toggle() { launcher.toggle(); }
        function open() { launcher.open(); }
        function close() { launcher.close(); }
        function openMode(m: int) { launcher.openMode(m); }
    }

    IpcHandler {
        target: "power"
        function toggle() { power.toggle(); }
        function open() { power.open(); }
        function close() { power.close(); }
    }
}
