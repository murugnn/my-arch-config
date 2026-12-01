//@ pragma IconTheme Flat-Remix-Blue-Dark
import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import "welcome"
import "charms"
import "clip"
import "home"
import "launcher"
import "power"
import "prefs"
import "shot"
import "system"
import "wall"

ShellRoot {
    Variants {
        model: Quickshell.screens
        Scope {
            id: s
            required property var modelData
            Loader {
                active: !!Theme.state.wall
                sourceComponent: Back { screen: s.modelData }
            }
        }
    }
    Launcher { id: launcher }
    Lazy { id: clip; component: Clip {} }
    Lazy { id: charms; component: Charms {} }
    Lazy { id: keybinds; component: Welcome {} }
    function shortcutScreen() {
        return Quickshell.screens.find(screen => screen.name === Hyprland.focusedMonitor?.name) ?? Quickshell.screens[0];
    }

    IpcHandler {
        target: "keybinds"
        function toggle(): void { keybinds.get().toggle(shortcutScreen()); }
        function open(): void { keybinds.get().open(shortcutScreen()); }
        function close(): void { keybinds.item?.close(); }
        function count(): int { return keybinds.item?.entries.length ?? 0; }
    }
    Agent {}
    Auth {}
    Shot { id: shot }
    Lazy { id: power; component: Power {} }
    Lazy { id: walls; component: Walls {} }
    Lazy {
        id: prefs
        component: Prefs {
            onWallRequested: walls.get().open()
            onBackRequested: system.get().open()
        }
    }
    Lazy {
        id: system
        component: System {
            onKeybindsRequested: keybinds.get().open(shortcutScreen())
            onCustomizeRequested: {
                const panel = prefs.get();
                panel.open();
                panel.fromSystem = true;
            }
        }
    }

    IpcHandler {
        target: "clip"
        function toggle(): void { clip.get().toggle(); }
        function open(): void { clip.get().open(); }
        function close(): void { clip.item?.close(); }
    }
    IpcHandler {
        target: "charms"
        function toggle(): void { charms.get().toggle(); }
        function open(): void { charms.get().open(); }
        function close(): void { charms.item?.close(); }
    }
    IpcHandler {
        target: "launcher"
        function toggle(): void { launcher.toggle(); }
        function open(): void { launcher.open(); }
        function close(): void { launcher.close(); }
    }
    IpcHandler {
        target: "power"
        function toggle(): void {
            const panel = power.get();
            panel.visible ? panel.close() : panel.open();
        }
        function open(): void { power.get().open(); }
    }
    IpcHandler {
        target: "shot"
        function open(): void { shot.open(); }
        function openEdit(): void { shot.openEdit(); }
        function openSearch(): void { shot.openSearch(); }
        function screen(delay: int): void { shot.captureScreen(delay); }
        function active(): void { shot.captureActive(); }
        function close(): void { shot.close(); }
    }
    IpcHandler {
        target: "system"
        function toggle(): void { system.get().toggle(); }
        function open(): void { system.get().open(); }
        function openAt(name: string): void { system.get().openAt(name); }
        function notifications(): void { system.get().openAt("NOTIFICATIONS"); }
        function close(): void { system.get().close(); }
    }
    IpcHandler {
        target: "prefs"
        function toggle(): void { prefs.get().toggle(); }
        function open(): void { prefs.get().open(); }
        function close(): void { prefs.get().close(); }
    }
    IpcHandler {
        target: "walls"
        function toggle(): void { walls.get().toggle(); }
        function open(): void { walls.get().open(); }
        function close(): void { walls.get().close(); }
        function randomize(): void { walls.get().randomize(); }
    }
}
