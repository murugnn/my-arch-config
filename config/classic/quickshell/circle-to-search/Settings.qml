// SPDX-License-Identifier: GPL-3.0-or-later
pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: root

    property string selectionMode: "circle"
    property bool autoSearch: true
    property bool showToolbar: true
    property string searchProvider: "google_lens"
    property string textSearchEngine: "google"
    property string ocrLanguage: "eng"
    property string translateLanguage: "en"
    property string outlineColor: "wallust"
    property real backgroundDim: 0.45
    property string animationSpeed: "normal"
    property string saveDirectory: "~/Pictures/Screenshots/CircleToSearch"
    property string browserBehavior: "default"
    property string imageRetention: "ephemeral"

    // Theme tokens synchronized with Wallust / Glyph desktop palette
    property color accentColor: "#8DB4FF"
    property color surfaceBg: "#0E0E12"
    property color surfaceCard: "#1A1A22"
    property color surfaceBorder: "#2E2E3A"
    property color surfaceFg: "#F2F2F5"
    property color surfaceMuted: "#9A9AA8"

    readonly property string uiFont: "Space Grotesk"
    readonly property string monoFont: "Space Mono"
    readonly property string iconFont: "JetBrainsMono Nerd Font"

    readonly property color effectiveOutline: {
        const c = (outlineColor || "wallust").trim();
        if (c.toLowerCase() !== "wallust" && /^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/.test(c)) {
            return c;
        }
        return accentColor;
    }

    readonly property int animMs: {
        if (animationSpeed === "off") return 0;
        if (animationSpeed === "fast") return 120;
        if (animationSpeed === "slow") return 380;
        return 220;
    }

    readonly property string cfgDir: (Quickshell.env("XDG_CONFIG_HOME") || (Quickshell.env("HOME") + "/.config"))
    readonly property string stateDir: (Quickshell.env("XDG_STATE_HOME") || (Quickshell.env("HOME") + "/.local/state"))
    readonly property string sessionDir: Quickshell.env("CTS_SESSION_DIR") || ""
    readonly property string scriptsDir: {
        const envDir = Quickshell.env("CTS_SCRIPTS_DIR");
        if (envDir) return envDir;
        const dataHome = Quickshell.env("XDG_DATA_HOME") || (Quickshell.env("HOME") + "/.local/share");
        return dataHome + "/cerelac-rice/scripts/circle-to-search";
    }

    function applyConfig(obj) {
        if (!obj || typeof obj !== "object") return;
        if (typeof obj.selectionMode === "string") selectionMode = obj.selectionMode;
        if (typeof obj.autoSearch === "boolean") autoSearch = obj.autoSearch;
        if (typeof obj.showToolbar === "boolean") showToolbar = obj.showToolbar;
        if (typeof obj.searchProvider === "string") searchProvider = obj.searchProvider;
        if (typeof obj.textSearchEngine === "string") textSearchEngine = obj.textSearchEngine;
        if (typeof obj.ocrLanguage === "string") ocrLanguage = obj.ocrLanguage;
        if (typeof obj.translateLanguage === "string") translateLanguage = obj.translateLanguage;
        if (typeof obj.outlineColor === "string") outlineColor = obj.outlineColor;
        if (typeof obj.backgroundDim === "number") backgroundDim = Math.max(0.0, Math.min(0.9, obj.backgroundDim));
        if (typeof obj.animationSpeed === "string") animationSpeed = obj.animationSpeed;
        if (typeof obj.saveDirectory === "string" && obj.saveDirectory.length > 0) saveDirectory = obj.saveDirectory;
        if (typeof obj.browserBehavior === "string") browserBehavior = obj.browserBehavior;
        if (typeof obj.imageRetention === "string") imageRetention = obj.imageRetention;
    }

    FileView {
        id: configFile
        path: root.cfgDir + "/cerelac-circle-to-search/settings.json"
        blockLoading: true
        printErrors: false
        onLoaded: {
            try {
                root.applyConfig(JSON.parse(text()));
            } catch (e) {}
        }
    }

    // Parse active Wallust colors cleanly when present (non-invasive sync)
    FileView {
        id: wallustFile
        path: root.cfgDir + "/hypr/wallust/wallust-hyprland.conf"
        blockLoading: true
        printErrors: false
        onLoaded: {
            const raw = text();
            const pick = name => {
                const m = raw.match(new RegExp("\\$" + name + "\\s*=\\s*rgba?\\(([0-9a-fA-F]{6})"));
                if (m) return "#" + m[1];
                const h = raw.match(new RegExp("\\$" + name + "\\s*=\\s*rgb\\(#?([0-9a-fA-F]{6})\\)"));
                return h ? "#" + h[1] : "";
            };
            const bg = pick("background");
            const fg = pick("foreground");
            const c12 = pick("color12") || pick("color4");
            const c8 = pick("color8") || pick("color0");
            if (bg) root.surfaceBg = bg;
            if (c8) root.surfaceCard = Qt.tint(bg || "#101016", Qt.rgba(Qt.color(c8).r, Qt.color(c8).g, Qt.color(c8).b, 0.35));
            if (fg) root.surfaceFg = fg;
            if (c12) root.accentColor = c12;
        }
    }

    FileView {
        id: glyphStateFile
        path: root.stateDir + "/rice/glyph.json"
        blockLoading: true
        printErrors: false
        onLoaded: {
            try {
                const s = JSON.parse(text());
                if (s && s.light === true) {
                    root.surfaceBg = "#EAEAF0";
                    root.surfaceCard = "#FFFFFF";
                    root.surfaceBorder = "#D2D2DA";
                    root.surfaceFg = "#0D0D12";
                    root.surfaceMuted = "#5A5A68";
                }
            } catch (e) {}
        }
    }
}
