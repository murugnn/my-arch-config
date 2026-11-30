pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property var settings
    required property string section
    readonly property var draft: settings.draft
    readonly property var res: settings.state?.themeResources ?? ({})
    readonly property var status: settings.state?.systemStatus ?? ({})
    spacing: 10

    // Desktop widgets
    ColumnLayout {
        visible: root.section === "Desktop widgets"
        Layout.fillWidth: true
        spacing: 8
        Label { text: "Nothing Home Bento Widgets & Backdrop"; color: "#eff4f4"; font.pixelSize: 15; font.weight: Font.DemiBold }
        Switch {
            text: "Show dot-matrix grid backdrop"
            checked: root.draft?.nothingGrid ?? true
            onToggled: root.settings.change("nothingGrid", checked)
        }
        Switch {
            text: "Show halftone orb on empty workspace"
            checked: root.draft?.nothingOrb ?? true
            onToggled: root.settings.change("nothingOrb", checked)
        }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Repeater {
                model: ["weather", "calendar", "cpu", "ram", "gpu", "disk", "battery", "buds", "player", "system", "cat", "cava", "photo"]
                delegate: CheckBox {
                    required property string modelData
                    text: modelData
                    checked: (root.draft?.nothingWidgets ?? []).includes(modelData)
                    onToggled: {
                        const list = root.settings.copy(root.draft.nothingWidgets || []);
                        const idx = list.indexOf(modelData);
                        if (checked && idx < 0) list.push(modelData);
                        else if (!checked && idx >= 0) list.splice(idx, 1);
                        root.settings.change("nothingWidgets", list);
                    }
                }
            }
        }
    }

    // Glyph
    ColumnLayout {
        visible: root.section === "Glyph"
        Layout.fillWidth: true
        spacing: 8
        Switch {
            text: "Enable Glyph edge LEDs and notifications"
            checked: root.draft?.glyphEnabled ?? true
            onToggled: root.settings.change("glyphEnabled", checked)
        }
        Switch {
            text: "Allow Nothing shell to apply Hyprland & GTK palette overrides"
            checked: root.draft?.nothingManageHypr ?? false
            onToggled: root.settings.change("nothingManageHypr", checked)
        }
        RowLayout {
            Button { text: "Open Overview"; onClicked: root.settings.invoke("open", {component: "overview"}) }
            Button { text: "Open Deck"; onClicked: root.settings.invoke("open", {component: "deck"}) }
            Button { text: "Open Calendar"; onClicked: root.settings.invoke("open", {component: "cal"}) }
        }
    }

    // Lock screen
    ColumnLayout {
        visible: root.section === "Lock screen"
        Layout.fillWidth: true
        spacing: 8
        RowLayout {
            Label { text: "Lock screen provider:"; color: "#e9eeee" }
            ComboBox {
                model: ["classic", "nothing"]
                currentIndex: model.indexOf(root.draft?.components.lock)
                onActivated: {
                    const c = root.settings.copy(root.draft.components);
                    c.lock = currentText;
                    root.settings.change("components", c);
                }
            }
            Button {
                text: "Lock screen now"
                onClicked: root.settings.desktop("lock")
            }
        }
    }

    // Audio
    ColumnLayout {
        visible: root.section === "Audio"
        Layout.fillWidth: true
        spacing: 8
        Label { text: "Current volume: " + (root.status.volume ?? "unavailable"); color: "#cdd6d8" }
        RowLayout {
            Button { text: "Volume −"; enabled: Boolean(root.settings.state?.programs.wpctl); onClicked: root.settings.desktop("volume-down") }
            Button { text: "Volume +"; enabled: Boolean(root.settings.state?.programs.wpctl); onClicked: root.settings.desktop("volume-up") }
            Button { text: "Mute output"; enabled: Boolean(root.settings.state?.programs.wpctl); onClicked: root.settings.desktop("mute") }
            Button { text: "Mute mic"; enabled: Boolean(root.settings.state?.programs.wpctl); onClicked: root.settings.desktop("mic") }
            Button { text: "Audio devices"; enabled: Boolean(root.settings.state?.programs.wpctl); onClicked: root.settings.desktop("audio") }
        }
    }

    // Connectivity
    ColumnLayout {
        visible: root.section === "Connectivity"
        Layout.fillWidth: true
        spacing: 8
        Label {
            color: "#cdd6d8"
            text: "Wi-Fi: " + (root.status.wifi ?? "unknown") + "   ·   Bluetooth: " + (root.status.bluetooth ?? "unknown")
        }
        RowLayout {
            Repeater {
                model: [
                    {label: "Wi-Fi on", id: "wifi", enabled: true},
                    {label: "Wi-Fi off", id: "wifi", enabled: false},
                    {label: "Bluetooth on", id: "bluetooth", enabled: true},
                    {label: "Bluetooth off", id: "bluetooth", enabled: false}
                ]
                delegate: Button {
                    required property var modelData
                    text: modelData.label
                    enabled: Boolean(root.settings.state?.programs[modelData.id === "wifi" ? "nmcli" : "bluetoothctl"])
                    onClicked: root.settings.invoke("desktop", {action: modelData.id, enabled: modelData.enabled}, () => root.settings.refresh())
                }
            }
        }
    }

    // Power
    ColumnLayout {
        visible: root.section === "Power"
        Layout.fillWidth: true
        spacing: 8
        Label { text: "Active power profile: " + (root.status.powerProfile ?? "unknown"); color: "#cdd6d8" }
        RowLayout {
            Button { text: "List profiles"; enabled: Boolean(root.settings.state?.programs.powerprofilesctl); onClicked: root.settings.desktop("power-list") }
            ComboBox { id: powerBox; model: ["power-saver", "balanced", "performance"] }
            Button {
                text: "Set profile"
                enabled: Boolean(root.settings.state?.programs.powerprofilesctl)
                onClicked: root.settings.invoke("desktop", {action: "power", profile: powerBox.currentText}, () => root.settings.refresh())
            }
        }
        RowLayout {
            Button { text: "Power menu"; onClicked: root.settings.invoke("open", {component: "power"}) }
            Button { text: "Suspend"; onClicked: root.settings.desktop("suspend") }
        }
    }

    // Default applications
    ColumnLayout {
        visible: root.section === "Default applications"
        Layout.fillWidth: true
        spacing: 8
        Label { text: "Session default applications"; color: "#eff4f4"; font.pixelSize: 15; font.weight: Font.DemiBold }
        GridLayout {
            columns: 2
            Layout.fillWidth: true
            Repeater {
                model: [
                    {key: "terminal", label: "Terminal", hint: "kitty or ghostty"},
                    {key: "browser", label: "Web browser (.desktop)", hint: "firefox.desktop"},
                    {key: "fileManager", label: "File manager (.desktop)", hint: "thunar.desktop"},
                    {key: "editor", label: "CLI Editor", hint: "nvim or nano"},
                    {key: "visual", label: "Visual Editor", hint: "code or nvim"}
                ]
                delegate: RowLayout {
                    id: appRow
                    required property var modelData
                    Layout.columnSpan: 2
                    Layout.fillWidth: true
                    Label { text: appRow.modelData.label; Layout.preferredWidth: 185; color: "#e9eeee" }
                    TextField {
                        Layout.fillWidth: true
                        text: root.draft?.defaultApps[appRow.modelData.key] ?? ""
                        placeholderText: appRow.modelData.hint
                        onEditingFinished: {
                            const next = root.settings.copy(root.draft.defaultApps);
                            next[appRow.modelData.key] = text.trim();
                            root.settings.change("defaultApps", next);
                        }
                    }
                }
            }
        }
        Button {
            text: "Apply defaults to XDG & KoolDots"
            enabled: !root.settings.busy
            onClicked: root.settings.invoke("defaults-apply", root.draft.defaultApps, () => root.settings.message = "Default applications updated")
        }
    }

    // Fonts
    ColumnLayout {
        visible: root.section === "Fonts"
        Layout.fillWidth: true
        spacing: 8
        Label {
            color: "#cdd6d8"
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
            text: "Active fontconfig: sans=" + (root.res.currentFonts?.sans ?? "unknown")
                + "\nmonospace=" + (root.res.currentFonts?.monospace ?? "unknown")
        }
        RowLayout {
            Layout.fillWidth: true
            Label { text: "Sans font"; Layout.preferredWidth: 140; color: "#e9eeee" }
            ComboBox {
                Layout.fillWidth: true
                editable: true
                model: root.res.fonts ?? []
                editText: root.draft?.appearance.fontSans ?? ""
                onActivated: {
                    const next = root.settings.copy(root.draft.appearance);
                    next.fontSans = currentText;
                    root.settings.change("appearance", next);
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Label { text: "Monospace font"; Layout.preferredWidth: 140; color: "#e9eeee" }
            ComboBox {
                Layout.fillWidth: true
                editable: true
                model: root.res.fonts ?? []
                editText: root.draft?.appearance.fontMono ?? ""
                onActivated: {
                    const next = root.settings.copy(root.draft.appearance);
                    next.fontMono = currentText;
                    root.settings.change("appearance", next);
                }
            }
        }
        Button {
            text: "Apply fonts"
            enabled: !root.settings.busy
            onClicked: root.settings.invoke("appearance-apply", root.draft.appearance, () => root.settings.refresh())
        }
    }

    // Icons and cursors
    ColumnLayout {
        visible: root.section === "Icons and cursors"
        Layout.fillWidth: true
        spacing: 8
        GridLayout {
            columns: 2
            Layout.fillWidth: true
            Label { text: "GTK theme"; color: "#e9eeee"; Layout.preferredWidth: 140 }
            ComboBox {
                Layout.fillWidth: true
                model: [""].concat(root.res.gtkThemes ?? [])
                currentIndex: Math.max(0, model.indexOf(root.draft?.appearance.gtkTheme ?? ""))
                onActivated: {
                    const next = root.settings.copy(root.draft.appearance);
                    next.gtkTheme = currentText;
                    root.settings.change("appearance", next);
                }
            }
            Label { text: "Icon theme"; color: "#e9eeee" }
            ComboBox {
                Layout.fillWidth: true
                model: [""].concat(root.res.iconThemes ?? [])
                currentIndex: Math.max(0, model.indexOf(root.draft?.appearance.iconTheme ?? ""))
                onActivated: {
                    const next = root.settings.copy(root.draft.appearance);
                    next.iconTheme = currentText;
                    root.settings.change("appearance", next);
                }
            }
            Label { text: "Cursor theme"; color: "#e9eeee" }
            ComboBox {
                Layout.fillWidth: true
                model: [""].concat(root.res.cursorThemes ?? [])
                currentIndex: Math.max(0, model.indexOf(root.draft?.appearance.cursorTheme ?? ""))
                onActivated: {
                    const next = root.settings.copy(root.draft.appearance);
                    next.cursorTheme = currentText;
                    root.settings.change("appearance", next);
                }
            }
            Label { text: "Cursor size"; color: "#e9eeee" }
            SpinBox {
                from: 12; to: 96
                value: root.draft?.appearance.cursorSize ?? 24
                onValueModified: {
                    const next = root.settings.copy(root.draft.appearance);
                    next.cursorSize = value;
                    root.settings.change("appearance", next);
                }
            }
            Label { text: "Color scheme"; color: "#e9eeee" }
            ComboBox {
                Layout.fillWidth: true
                model: ["", "prefer-dark", "prefer-light"]
                currentIndex: Math.max(0, model.indexOf(root.draft?.appearance.colorScheme ?? ""))
                onActivated: {
                    const next = root.settings.copy(root.draft.appearance);
                    next.colorScheme = currentText;
                    root.settings.change("appearance", next);
                }
            }
        }
        Button {
            text: "Apply GTK, Icons & Cursor"
            enabled: !root.settings.busy
            onClicked: root.settings.invoke("appearance-apply", root.draft.appearance, () => root.settings.message = "Appearance settings applied")
        }
    }

    // Diagnostics
    ColumnLayout {
        visible: root.section === "Diagnostics"
        Layout.fillWidth: true
        spacing: 8
        Label {
            color: "#cdd6d8"
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
            text: "Missing dependencies for active style: "
                + ((root.settings.state?.missingDependencies ?? []).length
                    ? root.settings.state.missingDependencies.join(", ") : "none")
        }
        Button {
            text: "Run full session diagnostics"
            enabled: !root.settings.busy
            onClicked: root.settings.invoke("diagnostics", {}, data => root.settings.setResultText(JSON.stringify(data, null, 2)))
        }
    }
}
