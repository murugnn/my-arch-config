pragma Singleton

import QtQuick
import Quickshell

Singleton {
    id: root

    readonly property color bg: "#000000"
    readonly property color s1: "#0E0E0E"
    readonly property color s2: "#1A1A1A"
    readonly property color s3: "#2A2A2A"
    readonly property color mute: "#4A4A4A"
    readonly property color grey: "#8C8C8C"
    readonly property color fg: "#F2F2F2"
    readonly property color ink: "#000000"
    readonly property color accent: "#D71921"
    readonly property color red: "#D71921"
    readonly property color green: "#9BB59A"

    readonly property string dot: "Doto"
    readonly property string ui: "Space Grotesk"
    readonly property string mono: "Space Mono"
    readonly property string nf: "JetBrainsMono Nerd Font"

    readonly property real s: {
        const sc = Quickshell.screens[0];
        return sc ? Math.min(sc.width / 1920, sc.height / 1080) : 1;
    }

    readonly property var glide: [0.25, 1, 0.5, 1, 1, 1]
    readonly property int t: 250

    function fade(c, a) { return Qt.rgba(c.r, c.g, c.b, a); }
    function corner(px) { return px; }
}
