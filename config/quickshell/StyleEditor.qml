pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property var settings
    property bool themesOnly
    readonly property var draft: settings.draft
    readonly property var catalog: Object.assign({}, settings.state?.themes, draft?.customThemes)
    readonly property var paletteColors: catalog[draft?.themes[draft?.style]] ?? {}
    readonly property var providers: draft?.style === "custom" ? draft?.components : settings.state?.profiles[draft?.style]
    readonly property bool external: settings.state?.profile !== "portable"
    spacing: 10

    function editPreset(): void {
        if (draft.style !== "custom") {
            const current = settings.copy(providers);
            if (external) {
                current.bar = "classic";
                current.notifications = "classic";
            }
            settings.change("components", current);
            settings.change("style", "custom");
        }
    }

    RowLayout {
        visible: !root.themesOnly
        Repeater {
            model: [{id: "classic", label: "Classic"}, {id: "nothing", label: "Nothing"}, {id: "custom", label: "Custom"}]
            Button {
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
        visible: root.external && !root.themesOnly
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: "#d0d7da"
        text: "Classic uses your installed desktop. Use a Custom preset with Classic bar and notifications to add project panels, launcher and Glyph widgets."
    }

    Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 145
        color: root.paletteColors.background ?? "#141616"
        radius: 9
        border.color: root.paletteColors.muted ?? "#7b8182"

        Rectangle {
            readonly property bool horizontal: ["top", "bottom"].includes(root.draft?.barEdge)
            visible: root.providers?.bar !== "off"
            width: horizontal ? parent.width : 39
            height: horizontal ? 32 : parent.height
            x: root.draft?.barEdge === "right" ? parent.width - width : 0
            y: root.draft?.barEdge === "bottom" ? parent.height - height : 0
            radius: 8
            color: root.paletteColors.surface ?? "#252525"

            Text {
                anchors.centerIn: parent
                text: root.providers?.bar === "nothing" ? "⠿" : "●"
                color: root.paletteColors.accent ?? "white"
                font.pixelSize: 23
            }
        }

        Rectangle {
            anchors.centerIn: parent
            width: parent.width * 0.55
            height: 78
            radius: 10
            color: root.paletteColors.surface ?? "#252525"
            Text {
                anchors.centerIn: parent
                color: root.paletteColors.foreground ?? "white"
                text: root.providers?.bar === "nothing" ? "⠗⠊⠉⠑   18:42" : "cerelac-rice"
                font.family: root.providers?.bar === "nothing" ? "monospace" : "sans-serif"
                font.pixelSize: 20
            }
        }
    }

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

    GridLayout {
        visible: !root.themesOnly && root.draft?.style === "custom"
        columns: 2
        Repeater {
            model: Object.keys(root.settings.state?.capabilities ?? {})
            delegate: Label {
                required property string modelData
                Layout.row: root.indexOf(modelData)
                Layout.column: 0
                text: modelData
                color: "#e6eded"
            }
        }
        Repeater {
            model: Object.keys(root.settings.state?.capabilities ?? {})
            delegate: ComboBox {
                required property string modelData
                Layout.row: root.indexOf(modelData)
                Layout.column: 1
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

    function indexOf(name): int { return Object.keys(settings.state.capabilities).indexOf(name); }

    RowLayout {
        visible: !root.themesOnly && root.draft?.style === "custom"
        TextField { id: preset; placeholderText: "Preset ID"; Layout.fillWidth: true }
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
            text: "Reset"
            onClicked: root.settings.change("components", root.settings.copy(root.settings.state.profiles.classic))
        }
    }
    ComboBox {
        visible: !root.themesOnly && root.draft?.style === "custom" && count > 0
        model: Object.keys(root.draft?.presets ?? {})
        displayText: "Load a preset"
        onActivated: root.settings.change("components", root.settings.copy(root.draft.presets[currentText]))
    }

    ColumnLayout {
        visible: root.themesOnly
        TextField { id: themeId; placeholderText: "Custom theme ID"; Layout.fillWidth: true }
        TextField { id: themeLabel; placeholderText: "Theme name"; Layout.fillWidth: true }
        Repeater {
            id: swatches
            model: ["background", "surface", "foreground", "muted", "accent"]
            delegate: RowLayout {
                required property string modelData
                property alias value: hex.text
                Label { text: parent.modelData; color: "#e6eded"; Layout.preferredWidth: 125 }
                TextField { id: hex; text: root.paletteColors[parent.modelData] ?? ""; placeholderText: "#RRGGBB" }
            }
        }
        Button {
            text: "Save theme"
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
    }
}
