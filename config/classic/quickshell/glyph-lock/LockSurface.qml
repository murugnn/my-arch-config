import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs
import qs.components

WlSessionLockSurface {
    id: root

    required property var auth
    property string layout: "EN"
    property string host: ""

    color: Theme.bg

    // ---- Time & Blink ----
    property date now: new Date()
    property bool blink: true
    Timer {
        running: true
        repeat: true
        interval: 500
        onTriggered: {
            root.blink = !root.blink;
            root.now = new Date();
        }
    }

    // ---- SDDM 4-step ignition + exit animation ----
    property real knurl: 0
    property real test: 0
    property real face: 0
    property int step: 0

    SequentialAnimation {
        running: true
        PauseAnimation { duration: 150 }
        NumberAnimation { target: root; property: "knurl"; to: 1; duration: 600; easing.type: Easing.InOutSine }
        PropertyAction { target: root; property: "step"; value: 1 }
        NumberAnimation { target: root; property: "test"; to: 1; duration: 550; easing.type: Easing.OutCubic }
        PropertyAction { target: root; property: "step"; value: 2 }
        PauseAnimation { duration: 110 }
        NumberAnimation { target: root; property: "test"; to: 0; duration: 480; easing.type: Easing.InOutCubic }
        PropertyAction { target: root; property: "step"; value: 3 }
        NumberAnimation { target: root; property: "face"; to: 1; duration: 450; easing.type: Easing.OutQuart }
        PropertyAction { target: root; property: "step"; value: 4 }
    }

    property real leaveAlpha: root.auth.leaving ? 0 : 1
    Behavior on leaveAlpha {
        NumberAnimation {
            duration: 420
            easing.type: Easing.BezierSpline
            easing.bezierCurve: Theme.glide
        }
    }

    // ---- Tachometer physics ----
    readonly property int n: 32
    property bool flash: false
    property real wave: 0
    NumberAnimation on wave {
        running: root.auth.busy
        from: 0
        to: 1
        duration: 600
        loops: Animation.Infinite
    }

    readonly property real level: root.auth.leaving ? 1
        : root.auth.busy ? 0.94
        : Math.max(test, Math.min(root.auth.buffer.length / n, 1))
    property real needle: level
    Behavior on needle {
        enabled: root.step >= 3
        SpringAnimation { spring: 4; damping: 0.26; epsilon: 0.002 }
    }
    function deg(v) { return -84 + 168 * v; }

    SequentialAnimation {
        id: denied
        loops: 3
        PropertyAction { target: root; property: "flash"; value: true }
        PauseAnimation { duration: 110 }
        PropertyAction { target: root; property: "flash"; value: false }
        PauseAnimation { duration: 90 }
    }
    Connections {
        target: root.auth
        function onFailChanged() {
            if (root.auth.fail) {
                denied.restart();
                shake.restart();
            }
        }
    }

    // ---- System widgets from previous lockscreen ----
    property string weatherText: ""
    property string batteryText: ""
    property string uptimeText: ""
    property string songText: ""
    property bool capsOn: false
    property bool numOn: false

    readonly property string homeDir: Quickshell.env("HOME")
    readonly property string wallPath: homeDir + "/.config/hypr/wallpaper_effects/.wallpaper_current"

    FileView {
        id: weatherFile
        path: root.homeDir + "/.cache/.weather_cache"
        blockAllReads: true
        printErrors: false
    }
    FileView {
        id: uptimeFile
        path: "/proc/uptime"
        blockAllReads: true
        printErrors: false
    }
    Process {
        id: batteryProc
        command: ["bash", root.homeDir + "/.config/hypr/scripts/Battery.sh"]
        stdout: StdioCollector {
            onStreamFinished: root.batteryText = text.trim()
        }
    }
    Process {
        id: songProc
        command: ["bash", root.homeDir + "/.config/hypr/scripts/HyprlockSong.sh"]
        stdout: StdioCollector {
            onStreamFinished: root.songText = text.trim()
        }
    }
    Process {
        id: ledsProc
        command: ["sh", "-c", "c=$(cat /sys/class/leds/*::capslock/brightness 2>/dev/null | head -n1); n=$(cat /sys/class/leds/*::numlock/brightness 2>/dev/null | head -n1); printf '%s %s\\n' \"${c:-0}\" \"${n:-0}\""]
        stdout: StdioCollector {
            onStreamFinished: {
                const p = text.trim().split(/\s+/);
                root.capsOn = p[0] === "1";
                root.numOn = p[1] === "1";
            }
        }
    }

    function refreshSlow() {
        weatherFile.reload();
        root.weatherText = weatherFile.text().trim();
        uptimeFile.reload();
        const secs = Math.floor(parseFloat(uptimeFile.text()) || 0);
        const d = Math.floor(secs / 86400);
        const h = Math.floor((secs % 86400) / 3600);
        const m = Math.floor((secs % 3600) / 60);
        const parts = [];
        if (d > 0) parts.push(`${d} ${d === 1 ? "day" : "days"}`);
        if (h > 0) parts.push(`${h} ${h === 1 ? "hour" : "hours"}`);
        if (m > 0 || !parts.length) parts.push(`${m} ${m === 1 ? "minute" : "minutes"}`);
        root.uptimeText = "up " + parts.join(", ");
        if (!batteryProc.running) batteryProc.running = true;
    }

    Timer {
        interval: 10000
        repeat: true
        running: true
        triggeredOnStart: true
        onTriggered: root.refreshSlow()
    }
    Timer {
        interval: 2000
        repeat: true
        running: true
        triggeredOnStart: true
        onTriggered: if (!songProc.running) songProc.running = true
    }
    Timer {
        interval: 250
        repeat: true
        running: true
        triggeredOnStart: true
        onTriggered: if (!ledsProc.running) ledsProc.running = true
    }

    // ---- Polar helper ----
    component Polar: Rectangle {
        property real a
        property real r
        x: r * Math.sin(a * Math.PI / 180) - width / 2
        y: -r * Math.cos(a * Math.PI / 180) - height / 2
        rotation: a
    }

    component ArcText: Item {
        id: arc
        property string text
        property real r
        property real a
        property real px: 11
        property color color: Theme.grey
        readonly property string up: text.toUpperCase()
        FontMetrics { id: fm; font { family: Theme.mono; pixelSize: arc.px } }
        readonly property real adv: fm.advanceWidth("M") + px * 0.14
        Repeater {
            model: arc.up.split("")
            Text {
                required property string modelData
                required property int index
                readonly property real b: arc.a + (index + 0.5 - arc.up.length / 2) * arc.adv / arc.r * 180 / Math.PI
                x: arc.r * Math.sin(b * Math.PI / 180) - width / 2
                y: -arc.r * Math.cos(b * Math.PI / 180) - height / 2
                rotation: b
                text: modelData
                font { family: Theme.mono; pixelSize: arc.px }
                color: arc.color
            }
        }
    }

    readonly property real uiScale: root.screen ? Math.min(root.screen.width / 1920, root.screen.height / 1080) : Theme.s

    Item {
        id: stage
        width: parent.width / root.uiScale
        height: parent.height / root.uiScale
        scale: root.uiScale
        transformOrigin: Item.TopLeft
        focus: true
        opacity: root.leaveAlpha
        Component.onCompleted: stage.forceActiveFocus()

        MouseArea {
            anchors.fill: parent
            onClicked: stage.forceActiveFocus()
        }

        Keys.onPressed: e => {
            if (root.auth.leaving) return;
            if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) {
                root.auth.submit();
            } else if (e.key === Qt.Key_Escape) {
                root.auth.buffer = "";
                root.auth.fail = false;
            } else if (e.key === Qt.Key_Backspace) {
                if (e.modifiers & Qt.ControlModifier) root.auth.buffer = "";
                else root.auth.buffer = root.auth.buffer.slice(0, -1);
                root.auth.fail = false;
            } else if (e.key === Qt.Key_CapsLock || e.key === Qt.Key_NumLock) {
                if (!ledsProc.running) ledsProc.running = true;
                return;
            } else if (!(e.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)) && e.text && e.text.charCodeAt(0) >= 32) {
                root.auth.buffer += e.text;
                root.auth.fail = false;
            } else {
                return;
            }
            e.accepted = true;
        }

        // Blurred dimmed wallpaper backdrop + subtle dot matrix
        Image {
            id: bgImg
            anchors.fill: parent
            source: "file://" + root.wallPath
            fillMode: Image.PreserveAspectCrop
            visible: false
            asynchronous: true
            cache: false
        }
        MultiEffect {
            anchors.fill: parent
            source: bgImg
            visible: bgImg.status === Image.Ready
            blurEnabled: true
            blur: 0.72
            blurMax: 32
            opacity: 0.35 * root.face
        }
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                GradientStop { position: 0.0; color: Theme.fade(Theme.bg, 0.55) }
                GradientStop { position: 0.65; color: Theme.fade(Theme.bg, 0.78) }
                GradientStop { position: 1.0; color: Theme.fade(Theme.bg, 0.92) }
            }
        }
        Image {
            anchors.fill: parent
            opacity: 0.55 * root.face
            fillMode: Image.Tile
            source: "data:image/svg+xml," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><circle cx="16" cy="16" r="1.4" fill="${Theme.s2}"/></svg>`)
        }

        // ---- SDDM Camera Dial + Animated Tachometer ----
        Item {
            id: dial
            x: stage.width / 2
            y: stage.height

            Repeater {
                model: 240
                Polar {
                    required property int index
                    readonly property real d: root.knurl - ((index * 1.5) % 360 + 450) % 360 / 180
                    a: index * 1.5
                    r: 760
                    width: 2.5
                    height: 22
                    visible: d >= 0 || root.knurl >= 1
                    color: d < 0.06 && root.knurl < 1 ? Theme.fg : Theme.mute
                }
            }

            Rectangle {
                x: -2.5
                y: -816
                width: 5
                height: 24
                radius: 2.5
                color: Theme.fg
                opacity: root.knurl
            }

            // Boot / Auth steps along outer bezel
            Repeater {
                model: ["dial", "glyph", "needle", "auth"]
                ArcText {
                    required property string modelData
                    required property int index
                    readonly property bool done: root.step > index
                    r: 845
                    a: -76 + index * 13
                    visible: root.step >= index
                    opacity: done || root.blink ? 1 : 0.4
                    text: `0${index + 1} ${modelData} · ${done ? (index === 3 ? "ready" : "ok") : "··"}`
                }
            }
            ArcText { r: 845; a: -20; color: Theme.mute; opacity: root.face; text: root.host }
            ArcText { r: 845; a: 20; color: Theme.mute; opacity: root.face; text: root.layout }

            // 32 glyph capsules
            Repeater {
                model: root.n
                Polar {
                    required property int index
                    readonly property bool lit: index < Math.round(root.needle * root.n)
                    readonly property bool dip: root.auth.busy && Math.abs(index - root.wave * root.n) < 2
                    a: root.deg((index + 0.5) / root.n)
                    r: 610
                    width: 10
                    height: 36
                    radius: 5
                    visible: root.step >= 1 || root.test > 0
                    color: root.flash ? Theme.red : (lit && !dip ? Theme.fg : Theme.s3)
                    Behavior on color { ColorAnimation { duration: 90 } }
                }
            }
            Repeater {
                model: 5
                Lb {
                    required property int index
                    readonly property real a: root.deg(index / 4) * Math.PI / 180
                    x: 658 * Math.sin(a) - width / 2
                    y: -658 * Math.cos(a) - height / 2
                    px: 13
                    text: index * root.n / 4
                    opacity: root.face
                }
            }

            // 60 inner seconds dots
            Repeater {
                model: 60
                Polar {
                    required property int index
                    a: root.deg(index / 59)
                    r: 395
                    width: 5
                    height: 5
                    radius: 2.5
                    opacity: root.knurl
                    color: index === root.now.getSeconds() ? Theme.fg
                        : index < root.now.getSeconds() ? Theme.mute : Theme.s2
                }
            }

            // Red-tipped tachometer needle
            Item {
                rotation: root.deg(root.needle + (root.auth.busy ? 0.015 * Math.sin(root.wave * 4 * Math.PI) : 0))
                opacity: root.step >= 1 ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 200 } }
                Rectangle {
                    x: -2
                    y: -578
                    width: 4
                    height: 162
                    radius: 2
                    color: Theme.fg
                    Rectangle { width: 4; height: 42; radius: 2; color: Theme.red }
                }
            }

            // Center ignition red dot (fades into face)
            Rectangle {
                x: -8
                y: -200
                width: 16
                height: 16
                radius: 8
                color: Theme.red
                opacity: 1 - root.face
                NumberAnimation on scale { from: 0; to: 1; duration: 300; easing.type: Easing.OutBack }
            }

            // ---- Center Clock, Date, User, Password Pill, Layout, Song ----
            Row {
                x: -width / 2
                y: -352
                opacity: root.face
                Repeater {
                    model: [Qt.formatTime(root.now, "hh"), ":", Qt.formatTime(root.now, "mm")]
                    Text {
                        required property string modelData
                        required property int index
                        text: modelData
                        font { family: Theme.dot; pixelSize: 108; weight: Font.Black; variableAxes: ({ "ROND": 100, "wght": 900 }) }
                        topPadding: -0.175 * font.pixelSize
                        bottomPadding: topPadding
                        color: Theme.fg
                        opacity: index === 1 && !root.blink ? 0.2 : 1
                    }
                }
            }

            Lb {
                x: -width / 2
                y: -228
                px: 12
                opacity: root.face
                text: Qt.locale("en_US").toString(root.now, "ddd · d MMM · dddd")
            }

            Text {
                x: -width / 2
                y: -198
                opacity: root.face
                textFormat: Text.StyledText
                text: `<font color="${Theme.red}">●</font>  ${Quickshell.env("USER")}`
                font { family: Theme.ui; pixelSize: 22 }
                color: Theme.fg
            }

            Rectangle {
                id: pwdPill
                x: -width / 2 + shakeOffset
                y: -154
                width: 52 + (340 - 52) * root.face
                height: 52
                radius: 26
                opacity: root.face
                color: Theme.s1
                border {
                    width: 2
                    color: root.auth.fail || root.capsOn ? Theme.red
                        : root.auth.busy ? Theme.green
                        : Theme.s3
                }

                property real shakeOffset: 0
                SequentialAnimation {
                    id: shake
                    loops: 2
                    NumberAnimation { target: pwdPill; property: "shakeOffset"; to: -10; duration: 50 }
                    NumberAnimation { target: pwdPill; property: "shakeOffset"; to: 10; duration: 80 }
                    NumberAnimation { target: pwdPill; property: "shakeOffset"; to: 0; duration: 50 }
                }

                Row {
                    anchors.centerIn: parent
                    spacing: 12
                    opacity: root.face
                    Repeater {
                        id: typedDots
                        model: Math.min(root.auth.buffer.length, 16)
                        Rectangle {
                            required property int index
                            anchors.verticalCenter: parent.verticalCenter
                            width: 10
                            height: 10
                            radius: 5
                            color: root.auth.fail ? Theme.red : Theme.fg
                            opacity: root.auth.busy && Math.abs(root.wave * (typedDots.count + 2) - 1 - index) > 1.2 ? 0.3 : 1
                            NumberAnimation on scale { from: 0.2; to: 1; duration: 180; easing.type: Easing.OutCubic }
                        }
                    }
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: 2
                        height: 22
                        color: Theme.accent
                        opacity: root.blink ? 1 : 0
                    }
                    Repeater {
                        model: Math.max(0, 6 - root.auth.buffer.length)
                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter
                            width: 10
                            height: 10
                            radius: 5
                            color: Theme.s3
                        }
                    }
                }
            }

            Lb {
                x: -width / 2
                y: -86
                px: 11
                opacity: root.face
                color: root.flash || root.auth.fail ? Theme.red : Theme.grey
                text: root.auth.leaving ? "welcome"
                    : root.auth.busy ? "checking…"
                    : root.auth.fail ? (root.auth.note.toLowerCase() || "denied · try again")
                    : root.capsOn ? `caps lock on · ${root.layout}`
                    : root.auth.buffer.length ? `${root.auth.buffer.length} · enter to unlock · ${root.layout}`
                    : `type password · ${root.layout}`
            }

            Text {
                visible: !!root.songText
                x: -width / 2
                y: -52
                width: 460
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                textFormat: Text.PlainText
                text: root.songText
                opacity: root.face
                font { family: Theme.mono; pixelSize: 11 }
                color: Theme.fg
            }
        }

        // ---- Top-left: NOTHING / LOCKED ----
        Column {
            x: 44
            y: 36
            spacing: 6
            opacity: root.face
            Text {
                text: "NOTHING"
                font { family: Theme.dot; pixelSize: 34; weight: Font.Black; variableAxes: ({ "ROND": 100, "wght": 900 }) }
                topPadding: -0.175 * font.pixelSize
                bottomPadding: topPadding
                color: Theme.fg
            }
            Lb { px: 11; text: "locked" }
        }

        // ---- Top-right: CAPS / NUM + Interactive Power Actions ----
        Column {
            anchors { right: parent.right; rightMargin: 44 }
            y: 38
            spacing: 12
            opacity: root.face

            Row {
                anchors.right: parent.right
                spacing: 24
                Row {
                    spacing: 8
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: 8
                        height: 8
                        radius: 4
                        color: root.capsOn ? Theme.red : Theme.s3
                    }
                    Lb { px: 11; text: "caps"; color: root.capsOn ? Theme.fg : Theme.grey }
                }
                Row {
                    spacing: 8
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: 8
                        height: 8
                        radius: 4
                        color: root.numOn ? Theme.fg : Theme.s3
                    }
                    Lb { px: 11; text: "num"; color: root.numOn ? Theme.fg : Theme.grey }
                }
            }

            Row {
                anchors.right: parent.right
                spacing: 20
                Repeater {
                    model: [
                        { label: "sleep", cmd: ["systemctl", "suspend"], red: false },
                        { label: "reboot", cmd: ["systemctl", "reboot"], red: false },
                        { label: "power off", cmd: ["systemctl", "poweroff"], red: true }
                    ]
                    Text {
                        required property var modelData
                        text: modelData.label.toUpperCase()
                        font { family: Theme.mono; pixelSize: 11; letterSpacing: 1.5 }
                        color: pHov.hovered ? (modelData.red ? Theme.red : Theme.fg) : (modelData.red ? Theme.red : Theme.grey)
                        HoverHandler { id: pHov; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: Quickshell.execDetached(modelData.cmd) }
                    }
                }
            }
        }

        // ---- Bottom-left: Weather (from hyprlock-2k.conf) ----
        Text {
            visible: !!root.weatherText
            x: 44
            anchors { bottom: parent.bottom; bottomMargin: 28 }
            opacity: root.face
            textFormat: Text.PlainText
            text: root.weatherText
            font { family: Theme.mono; pixelSize: 12 }
            color: Theme.grey
            lineHeight: 1.35
        }

        // ---- Bottom-right: Battery + Uptime (from hyprlock-2k.conf) ----
        Column {
            anchors { right: parent.right; rightMargin: 44; bottom: parent.bottom; bottomMargin: 28 }
            spacing: 6
            opacity: root.face
            Text {
                visible: !!root.batteryText
                anchors.right: parent.right
                textFormat: Text.PlainText
                text: root.batteryText
                font { family: Theme.mono; pixelSize: 12 }
                color: Theme.grey
            }
            Text {
                visible: !!root.uptimeText
                anchors.right: parent.right
                textFormat: Text.PlainText
                text: root.uptimeText
                font { family: Theme.mono; pixelSize: 12 }
                color: Theme.grey
            }
        }
    }
}
