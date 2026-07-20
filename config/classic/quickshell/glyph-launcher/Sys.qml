pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Bluetooth
import Quickshell.Hyprland
import Quickshell.Io
import Quickshell.Services.Pipewire
import Quickshell.Services.SystemTray
import Quickshell.Wayland
import qs.services
import qs.settings

Singleton {
    id: root

    property bool deckOpen: false
    property bool wallOpen: false

    // ---- Audio (PipeWire) ----
    readonly property var sink: Pipewire.defaultAudioSink
    readonly property var mic: Pipewire.defaultAudioSource
    PwObjectTracker { objects: [root.sink, root.mic] }
    readonly property real vol: sink?.audio?.volume ?? 0
    readonly property bool muted: sink?.audio?.muted ?? true
    readonly property bool micOn: !(mic?.audio?.muted ?? true)
    function setVol(v) {
        if (!sink?.audio) return;
        sink.audio.muted = false;
        sink.audio.volume = Math.max(0, Math.min(1, v));
    }
    PwNodeLinkTracker { id: micUse; node: root.mic }
    readonly property bool live: rec || micUse.linkGroups.length > 0

    // ---- Backlight ----
    readonly property real bri: Backlight.value
    readonly property bool hasBri: !!Backlight.dev
    function setBri(v) { Backlight.set(v); }
    Binding { target: Backlight; property: "steps"; value: Theme.state.briSteps }

    // ---- Keyboard Layout ----
    property string kbd: ""
    Process {
        running: true
        command: ["hyprctl", "devices", "-j"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const devs = JSON.parse(this.text).keyboards ?? [];
                    root.kbd = (devs.find(k => k.main) ?? devs[0])?.active_keymap ?? "";
                } catch (e) {}
            }
        }
    }
    Connections {
        target: Hyprland
        function onRawEvent(e) {
            if (e.name === "activelayout") root.kbd = e.data.slice(e.data.lastIndexOf(",") + 1);
        }
    }
    readonly property string layout: kbd.slice(0, 2).toLowerCase()

    // ---- Screen recording, Night light, Airplane mode ----
    property bool rec: false
    readonly property bool night: Rules.store.night
    property bool air: false
    Process {
        id: poll
        command: ["sh", "-c", "pgrep -f '^(gpu-screen-recorder|wf-recorder|wl-screenrec)' >/dev/null && echo rec; rfkill -rno SOFT | grep -qv '^blocked' || echo air"]
        stdout: StdioCollector {
            onStreamFinished: {
                root.rec = text.includes("rec");
                root.air = text.includes("air");
            }
        }
    }
    Timer { running: true; repeat: true; interval: 3000; triggeredOnStart: true; onTriggered: poll.running = true }

    function sh(c) { Quickshell.execDetached(["sh", "-c", c]); }
    readonly property var recFps: [30, 60, 120]
    function recArgs() {
        const st = Theme.state;
        const a = ["", "default_output", "default_input", "default_output|default_input"][st.recAudio];
        return `-f ${st.recFps} -q ${["medium", "high", "very_high", "ultra"][st.recQuality]} -cursor ${st.recCursor ? "yes" : "no"}` + (a ? ` -a "${a}"` : "");
    }
    function toggleRec() {
        const mon = Hyprland.focusedMonitor?.name ?? "screen";
        const area = Theme.state.recArea;
        const gsrW = area ? `-w region -region "$(slurp -f %wx%h+%x+%y)"` : `-w ${mon}`;
        const wfG = area ? `-g "$(slurp)"` : `-o ${mon}`;
        const wfA = Theme.state.recAudio > 0 ? "-a" : "";
        const cmd = `
            if pkill -INT -f '^(gpu-screen-recorder|wf-recorder|wl-screenrec)' 2>/dev/null; then
                exit 0
            fi
            OUT="$(xdg-user-dir VIDEOS 2>/dev/null || echo "$HOME/Videos")/rec-$(date +%F_%H-%M-%S).mp4"
            mkdir -p "$(dirname "$OUT")"
            if command -v gpu-screen-recorder >/dev/null 2>&1; then
                exec gpu-screen-recorder ${gsrW} ${recArgs()} -o "$OUT"
            elif command -v wf-recorder >/dev/null 2>&1; then
                exec wf-recorder ${wfG} ${wfA} -f "$OUT"
            elif command -v wl-screenrec >/dev/null 2>&1; then
                exec wl-screenrec ${wfG} -f "$OUT"
            else
                notify-send -a "glyph" "Screen Recorder" "Install gpu-screen-recorder or wf-recorder to record"
                exit 1
            fi
        `;
        sh(cmd);
        Qt.callLater(() => { poll.running = true; });
    }
    function toggleNight() { Rules.store.night = !night; Rules.night(); }
    function toggleAir() { Quickshell.execDetached(["rfkill", air ? "unblock" : "block", "all"]); air = !air; }
    function toggleBt() {
        const bt = Bluetooth.defaultAdapter;
        if (!bt) return;
        if (bt.enabled) { bt.enabled = false; return; }
        sh("rfkill unblock bluetooth 2>/dev/null || true");
        bt.enabled = true;
    }
    function toggleMic() { if (mic?.audio) mic.audio.muted = !mic.audio.muted; }

    // ---- Nothing / CMF Earbuds ANC & Battery ----
    readonly property var buds: Bluetooth.devices.values.find(d => d.connected && /^(nothing|cmf|ear)\b|^(buds|neckband) pro$/i.test(d.deviceName || d.name)) ?? null
    property var ear: null
    readonly property var earBat: ["bat", "l", "r", "case"].filter(k => ear?.[k] !== undefined)
    onBudsChanged: { ear = null; earNext = null; }
    Timer { interval: 2000; repeat: true; running: !!root.buds && !root.ear; onTriggered: root.earRun([]) }
    readonly property var ancModes: {
        const n = buds?.deviceName || buds?.name || "";
        if (/ear \(open\)$/i.test(n)) return [];
        if (/ear \(stick\)$/i.test(n)) return [[1, "off"], [4, "on"]];
        if (/^cmf buds( 2a| neo)?$/i.test(n)) return [[5, "off"], [7, "transp"], [4, "on"]];
        if (/ear \(1\)$/i.test(n)) return [[5, "off"], [7, "transp"], [3, "low"], [1, "high"]];
        if (/buds pro$/i.test(n)) return [[5, "off"], [7, "transp"], [3, "low"], [2, "mid"], [1, "high"]];
        return [[5, "off"], [7, "transp"], [3, "low"], [2, "mid"], [1, "high"], [4, "auto"]];
    }
    property var earNext: null
    function earRun(a) {
        if (!buds) return;
        const c = [Quickshell.shellPath("ear"), buds.address, ...a];
        if (earP.running) earNext = c;
        else { earP.command = c; earP.running = true; }
    }
    function setAnc(m) { ear = Object.assign({}, ear, { mode: m }); earRun(["mode", m]); }
    Process {
        id: earP
        stdout: StdioCollector {
            onStreamFinished: {
                if (earP.command[1] !== root.buds?.address) return;
                try { root.ear = JSON.parse(text); } catch (e) { root.ear = null; }
            }
        }
        onExited: {
            const next = root.earNext;
            root.earNext = null;
            if (next && next[1] === root.buds?.address) earP.exec(next);
        }
    }

    // ---- Bluetooth auto-reconnect after adapter toggle ----
    readonly property var btOn: Bluetooth.devices.values.filter(d => d.connected).map(d => d.address)
    property var btResume: []
    onBtOnChanged: btKeep.restart()
    Timer { id: btKeep; interval: 500; running: true; onTriggered: if (Bluetooth.defaultAdapter?.enabled && !btResumeT.running) root.btResume = root.btOn }
    Connections {
        target: Bluetooth.defaultAdapter
        function onEnabledChanged() { if (Bluetooth.defaultAdapter.enabled) btResumeT.restart(); else { btKeep.stop(); btResumeT.stop(); } }
    }
    Timer { id: btResumeT; interval: 1500; onTriggered: { for (const d of Bluetooth.devices.values) if (root.btResume.includes(d.address) && !d.connected) d.connect(); } }

    // ---- Caffeine (Wayland IdleInhibitor) ----
    property bool caffeine: false
    IdleInhibitor {
        enabled: root.caffeine
        window: PanelWindow {
            implicitWidth: 0
            implicitHeight: 0
            color: "transparent"
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.namespace: "glyph-caffeine"
            mask: Region {}
        }
    }

    // ---- VPN (clash-verge tray / nmcli / tailscale) ----
    readonly property var verge: SystemTray.items.values.find(i => i.title === "clash-verge" || i.id.includes("clash-verge")) ?? null
    QsMenuOpener { id: vmenu; menu: root.verge?.menu ?? null }
    readonly property var vpnItems: ["System Proxy", "TUN Mode"]
    function vpnItem(l) { return vmenu.children.values.find(e => e.text.startsWith(l)) ?? null; }
    readonly property bool vergeOn: vpnItems.some(l => vpnItem(l)?.checkState === Qt.Checked)
    property bool nmVpn: false
    readonly property bool vpn: verge ? vergeOn : nmVpn
    property var queue: []

    Process {
        id: vpnPoll
        command: ["sh", "-c", "nmcli -t -f TYPE,STATE con show --active 2>/dev/null | grep -qE '^(vpn|wireguard|tun):activated' && echo up || true"]
        stdout: StdioCollector { onStreamFinished: root.nmVpn = text.includes("up") }
    }
    Timer { running: !root.verge; repeat: true; interval: 5000; triggeredOnStart: true; onTriggered: vpnPoll.running = true }

    function toggleVpn() {
        if (verge) {
            queue = vpn ? vpnItems.filter(l => vpnItem(l)?.checkState === Qt.Checked) : vpnItems;
            presser.start();
            return;
        }
        sh(`
            if command -v clash-verge >/dev/null 2>&1; then
                exec clash-verge
            fi
            CON="$(nmcli -t -f NAME,TYPE con show 2>/dev/null | awk -F: '$2=="vpn"||$2=="wireguard"{print $1; exit}')"
            if [ -n "$CON" ]; then
                if nmcli -t -f NAME con show --active 2>/dev/null | grep -Fxq "$CON"; then
                    nmcli con down "$CON"
                else
                    nmcli con up "$CON"
                fi
            else
                notify-send -a "glyph" "VPN" "No clash-verge or NetworkManager VPN configured"
            fi
        `);
        Qt.callLater(() => { vpnPoll.running = true; });
    }
    Timer {
        id: presser
        interval: 350
        repeat: true
        triggeredOnStart: true
        onTriggered: {
            const [l, ...rest] = root.queue;
            root.queue = rest;
            if (l) root.vpnItem(l)?.triggered();
            if (!rest.length) stop();
        }
    }
}
