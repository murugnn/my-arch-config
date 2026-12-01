//@ pragma IconTheme Flat-Remix-Blue-Dark
// our own icon theme, not qtengine's: if it didn't load Qt looks only in hicolor, and kcalc and the like get empty circles (#11)
import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import "welcome"
import qs.services
import "bar"
import "buds"
import "cal"
import "charms"
import "clip"
import "deck"
import "glyph"
import "home"
import "launcher"
import "overview"
import "power"
import "prefs"
import "quick"
import "settings"
import "shot"
import "system"
import "vpn"
import "wall"

// glyph: a rice in the spirit of nothing os. Home on the wallpaper, bar, launcher, quick settings,
// Glyph bars along the edges instead of an OSD, the notification island, power menu, settings, deck (bottom dashboard), clipboard, charms (emoji and symbols), screenshots, vpn, wallpapers. The lock — a separate process (lock.qml).
// Switches from demonshot via `rice switch` / the Rice app — hypr binds are shared (shell:*), each shell takes its own
ShellRoot {
    id: shell

    // always built: the launcher and quick settings open instantly, the deck catches the bottom edge, the screenshot freezes the
    // screen at once, the vpn watches for sign-in pages in the background. The rest — Lazy: built when first opened, freed later
    Launcher { id: launcher }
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
    Quick {
        id: quick
        onPowerRequested: power.get().open()
        onSettingsRequested: system.get().open()
        onNotificationSettingsRequested: system.get().openAt("NOTIFICATIONS")
    }
    Agent {} // bluetooth and network ask for a code or password — a window (system/agent.py)
    Auth {}
    Glyph {}
    Buds {}
    Deck { id: deck }
    Shot { id: shot }
    Vpn { id: vpn }
    // nothing else on Hyprland mounts a plugged-in drive. udiskie skips internal disks, and -n reports through the usual notifications
    Process {
        running: Theme.state.autoMount
        command: ["sh", "-c", "command -v udiskie >/dev/null || exit 0; pkill -x -u \"$(id -u)\" udiskie; exec udiskie -a -n -T"] // a restart can leave the last one running
    }
    Lazy { id: overview; component: Overview { onSettingsRequested: system.get().openAt("WORKSPACES") } } // Super+Tab: all workspaces and windows, drag a window onto a workspace
    Lazy { id: power; component: Power {} }
    Lazy { id: prefs; component: Prefs { onWallRequested: walls.get().open(); onBackRequested: system.get().open() } }
    Lazy { id: system; component: System { onKeybindsRequested: keybinds.get().open(shortcutScreen()); onCustomizeRequested: { const p = prefs.get(); p.open(); p.fromSystem = true; } } } // the quick settings gear: network, bluetooth, sound, display
    Lazy { id: cal; component: Cal {} }
    Lazy { id: clip; component: Clip {} }
    Lazy { id: charms; component: Charms {} }
    Lazy { id: walls; component: Walls {} }
    readonly property bool gaming: Game.on // a singleton only lives once something touches it
    // a panel opened from the bar keeps an auto-hidden bar out; keyboard ones (Super+A, Super+Space) don't. From Nebelung-cloud/glyph-rice#32
    property bool barMenuHeld: false
    readonly property bool anyMenu: launcher.shown || quick.open || !!power.item?.visible || !!cal.item?.open
    onAnyMenuChanged: if (!anyMenu) barMenuHeld = false
    Binding { target: Sys; property: "barMenu"; value: shell.barMenuHeld && shell.anyMenu }
    function togglePower() { const p = power.get(); p.visible ? p.close() : p.open(); }

    Variants {
        model: Quickshell.screens
        Scope {
            id: s
            required property var modelData
            Back { screen: s.modelData }
            Hot { screen: s.modelData; onTriggered: quick.peek() }
            Bar {
                enabledByShell: shell.barVisible
                screen: s.modelData
                onMarkClicked: { shell.barMenuHeld = true; launcher.toggle(); }
                onTrayClicked: { shell.barMenuHeld = true; quick.toggle(); }
                onPowerClicked: { shell.barMenuHeld = true; shell.togglePower(); }
                onClockClicked: { shell.barMenuHeld = true; cal.get().toggle(); }
                onCatClicked: keybinds.get().toggle(s.modelData)
            }
        }
    }

    // hypr like demonshot's: its Rules (settings/Rules.qml, the same ~/.config/demonshot/rules.json) sets the monitor, input,
    // motion, night light and hypridle; on top Theme.apply — its own border colors, rounding and kitty. We call it on a theme change too
    Component.onCompleted: {
        hypr();
        if (Rules.store.manageNight) Rules.night();
        if (Rules.store.manageIdle) Rules.idle();
    }
    // what lives in the hypr config. It reloads it by itself: any hypr file saved (the links are live — both git pull and a branch
    // switch), hyprctl reload — and it returns the variables.lua defaults: demonshot borders, monitor, input, animations. We lay
    // ours on again. hyprctl eval doesn't send configreloaded — no loop. Night light and hypridle are their own processes, reload doesn't touch them
    function hypr() {
        if (Rules.store.manageDisplay) Rules.monitor();
        if (Rules.store.manageInput) Rules.input();
        if (Rules.store.manageMotion) Rules.motion();
        Theme.apply();
        if (Theme.state.manageWorkspaceStyle) Theme.workspaces();
    }
    Connections {
        target: Hyprland
        function onRawEvent(e) {
            if (e.name === "configreloaded") shell.hypr();
            else if (/^monitor(added|removed)/.test(e.name)) Rules.reread(); // a screen came or went — System → display shows it
        }
    }
    // the palette changed — theme, wallpaper, color from the wallpaper: repaint hypr, kitty and the apps. callLater — one repaint per turn
    Connections {
        target: Theme
        function onGreysChanged() { paint.restart(); }
    }
    // the theme or color changed (style, a new wallpaper) — windows, kitty, gtk and qt. After 300 ms: a new wallpaper's tones
    // don't arrive at once, and gtk shouldn't be poked twice
    Timer { id: paint; interval: 300; onTriggered: Theme.apply() }
    // the wallpaper's tones (Theme.pick) — here, not in Theme: the lock loads it too, and the ready ones in glyph.json are enough
    // The original supplies colors even on first login, before any wallpaper cache exists.
    ColorQuantizer {
        source: Theme.url(Theme.state.wall)
        depth: 4
        rescaleSize: 64
        onColorsChanged: {
            if (!colors.length) return;
            const t = Theme.pick(colors);
            if (t.join() === Theme.state.tones.join()) return;
            Theme.state.tones = t;
            Theme.state.paintAt = 0;
        }
    }
    Connections {
        target: Theme.state
        function onRoundingChanged() { Theme.apply(); }
        function onWsCountChanged() { Theme.workspaces(); }
        function onWsWrapChanged() { Theme.workspaces(); }
        function onWsAnimChanged() { Theme.workspaces(); }
        function onWsBlurSpecialChanged() { Theme.workspaces(); }
        function onLiteChanged() { Theme.apply(); }
    }
    // ultra mode turns blur and shadows off/on over the settings — repaint the windows (Rules.setMode sets hertz and motion itself).
    // Game mode — the same plus animations
    Connections {
        target: Rules.store
        function onUltraChanged() { Theme.apply(); }
        function onGameChanged() { Rules.motion(); Theme.apply(); }
    }

    // tap Super — the launcher on release; any Super+<key> on the way sends an interrupt, and the launcher doesn't open
    property bool barVisible: true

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
        target: "quick"
        function toggle(): void { quick.toggle(); }
        function open(): void { quick.open = true; }
        function close(): void { quick.close(); }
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
    IpcHandler {
        target: "power"
        function toggle(): void { shell.togglePower(); }
        function open(): void { power.get().open(); }
    }
    IpcHandler {
        target: "cal"
        function toggle(): void { cal.get().toggle(); }
    }
    IpcHandler {
        target: "bar"
        function toggle(): void { shell.barVisible = !shell.barVisible; }
        function show(): void { shell.barVisible = true; }
        function hide(): void { shell.barVisible = false; }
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

    property bool interrupted: false
    Shortcut {
        name: "launcher"
        description: "launcher (tap Super)"
        onReleased: {
            if (!shell.interrupted) launcher.toggle();
            shell.interrupted = false;
        }
    }
    Shortcut { name: "launcherArm"; description: "Super pressed — reset the interrupt"; onPressed: shell.interrupted = false }
    Shortcut { name: "launcherInterrupt"; description: "Super+<key> — don't open the launcher"; onPressed: shell.interrupted = true }
    // Super+Space (the altar in demonshot) — deck, the bottom dashboard: the launcher is on a Super tap anyway
    Shortcut { name: "altar"; description: "deck: bottom dashboard"; onPressed: deck.toggle() }
    Shortcut { name: "quick"; description: "quick settings"; onPressed: quick.toggle() }
    Shortcut { name: "ward"; description: "quick settings"; onPressed: quick.toggle() } // Super+N in demonshot — the same toggles
    // Super+I — system; the rice look (Prefs) — from there, «customize the rice»
    Shortcut { name: "settings"; description: "system: network, bluetooth, sound, display"; onPressed: system.get().toggle() }
    Shortcut { name: "power"; description: "power menu"; onPressed: shell.togglePower() }
    Shortcut { name: "shot"; description: "screenshot"; onPressed: shot.open() }
    Shortcut { name: "rec"; description: "record or stop, as set in quick settings"; onPressed: Sys.toggleRec() }
    Shortcut { name: "recScreen"; description: "record the whole screen or stop"; onPressed: Sys.toggleRec(0) }
    Shortcut { name: "recRegion"; description: "record a region or stop"; onPressed: Sys.toggleRec(1) }
    Shortcut { name: "pact"; description: "vpn: clash verge"; onPressed: vpn.toggle() }
    Shortcut { name: "clip"; description: "clipboard"; onPressed: clip.get().toggle() }
    Shortcut { name: "charms"; description: "emoji, kaomoji, symbols"; onPressed: charms.get().toggle() }
    Shortcut { name: "wall"; description: "wallpapers"; onPressed: walls.get().toggle() }
    Shortcut { name: "overview"; description: "workspace overview"; onPressed: overview.get().toggle() }
    Shortcut { name: "game"; description: "game mode"; onPressed: Rules.store.game = !Rules.store.game }
    Shortcut { name: "lidClose"; description: "lid closed (System → idle)"; onPressed: Sys.lid(true) }
    Shortcut { name: "lidOpen"; description: "lid opened"; onPressed: Sys.lid(false) }

    component Shortcut: GlobalShortcut { appid: "shell" }
}
