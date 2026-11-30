pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property var settings
    property bool themesOnly: false
    readonly property var draft: settings.draft
    readonly property var catalog: Object.assign({}, settings.state?.themes, draft?.customThemes)
    readonly property var paletteColors: catalog[draft?.themes[draft?.style]] ?? {}
    readonly property var providers: draft?.style === "custom" ? draft?.components : settings.state?.profiles[draft?.style]
    spacing: 10

    function editPreset(): void {
        if (draft.style !== "custom") {
            const current = settings.copy(providers);
            settings.change("components", current);
            settings.change("style", "custom");
        }
    }

    function indexOf(name): int {
        return Object.keys(settings.state?.capabilities ?? {}).indexOf(name);
    }

    FileDialog {
        id: exportDialog
        property string mode: "preset"
        fileMode: FileDialog.SaveFile
        nameFilters: ["JSON files (*.json)"]
        onAccepted: {
            const p = decodeURIComponent(selectedFile.toString().replace(/^file:\/\//, ""));
            if (mode === "preset")
                root.settings.invoke("presets-export", {path: p}, data => root.settings.message = "Exported presets to " + data);
            else
                root.settings.invoke("themes-export", {path: p}, data => root.settings.message = "Exported custom themes to " + data);
        }
    }

    FileDialog {
        id: importDialog
        property string mode: "preset"
        fileMode: FileDialog.OpenFile
        nameFilters: ["JSON files (*.json)"]
        onAccepted: {
            const p = decodeURIComponent(selectedFile.toString().replace(/^file:\/\//, ""));
            if (mode === "preset") {
                root.settings.invoke("presets-import", {path: p}, data => {
                    const merged = Object.assign({}, root.draft.presets, data);
                    root.settings.change("presets", merged);
                    root.settings.message = "Imported custom presets (Apply to save)";
                });
            } else {
                root.settings.invoke("themes-import", {path: p}, data => {
                    const merged = Object.assign({}, root.draft.customThemes, data);
                    root.settings.change("customThemes", merged);
                    root.settings.message = "Imported custom themes (Apply to save)";
                });
            }
        }
    }

    RowLayout {
        visible: !root.themesOnly
        spacing: 8
        Repeater {
            model: [
                {id: "classic", label: "Classic (KoolDots)"},
                {id: "nothing", label: "Nothing (Glyph)"},
                {id: "custom", label: "Custom Mix"}
            ]
            delegate: Button {
                required property var modelData
                text: modelData.label
                checkable: true
                checked: root.draft?.style === modelData.id
                onClicked: {
                    if (modelData.id === "custom")
                        root.editPreset();
                    else
                        root.settings.change("style", modelData.id);
                }
            }
        }
    }

    Label {
        visible: !root.themesOnly
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: "#b7c2c4"
        text: root.draft?.style === "classic"
            ? "Classic preserves your JaKooLit / KoolDots desktop (Waybar, Rofi, SwayNC, and installed scripts)."
            : root.draft?.style === "nothing"
            ? "Nothing activates the full Nothing Glyph shell (Home bento widgets, Dot-matrix launcher, Glyph LEDs, Control Centre, and Bar) without logout."
            : "Custom mixes Classic and Nothing providers independently while keeping keybindings and hardware rules intact."
    }

    Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 150
        color: root.paletteColors.background ?? "#141616"
        radius: 10
        border.color: root.paletteColors.muted ?? "#7b8182"

        Rectangle {
            readonly property bool horizontal: ["top", "bottom"].includes(root.draft?.barEdge)
            visible: root.providers?.bar !== "off"
            width: horizontal ? parent.width : 42
            height: horizontal ? 34 : parent.height
            x: root.draft?.barEdge === "right" ? parent.width - width : 0
            y: root.draft?.barEdge === "bottom" ? parent.height - height : 0
            radius: 8
            color: root.paletteColors.surface ?? "#252525"

            Text {
                anchors.centerIn: parent
                text: root.providers?.bar === "nothing" ? "⠿" : "◈"
                color: root.paletteColors.accent ?? "white"
                font.pixelSize: 22
            }
        }

        Rectangle {
            anchors.centerIn: parent
            width: parent.width * 0.58
            height: 86
            radius: 10
            color: root.paletteColors.surface ?? "#252525"
            border.color: root.paletteColors.accent ?? "#9bd6cc"
            border.width: 1
            ColumnLayout {
                anchors.centerIn: parent
                spacing: 4
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    color: root.paletteColors.foreground ?? "white"
                    text: root.providers?.bar === "nothing" ? "18:42 · GLYPH" : "KoolDots · Classic"
                    font.family: root.providers?.bar === "nothing" ? "monospace" : "sans-serif"
                    font.pixelSize: 19
                    font.bold: true
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    color: root.paletteColors.muted ?? "#9aa4a6"
                    text: "Bar: " + (root.providers?.bar ?? "off")
                        + "  ·  Notify: " + (root.providers?.notifications ?? "off")
                        + "  ·  Launcher: " + (root.providers?.launcher ?? "off")
                    font.pixelSize: 12
                }
            }
        }
    }

    RowLayout {
        Layout.fillWidth: true
        Label { text: "Active theme for " + (root.draft?.style ?? "classic") + ":"; color: "#e6eded" }
        ComboBox {
            Layout.fillWidth: true
            model: Object.keys(root.catalog)
            currentIndex: model.indexOf(root.draft?.themes[root.draft?.style])
            delegate: ItemDelegate {
                required property int index
                required property string modelData
                text: root.catalog[modelData].label
                width: ListView.view.width
            }
            displayText: root.catalog[currentText]?.label ?? "Theme"
            onActivated: {
                const selected = root.settings.copy(root.draft.themes);
                selected[root.draft.style] = currentText;
                root.settings.change("themes", selected);
            }
        }
    }

    GridLayout {
        visible: !root.themesOnly && root.draft?.style === "custom"
        columns: 2
        Layout.fillWidth: true
        Repeater {
            model: Object.keys(root.settings.state?.capabilities ?? {})
            delegate: Label {
                required property string modelData
                Layout.row: root.indexOf(modelData)
                Layout.column: 0
                text: modelData.charAt(0).toUpperCase() + modelData.slice(1)
                color: "#e6eded"
                Layout.preferredWidth: 150
            }
        }
        Repeater {
            model: Object.keys(root.settings.state?.capabilities ?? {})
            delegate: ComboBox {
                required property string modelData
                Layout.row: root.indexOf(modelData)
                Layout.column: 1
                Layout.fillWidth: true
                model: root.settings.state.capabilities[modelData]
                currentIndex: model.indexOf(root.draft?.components[modelData])
                onActivated: {
                    const updated = root.settings.copy(root.draft.components);
                    updated[modelData] = currentText;
                    root.settings.change("components", updated);
                }
            }
        }
    }

    RowLayout {
        visible: !root.themesOnly && root.draft?.style === "custom"
        Layout.fillWidth: true
        TextField { id: preset; placeholderText: "New preset ID (e.g. hybrid-work)"; Layout.fillWidth: true }
        Button {
            text: "Save preset"
            enabled: /^[a-z0-9-]{1,40}$/.test(preset.text)
            onClicked: {
                const all = root.settings.copy(root.draft.presets);
                all[preset.text] = root.settings.copy(root.draft.components);
                root.settings.change("presets", all);
            }
        }
        Button {
            text: "Restore Classic"
            onClicked: root.settings.change("components", root.settings.copy(root.settings.state.profiles.classic))
        }
        Button {
            text: "Restore Nothing"
            onClicked: root.settings.change("components", root.settings.copy(root.settings.state.profiles.nothing))
        }
    }

    RowLayout {
        visible: !root.themesOnly && root.draft?.style === "custom"
        Layout.fillWidth: true
        ComboBox {
            id: presetBox
            Layout.fillWidth: true
            enabled: count > 0
            model: Object.keys(root.draft?.presets ?? {})
            displayText: count > 0 ? "Load preset: " + currentText : "No saved presets"
            onActivated: root.settings.change("components", root.settings.copy(root.draft.presets[currentText]))
        }
        Button {
            text: "Delete"
            enabled: presetBox.count > 0 && Boolean(presetBox.currentText)
            onClicked: {
                const all = root.settings.copy(root.draft.presets);
                delete all[presetBox.currentText];
                root.settings.change("presets", all);
            }
        }
        Button {
            text: "Import"
            onClicked: { importDialog.mode = "preset"; importDialog.open(); }
        }
        Button {
            text: "Export"
            enabled: Object.keys(root.draft?.presets ?? {}).length > 0
            onClicked: { exportDialog.mode = "preset"; exportDialog.open(); }
        }
    }

    ColumnLayout {
        visible: root.themesOnly
        Layout.fillWidth: true
        spacing: 8
        Label { text: "Create or edit custom color theme"; color: "#eff4f4"; font.pixelSize: 16; font.weight: Font.DemiBold }
        RowLayout {
            Layout.fillWidth: true
            TextField { id: themeId; placeholderText: "Theme ID (e.g. solarized-custom)"; Layout.fillWidth: true }
            TextField { id: themeLabel; placeholderText: "Display name"; Layout.fillWidth: true }
        }
        Repeater {
            id: swatches
            model: ["background", "surface", "foreground", "muted", "accent"]
            delegate: RowLayout {
                required property string modelData
                property alias value: hex.text
                Layout.fillWidth: true
                Label { text: modelData; color: "#e6eded"; Layout.preferredWidth: 120 }
                Rectangle {
                    Layout.preferredWidth: 24; Layout.preferredHeight: 24; radius: 6
                    color: /^#[0-9a-fA-F]{6}$/.test(hex.text) ? hex.text : "#000000"
                    border.color: "#889194"
                }
                TextField { id: hex; text: root.paletteColors[modelData] ?? ""; placeholderText: "#RRGGBB"; Layout.fillWidth: true }
            }
        }
        RowLayout {
            Button {
                text: "Save custom theme"
                enabled: /^[a-z0-9-]{1,40}$/.test(themeId.text) && themeLabel.text.trim().length > 0
                onClicked: {
                    const all = root.settings.copy(root.draft.customThemes);
                    const theme = {label: themeLabel.text.trim()};
                    for (let index = 0; index < swatches.count; ++index) {
                        const input = swatches.itemAt(index);
                        theme[input.modelData] = input.value;
                    }
                    all[themeId.text] = theme;
                    root.settings.change("customThemes", all);
                }
            }
            Button {
                text: "Import themes"
                onClicked: { importDialog.mode = "theme"; importDialog.open(); }
            }
            Button {
                text: "Export custom themes"
                enabled: Object.keys(root.draft?.customThemes ?? {}).length > 0
                onClicked: { exportDialog.mode = "theme"; exportDialog.open(); }
            }
        }
    }
}
