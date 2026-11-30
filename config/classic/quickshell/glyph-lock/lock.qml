import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import Quickshell.Services.Pam
import Quickshell.Wayland

ShellRoot {
    id: shell
    settings.watchFiles: false

    QtObject {
        id: gate
        property string buffer: ""
        property bool fail: false
        property bool leaving: false
        property string note: ""
        readonly property bool busy: pam.active
        function submit() {
            if (!buffer || pam.active || leaving) return;
            note = "";
            fail = false;
            if (!pam.start()) {
                fail = true;
                note = "pam failed to start";
            }
        }
    }

    PamContext {
        id: pam
        config: "lock"
        configDirectory: Quickshell.shellPath("pam")
        onResponseRequiredChanged: if (responseRequired) respond(gate.buffer)
        onPamMessage: if (!responseRequired && message) gate.note = (gate.note + " " + message).trim()
        onError: err => {
            gate.buffer = "";
            gate.fail = true;
            if (!gate.note) gate.note = "pam error (" + err + ")";
        }
        onCompleted: res => {
            gate.buffer = "";
            if (res === PamResult.Success) {
                gate.leaving = true;
                unlockT.start();
            } else {
                gate.fail = true;
            }
        }
    }
    Timer { id: unlockT; interval: 460; onTriggered: lock.locked = false }

    property string layout: "en"
    property string hostname: ""
    function shortLayout(name) { return (name || "en").trim().slice(0, 2).toUpperCase(); }

    Process {
        running: true
        command: ["sh", "-c", "hyprctl devices -j | python3 -c 'import json,sys; d=json.load(sys.stdin); ks=d.get(\"keyboards\",[]); m=[k for k in ks if k.get(\"main\")] or ks; print((m[0].get(\"active_keymap\",\"en\") if m else \"en\"))'"]
        stdout: StdioCollector {
            onStreamFinished: if (text.trim()) shell.layout = shell.shortLayout(text)
        }
    }
    Process {
        running: true
        command: ["uname", "-n"]
        stdout: StdioCollector {
            onStreamFinished: shell.hostname = text.trim().toUpperCase()
        }
    }
    Connections {
        target: Hyprland
        function onRawEvent(e) {
            if (e.name === "activelayout") shell.layout = shell.shortLayout(e.data.split(",").pop());
        }
    }

    WlSessionLock {
        id: lock
        locked: true
        onSecureChanged: if (!secure) Qt.quit()

        LockSurface {
            auth: gate
            layout: shell.layout
            host: shell.hostname
        }
    }

    // Safety net: if compositor fails to grant ext-session-lock-v1 within 2.5s,
    // exit non-zero so GlyphLock.sh immediately falls back to hyprlock.
    Timer {
        interval: 2500
        running: !lock.secure
        onTriggered: Qt.exit(1)
    }
}
