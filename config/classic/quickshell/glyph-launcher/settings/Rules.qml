pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: root

    readonly property string dir: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state") + "/rice"
    readonly property alias store: adapter

    Component.onCompleted: file.waitForJob()

    FileView {
        id: file
        path: root.dir + "/glyph-rules.json"
        blockLoading: true
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onAdapterUpdated: Qt.callLater(file.writeAdapter)
        onLoadFailed: err => {
            if (err === FileViewError.FileNotFound) writeAdapter();
        }

        JsonAdapter {
            id: adapter
            property bool night: false
            property int warmth: 4300
            property int gapsIn: 4
            property int gapsOut: 6
            property int border: 1
            property bool blur: true
            property bool shadow: true
            property bool motion: true
            property bool ultra: false
            property bool game: false
            property int powerMode: 2 // 0=ultra, 1=saver, 2=balanced, 3=performance
            property bool customWindows: false
            property bool dnd: false
            property int noteTime: 6
            property int noteDeck: 5
        }
    }

    function hypr(lua) {
        Quickshell.execDetached(["hyprctl", "eval", lua]);
    }

    // Track focused monitor geometry/hz read-only for Prefs miniature preview
    property var mons: []
    readonly property var mon: mons[0] ?? {
        name: Quickshell.screens[0]?.name ?? "",
        w: Quickshell.screens[0]?.width ?? 1920,
        h: Quickshell.screens[0]?.height ?? 1080,
        hz: 60,
        rates: [60]
    }
    readonly property var rates: mon.rates?.length ? mon.rates : [60]
    readonly property real scale: 1

    Process {
        id: monProc
        running: true
        command: ["hyprctl", "monitors", "-j"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const all = JSON.parse(text);
                    root.mons = all.map(m => {
                        const rates = [...new Set((m.availableModes ?? []).map(s => /(\d+)x(\d+)@([\d.]+)/.exec(s))
                            .filter(r => r && +r[1] === m.width && +r[2] === m.height)
                            .map(r => Math.round(+r[3])))].sort((a, b) => a - b);
                        const hz = Math.round(m.refreshRate || 60);
                        return {
                            name: m.name,
                            w: m.width,
                            h: m.height,
                            hz: hz,
                            rates: rates.length ? rates : [hz]
                        };
                    });
                } catch (e) {}
            }
        }
    }

    function motion() {
        Quickshell.execDetached(["hyprctl", "keyword", "animations:enabled", moving ? "1" : "0"]);
    }

    function night() {
        const temp = store.warmth;
        const cmd = store.night
            ? `mkdir -p "$HOME/.cache" && echo on > "$HOME/.cache/.hyprsunset_state"; pkill -RTMIN+9 waybar 2>/dev/null || true; pkill -x hyprsunset; exec hyprsunset -t ${temp}`
            : `mkdir -p "$HOME/.cache" && echo off > "$HOME/.cache/.hyprsunset_state"; pkill -RTMIN+9 waybar 2>/dev/null || true; pkill -x hyprsunset`;
        Quickshell.execDetached(["sh", "-c", cmd]);
    }

    readonly property var modes: [
        { name: "ultra", short: "ULT", what: `power saver · ${rates[0]} hz · still` },
        { name: "saver", short: "ECO", what: "power saver" },
        { name: "balanced", short: "BAL", what: "balanced" },
        { name: "performance", short: "MAX", what: "performance" }
    ]
    readonly property int modeCount: 4
    readonly property int mode: store.ultra ? 0 : Math.max(1, Math.min(3, store.powerMode))

    function setMode(i) {
        i = Math.max(0, Math.min(modeCount - 1, i));
        const moving0 = moving;
        store.ultra = (i === 0);
        store.powerMode = (i === 0 ? 1 : i);
        const ppd = i <= 1 ? "power-saver" : i === 2 ? "balanced" : "performance";
        Quickshell.execDetached(["sh", "-c", `command -v powerprofilesctl >/dev/null && powerprofilesctl set ${ppd} || true`]);
        if (moving !== moving0) motion();
    }

    readonly property int hz: store.ultra ? rates[0] : (mon.hz || 60)
    readonly property bool moving: store.motion && !store.ultra && !store.game
    readonly property bool blurOn: store.blur && !store.ultra && !store.game
    readonly property bool shadowOn: store.shadow && !store.ultra && !store.game
}
