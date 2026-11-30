//@ pragma IconTheme Rice
// our own icon theme, not qtengine's: if it didn't load Qt looks only in hicolor, and kcalc and the like get empty circles (#11)
import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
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
import "welcome"

// glyph: a rice in the spirit of nothing os. Home on the wallpaper, bar, launcher, quick settings,
// Glyph bars along the edges instead of an OSD, the notification island, power menu, settings, deck (bottom dashboard), clipboard, charms (emoji and symbols), screenshots, vpn, wallpapers. The lock — a separate process (lock.qml).
// Switches from demonshot via `rice switch` / the Rice app — hypr binds are shared (shell:*), each shell takes its own
ShellRoot {
    id: shell

    readonly property var providers: Theme.externalPrefs.providers ?? ({})
    readonly property bool hasExternalConfig: Object.keys(Theme.externalPrefs).length > 0
    readonly property bool barEnabled: !hasExternalConfig || providers.bar === "nothing"
    readonly property bool notificationsEnabled: !hasExternalConfig || providers.notifications === "nothing"
    readonly property bool launcherEnabled: !hasExternalConfig || providers.launcher === "nothing"
    readonly property bool controlEnabled: !hasExternalConfig || providers.control === "nothing" || notificationsEnabled
    readonly property bool glyphEnabled: !hasExternalConfig || (providers.glyph === "nothing" && Theme.externalPrefs.glyphEnabled !== false)
    readonly property bool widgetsEnabled: !hasExternalConfig || providers.widgets === "nothing"

    Binding { target: Notes; property: "active"; value: shell.notificationsEnabled }
    Binding { target: Rules; property: "manageCompositor"; value: Theme.manageCompositor }

    // always built: the launcher and quick settings open instantly, the deck catches the bottom edge, the screenshot freezes the
    // screen at once, the vpn watches for sign-in pages in the background. The rest — Lazy: built when first opened, freed later
    Launcher { id: launcherPanel }
    Quick { id: quickPanel; onPowerRequested: powerLazy.get().open(); onSettingsRequested: Quickshell.execDetached(["sh", "-c", "exec \"${XDG_DATA_HOME:-$HOME/.local/share}/cerelac-rice/bin/cerelac-rice\" settings"]) }
    Agent {} // bluetooth and network ask for a code or password — a window (system/agent.py)
    Auth {} // polkit asks for your password (pkexec, firewall, battery, hostname) — above every panel
    Loader { id: glyphLoader; active: shell.glyphEnabled; sourceComponent: Glyph {} }
    Buds {}
    Loader { id: deckLoader; active: shell.widgetsEnabled; sourceComponent: Deck {} }
    Shot { id: shotPanel }
    Vpn { id: vpnPanel }
    LazyLoader { active: !shell.hasExternalConfig && !Theme.state.welcomed; Welcome {} }
    // nothing else on Hyprland mounts a plugged-in drive. udiskie skips internal disks, and -n reports through the usual notifications
    Process {
        running: Theme.manageCompositor && Theme.state.autoMount
        command: ["sh", "-c", "command -v udiskie >/dev/null || exit 0; pkill -x -u \"$(id -u)\" udiskie; exec udiskie -a -n -T"] // a restart can leave the last one running
    }
    Lazy { id: overviewLazy; component: Overview { onSettingsRequested: systemLazy.get().openAt("WORKSPACES") } } // Super+Tab: all workspaces and windows, drag a window onto a workspace
    Lazy { id: powerLazy; component: Power {} }
    Lazy { id: prefsLazy; component: Prefs { onWallRequested: wallsLazy.get().open(); onBackRequested: systemLazy.get().open() } }
    Lazy { id: systemLazy; component: System { onCustomizeRequested: { const p = prefsLazy.get(); p.open(); p.fromSystem = true; } } } // the quick settings gear: network, bluetooth, sound, display
    Lazy { id: calLazy; component: Cal {} }
    Lazy { id: clipLazy; component: Clip {} }
    Lazy { id: charmsLazy; component: Charms {} }
    Lazy { id: wallsLazy; component: Walls {} }
    Loader {
        active: shell.providers.dock === "nothing"
        source: "../DesktopDock.qml"
    }
    readonly property bool gaming: Game.on // a singleton only lives once something touches it
    // a panel opened from the bar keeps an auto-hidden bar out; keyboard ones (Super+A, Super+Space) don't. From Nebelung-cloud/glyph-rice#32
    property bool barMenuHeld: false
    readonly property bool anyMenu: launcherPanel.shown || quickPanel.open || !!powerLazy.item?.visible || !!calLazy.item?.open
    onAnyMenuChanged: if (!anyMenu) barMenuHeld = false
    Binding { target: Sys; property: "barMenu"; value: shell.barMenuHeld && shell.anyMenu }
    function togglePower() { const p = powerLazy.get(); p.visible ? p.close() : p.open(); }

    Variants {
        model: Quickshell.screens
        Scope {
            id: s
            required property var modelData
            Loader { active: shell.widgetsEnabled; sourceComponent: Back { screen: s.modelData } }
            Loader { active: shell.widgetsEnabled; sourceComponent: Home { screen: s.modelData } }
            Loader { active: shell.controlEnabled; sourceComponent: Hot { screen: s.modelData; onTriggered: quickPanel.peek() } }
            Loader {
                active: shell.barEnabled
                sourceComponent: Bar {
                    screen: s.modelData
                    onMarkClicked: { shell.barMenuHeld = true; if (shell.launcherEnabled) launcherPanel.toggle(); }
                    onTrayClicked: { shell.barMenuHeld = true; if (shell.controlEnabled) quickPanel.toggle(); }
                    onPowerClicked: { shell.barMenuHeld = true; shell.togglePower(); }
                    onClockClicked: { shell.barMenuHeld = true; calLazy.get().toggle(); }
                }
            }
        }
    }

    // hypr like demonshot's: its Rules (settings/Rules.qml, the same ~/.config/demonshot/rules.json) sets the monitor, input,
    // motion, night light and hypridle; on top Theme.apply — its own border colors, rounding and kitty. We call it on a theme change too
    Component.onCompleted: {
        hypr();
        Theme.apps(); // rice start puts the links back on term/ — the color has to return; waits for the login to settle
        Rules.night();
        Rules.idle();
    }
    // what lives in the hypr config. It reloads it by itself: any hypr file saved (the links are live — both git pull and a branch
    // switch), hyprctl reload — and it returns the variables.lua defaults: demonshot borders, monitor, input, animations. We lay
    // ours on again. hyprctl eval doesn't send configreloaded — no loop. Night light and hypridle are their own processes, reload doesn't touch them
    function hypr() {
        Rules.monitor();
        Rules.input();
        Rules.motion();
        Theme.apply();
        Theme.workspaces();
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
    Timer { id: paint; interval: 300; onTriggered: { Theme.apply(); Theme.apps(); } }
    // the wallpaper's tones (Theme.pick) — here, not in Theme: the lock loads it too, and the ready ones in glyph.json are enough
    // for it. Empty — the wallpaper copy didn't load (greys give 16 colors): the old tones stay. A new wallpaper starts on the first tone
    ColorQuantizer {
        source: Theme.url(Theme.wallSrc(Theme.state.wall))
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
    property bool interrupted: false
    Shortcut {
        name: "launcher"
        description: "launcher (tap Super)"
        onReleased: {
            if (!shell.interrupted && shell.launcherEnabled) launcherPanel.toggle();
            shell.interrupted = false;
        }
    }
    Shortcut { name: "launcherArm"; description: "Super pressed — reset the interrupt"; onPressed: shell.interrupted = false }
    Shortcut { name: "launcherInterrupt"; description: "Super+<key> — don't open the launcher"; onPressed: shell.interrupted = true }
    // Super+Space (the altar in demonshot) — deck, the bottom dashboard: the launcher is on a Super tap anyway
    Shortcut { name: "altar"; description: "deck: bottom dashboard"; onPressed: if (deckLoader.item) deckLoader.item.toggle() }
    Shortcut { name: "quick"; description: "quick settings"; onPressed: if (shell.controlEnabled) quickPanel.toggle() }
    Shortcut { name: "ward"; description: "quick settings"; onPressed: if (shell.controlEnabled) quickPanel.toggle() } // Super+N in demonshot — the same toggles
    // Super+I — system; the rice look (Prefs) — from there, «customize the rice»
    Shortcut { name: "settings"; description: "system: network, bluetooth, sound, display"; onPressed: systemLazy.get().toggle() }
    Shortcut { name: "power"; description: "power menu"; onPressed: shell.togglePower() }
    Shortcut { name: "shot"; description: "screenshot"; onPressed: shotPanel.open() }
    Shortcut { name: "rec"; description: "record or stop, as set in quick settings"; onPressed: Sys.toggleRec() }
    Shortcut { name: "recScreen"; description: "record the whole screen or stop"; onPressed: Sys.toggleRec(0) }
    Shortcut { name: "recRegion"; description: "record a region or stop"; onPressed: Sys.toggleRec(1) }
    Shortcut { name: "pact"; description: "vpn: clash verge"; onPressed: vpnPanel.toggle() }
    Shortcut { name: "clip"; description: "clipboard"; onPressed: clipLazy.get().toggle() }
    Shortcut { name: "charms"; description: "emoji, kaomoji, symbols"; onPressed: charmsLazy.get().toggle() }
    Shortcut { name: "wall"; description: "wallpapers"; onPressed: wallsLazy.get().toggle() }
    Shortcut { name: "overview"; description: "workspace overview"; onPressed: overviewLazy.get().toggle() }
    Shortcut { name: "game"; description: "game mode"; onPressed: Rules.store.game = !Rules.store.game }
    Shortcut { name: "lidClose"; description: "lid closed (System → idle)"; onPressed: Sys.lid(true) }
    Shortcut { name: "lidOpen"; description: "lid opened"; onPressed: Sys.lid(false) }

    component Shortcut: GlobalShortcut { appid: "shell" }

    IpcHandler {
        target: "desktop"
        function ping(): bool { return !shell.hasExternalConfig || Object.keys(shell.providers).length > 0 }
        function launcher(): bool { if (!shell.launcherEnabled) return false; launcherPanel.toggle(); return true; }
        function quick(): bool { if (!shell.controlEnabled) return false; quickPanel.toggle(); return true; }
        function notifications(): bool { if (!shell.notificationsEnabled && !shell.controlEnabled) return false; quickPanel.toggle(); return true; }
        function power(): bool { shell.togglePower(); return true; }
        function cal(): bool { calLazy.get().toggle(); return true; }
        function overview(): bool { overviewLazy.get().toggle(); return true; }
        function clip(): bool { clipLazy.get().toggle(); return true; }
        function charms(): bool { charmsLazy.get().toggle(); return true; }
        function wall(): bool { wallsLazy.get().toggle(); return true; }
        function shot(): void { shotPanel.open(); }
        function deck(): bool { if (deckLoader.item) { deckLoader.item.toggle(); return true; } return false; }
        function brightness(level: real): void { if (glyphLoader.item) glyphLoader.item.level("bri", level); }
    }
    IpcHandler {
        target: "launcher"
        function toggle(): void { launcherPanel.toggle() }
        function open(): void { launcherPanel.open() }
        function close(): void { launcherPanel.close() }
    }
    IpcHandler {
        target: "quick"
        function toggle(): void { quickPanel.toggle() }
        function open(): void { quickPanel.open = true }
        function close(): void { quickPanel.open = false }
        function peek(): void { quickPanel.peek() }
    }
    IpcHandler {
        target: "power"
        function toggle(): void { shell.togglePower() }
        function open(): void { powerLazy.get().open() }
        function close(): void { powerLazy.get().close() }
    }
    IpcHandler {
        target: "cal"
        function toggle(): void { calLazy.get().toggle() }
    }
}
