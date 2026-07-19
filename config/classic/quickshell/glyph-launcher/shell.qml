//@ pragma Env QT_LOGGING_RULES=qt.qpa.wayland.textinput.warning=false
//@ pragma IconTheme Rice
import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import "bar"
import "cal"
import "glyph"
import "prefs"
import "quick"
import "settings"

ShellRoot {
    id: shell

    property bool barEnabled: true

    Launcher {
        id: launcher
        onVisibleChanged: if (visible) { power.close(); quick.close(); cal.close(); prefs.close(); }
    }

    Quick {
        id: quick
        onOpenChanged: if (open) { launcher.close(); power.close(); cal.close(); prefs.close(); }
        onPowerRequested: power.open()
        onSettingsRequested: prefs.open()
        onPortalRequested: Quickshell.execDetached(["xdg-open", "http://neverssl.com"])
    }

    Power {
        id: power
        onOpening: { launcher.close(); quick.close(); cal.close(); prefs.close(); }
    }

    Prefs {
        id: prefs
        onShownChanged: if (shown) { launcher.close(); quick.close(); cal.close(); power.close(); }
    }

    Glyph {}

    Cal {
        id: cal
        onOpenChanged: if (open) { launcher.close(); quick.close(); power.close(); prefs.close(); }
    }

    Variants {
        model: Quickshell.screens
        Scope {
            id: s
            required property var modelData
            Hot { screen: s.modelData; onTriggered: quick.peek() }
            Bar {
                screen: s.modelData
                visible: shell.barEnabled && Theme.scr(s.modelData.name, "bar")
                onMarkClicked: launcher.toggle()
                onTrayClicked: quick.toggle()
                onPowerClicked: power.visible ? power.close() : power.open()
                onClockClicked: cal.toggle()
            }
        }
    }

    Component.onCompleted: {
        Rules.night();
        if (Rules.store.game || Rules.store.ultra || Rules.store.customWindows || Theme.state.paint || Theme.light) {
            Theme.apply();
        }
        if (!Rules.moving) Rules.motion();
    }

    Connections {
        target: Theme
        function onGreysChanged() { paint.restart(); }
    }
    Timer {
        id: paint
        interval: 200
        onTriggered: {
            if (Rules.store.game || Rules.store.ultra || Rules.store.customWindows || Theme.state.paint || Theme.light) {
                Theme.apply();
            }
        }
    }
    Connections {
        target: Rules.store
        function onUltraChanged() { Theme.apply(); }
        function onGameChanged() { Rules.motion(); Theme.apply(); }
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

    IpcHandler {
        target: "quick"
        function toggle() { quick.toggle(); }
        function open() { quick.pin(); quick.open = true; }
        function close() { quick.close(); }
        function peek() { quick.peek(); }
    }

    IpcHandler {
        target: "cal"
        function toggle() { cal.toggle(); }
        function open() { cal.open = true; }
        function close() { cal.open = false; }
    }

    IpcHandler {
        target: "prefs"
        function toggle() { prefs.toggle(); }
        function open() { prefs.open(); }
        function close() { prefs.close(); }
    }

    IpcHandler {
        target: "bar"
        function toggle() { shell.barEnabled = !shell.barEnabled; }
        function show() { shell.barEnabled = true; }
        function hide() { shell.barEnabled = false; }
        function toggleEdge() { Theme.state.barAt = Theme.state.barAt === "top" ? "left" : "top"; }
        function setEdge(edge: string) { if (edge === "left" || edge === "top") Theme.state.barAt = edge; }
    }
}
