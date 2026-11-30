//@ pragma Env QT_QUICK_CONTROLS_STYLE=Fusion
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import Quickshell.Services.Mpris
import Quickshell.Services.Notifications
import Quickshell.Services.Pipewire
import Quickshell.Services.UPower

ShellRoot {
    id: root
    readonly property string configHome: {
        const xdg = Quickshell.env("XDG_CONFIG_HOME") ?? "";
        return xdg.startsWith("/") ? xdg : Quickshell.env("HOME") + "/.config";
    }
    property var prefs: ({})
    readonly property var components: prefs.providers ?? {}
    readonly property var colors: prefs.palette ?? {
        background: "#121416", surface: "#1d2125", foreground: "#f3f5f5", muted: "#afb9bd", accent: "#9bd6cc"
    }
    readonly property var audio: Pipewire.defaultAudioSink?.audio ?? null
    readonly property var battery: UPower.displayDevice
    readonly property var player: Mpris.players.values.find(player => player.isPlaying) ?? Mpris.players.values[0] ?? null
    readonly property var notices: notificationLoader.item?.trackedNotifications?.values ?? []
    property string glyphLabel: ""
    property real glyphLevel: 0
    property bool armed: false
    property var activeNotice: null

    function glyph(label, value): void {
        if (components.glyph !== "nothing" || prefs.glyphEnabled === false)
            return;
        glyphLabel = label;
        glyphLevel = Math.min(1, Math.max(0, value));
        glyphTimer.restart();
    }
    function run(argv): void { Quickshell.execDetached(argv); }
    function tool(...args): void { run(["sh", Quickshell.shellDir + "/../../bin/cerelac-rice", ...args]); }
    function appById(id): var { return DesktopEntries.byId(id.replace(/\.desktop$/, "")) ?? DesktopEntries.byId(id); }
    function focusScreen(): var {
        const name = Hyprland.focusedMonitor?.name;
        return Quickshell.screens.find(screen => screen.name === name) ?? Quickshell.screens[0] ?? null;
    }
    function quick(): bool {
        if (!components.control && !components.notifications)
            return false;
        apps.visible = false;
        control.showAt(focusScreen());
        return true;
    }
    function launcher(): bool {
        if (!components.launcher)
            return false;
        control.visible = false;
        if (components.launcher === "rofi")
            tool("desktop", "rofi");
        else
            apps.showAt(focusScreen());
        return true;
    }

    FileView {
        id: settingsFile
        path: root.configHome + "/cerelac-rice/desktop.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: {
            try {
                root.prefs = JSON.parse(text());
            } catch (error) {
                console.warn("Invalid cerelac-rice desktop state:", error);
            }
        }
    }
    PwObjectTracker { objects: [Pipewire.defaultAudioSink, Pipewire.defaultAudioSource] }
    Connections {
        target: root.audio
        function onVolumeChanged(): void { if (root.armed) root.glyph("VOLUME", root.audio.volume); }
        function onMutedChanged(): void { if (root.armed) root.glyph(root.audio.muted ? "MUTED" : "VOLUME", root.audio.muted ? 0 : root.audio.volume); }
    }
    Connections {
        target: root.battery
        function onStateChanged(): void {
            if (root.armed && root.battery.isPresent && root.battery.state === UPowerDeviceState.Charging)
                root.glyph("CHARGING", root.battery.percentage);
        }
    }
    Timer { interval: 1200; running: true; onTriggered: root.armed = true }
    Timer { id: glyphTimer; interval: 2200; onTriggered: root.glyphLabel = "" }
    Timer { id: popupTimer; interval: 4500; onTriggered: root.activeNotice = null }

    Loader {
        id: notificationLoader
        active: Boolean(root.components.notifications)
        sourceComponent: NotificationServer {
            bodySupported: true
            actionsSupported: true
            keepOnReload: true
            onNotification: notification => {
                notification.tracked = true;
                const list = trackedNotifications.values;
                if (list.length > 60)
                    list[0].dismiss();
                if (!root.prefs.dnd) {
                    root.activeNotice = notification;
                    popupTimer.restart();
                    root.glyph("NOTIFICATION", 1);
                }
            }
        }
    }

    Variants {
        model: Quickshell.screens
        Scope {
            id: surface
            required property var modelData

            Loader {
                active: Boolean(root.components.bar)
                sourceComponent: DesktopBar {
                    screen: surface.modelData
                    desktop: root
                }
            }
            Loader {
                active: Boolean(root.components.dock)
                sourceComponent: DesktopDock {
                    screen: surface.modelData
                    desktop: root
                }
            }
            Loader {
                active: surface.modelData === root.focusScreen() && (root.glyphLabel.length > 0 || root.activeNotice !== null)
                sourceComponent: DesktopOverlay {
                    screen: surface.modelData
                    desktop: root
                }
            }
        }
    }

    ApplicationPanel { id: apps; desktop: root }
    QuickPanel { id: control; desktop: root }

    IpcHandler {
        target: "desktop"
        function ping(): bool { return Object.keys(root.components).length > 0 }
        function launcher(): bool { return root.launcher() }
        function quick(): bool { return root.quick() }
        function notifications(): bool { return root.quick() }
        function brightness(level: real): void { root.glyph("BRIGHTNESS", level) }
    }
}
