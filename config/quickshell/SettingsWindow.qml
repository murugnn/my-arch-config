pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

FloatingWindow {
    id: root
    title: "cerelac-rice Settings"
    implicitWidth: 1020
    implicitHeight: 750
    minimumSize: Qt.size(580, 480)
    visible: false
    color: "#151719"

    property var state: null
    property var draft: null
    property var shortcuts: []
    property string page: "Overview"
    property string message: ""
    property bool messageError: false
    property var response: ({})
    property var completion: null
    property bool busy: api.running
    property bool pending: draft !== null && state !== null
        && JSON.stringify(draft) !== JSON.stringify(state.preferences)
    property var categories: [
        "Overview", "Style", "Appearance", "Keybindings", "Animations", "Windows", "Workspaces",
        "Status bar", "Dock", "Wallpaper", "Notifications", "Glyph", "Lock screen",
        "Application launcher", "Displays", "Input", "Audio and connectivity", "Power",
        "Applications", "Startup", "Themes", "Backups and recovery", "Advanced"
    ]
    readonly property var optionGroups: ({
        "Appearance": [
            { key: "border", label: "Border width", kind: "number" },
            { key: "innerGap", label: "Inner gaps", kind: "number" },
            { key: "outerGap", label: "Outer gaps", kind: "number" },
            { key: "rounding", label: "Corner rounding", kind: "number" },
            { key: "activeOpacity", label: "Active opacity", kind: "number" },
            { key: "inactiveOpacity", label: "Inactive opacity", kind: "number" },
            { key: "blur", label: "Window blur", kind: "toggle" },
            { key: "shadows", label: "Window shadows", kind: "toggle" }
        ],
        "Animations": [{ key: "animations", label: "Compositor animations", kind: "toggle" }],
        "Windows": [{ key: "layout", label: "Layout", kind: "text" }],
        "Input": [
            { key: "naturalScroll", label: "Natural scrolling", kind: "toggle" },
            { key: "tap", label: "Tap to click", kind: "toggle" },
            { key: "sensitivity", label: "Pointer sensitivity", kind: "number" },
            { key: "keyboardLayout", label: "XKB layout", kind: "text" }
        ]
    })
    readonly property var matches: {
        const term = search.text.trim().toLowerCase();
        if (!term)
            return [];
        return Object.entries(optionGroups).flatMap(([category, items]) =>
            items.filter(item => item.label.toLowerCase().includes(term)).map(item => ({category: category, label: item.label})));
    }
    readonly property var rows: state ? state.legacy.filter(entry => {
        const term = search.text.trim().toLowerCase();
        return term ? (entry.category + " " + entry.label).toLowerCase().includes(term) : entry.category === page;
    }) : []

    function copy(value): var { return JSON.parse(JSON.stringify(value)); }
    function open(): void {
        visible = true;
        refresh();
    }
    function invoke(name, payload, callback): void {
        if (api.running)
            return;
        message = "";
        response = ({});
        completion = callback || null;
        api.command = ["python3", "-m", "backend.cli", "api", name, JSON.stringify(payload || {})];
        api.running = true;
    }
    function refresh(): void {
        invoke("state", {}, data => {
            state = data;
            if (!pending || draft === null)
                draft = copy(data.preferences);
            if (page === "Keybindings")
                loadShortcuts();
        });
    }
    function reloadAfterWrite(data): void {
        draft = copy(data);
        state = Object.assign({}, state, {preferences: copy(data)});
        messageError = false;
        message = "Settings saved";
        Qt.callLater(refresh);
    }
    function loadShortcuts(): void {
        invoke("bindings", {}, data => shortcuts = data);
    }
    function change(key, value): void {
        const next = copy(draft);
        next[key] = value;
        draft = next;
    }
    function option(key, value): void {
        const values = copy(draft.options);
        if (value === undefined)
            delete values[key];
        else
            values[key] = value;
        change("options", values);
    }
    function currentOption(key): var {
        return draft?.options[key] ?? state?.liveOptions[key];
    }
    function navigate(name): void {
        search.clear();
        page = name;
        result.text = "";
        if (name === "Keybindings")
            loadShortcuts();
    }
    function desktop(action): void {
        invoke("desktop", {action: action}, data => result.text = data || "Done");
    }

    Process {
        id: api
        workingDirectory: Quickshell.shellDir + "/../.."
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    root.response = JSON.parse(text.trim());
                } catch (error) {
                    root.response = {error: "Settings backend returned an invalid response"};
                }
            }
        }
        stderr: StdioCollector { id: diagnostic }
        onExited: (code, status) => {
            const output = root.response;
            const callback = root.completion;
            root.completion = null;
            if (code !== 0 || output.error) {
                root.messageError = true;
                root.message = output.error || diagnostic.text.trim() || "The requested operation failed";
            } else if (callback) {
                Qt.callLater(callback, output.result);
            }
        }
    }

    Shortcut { sequences: [StandardKey.Find]; onActivated: search.forceActiveFocus() }
    Shortcut { sequences: [StandardKey.Close]; onActivated: root.visible = false }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: root.width < 740 ? 152 : 212
            color: "#202427"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12
                Label {
                    text: "cerelac-rice"
                    color: "#eff4f4"
                    font.pixelSize: 18
                    font.weight: Font.DemiBold
                    Layout.margins: 7
                }
                ListView {
                    id: navigation
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: root.categories.filter(name => !search.text.trim() ||
                        name.toLowerCase().includes(search.text.trim().toLowerCase()))
                    currentIndex: model.indexOf(root.page)
                    keyNavigationEnabled: true
                    Keys.onReturnPressed: if (currentIndex >= 0) root.navigate(model[currentIndex])
                    ScrollBar.vertical: ScrollBar {}
                    delegate: ItemDelegate {
                        required property string modelData
                        width: ListView.view.width
                        text: modelData
                        highlighted: root.page === modelData
                        palette.text: "#e2e8e8"
                        palette.highlight: "#39474c"
                        onClicked: root.navigate(modelData)
                    }
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: 20
            spacing: 12

            TextField {
                id: search
                Layout.fillWidth: true
                placeholderText: "Search settings  ·  Ctrl+F"
                selectByMouse: true
            }

            Label {
                text: search.text.trim() ? "Search results" : root.page
                color: "#eff4f4"
                font.pixelSize: 26
                font.weight: Font.DemiBold
            }

            ScrollView {
                id: scroll
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentWidth: availableWidth
                clip: true
                ColumnLayout {
                    width: scroll.availableWidth
                    spacing: 10

                    Label {
                        visible: root.page === "Overview" && !search.text.trim()
                        Layout.fillWidth: true
                        wrapMode: Text.WordWrap
                        color: "#dedede"
                        text: root.state ? "Style: " + root.state.preferences.style
                            + "\nHyprland: " + (root.state.hyprland || "disconnected")
                            + "\n" + (root.state.quickshell || "Quickshell unavailable")
                            + "\nDesktop integration: " + root.state.profile : "Reading desktop configuration…"
                    }

                    Loader {
                        id: editor
                        Layout.fillWidth: true
                        active: root.draft !== null && !search.text.trim()
                        sourceComponent: {
                            if (root.page === "Style" || root.page === "Themes")
                                return styleEditor;
                            if (root.page === "Keybindings")
                                return shortcutEditor;
                            if (root.page === "Wallpaper")
                                return wallpaperEditor;
                            return pageControls;
                        }
                    }

                    Repeater {
                        model: root.matches
                        delegate: Button {
                            required property var modelData
                            Layout.fillWidth: true
                            text: modelData.label + " · " + modelData.category
                            onClicked: root.navigate(modelData.category)
                        }
                    }

                    Repeater {
                        model: root.rows
                        delegate: Button {
                            required property var modelData
                            Layout.fillWidth: true
                            text: modelData.label + (modelData.available ? "" : " · unavailable")
                            enabled: modelData.available && !root.busy
                            ToolTip.visible: hovered && !modelData.available
                            ToolTip.text: "The installed legacy provider or one of its dependencies is missing."
                            onClicked: {
                                if (modelData.confirm) {
                                    confirmation.actionId = modelData.id;
                                    confirmation.open();
                                } else {
                                    root.invoke("legacy", {id: modelData.id});
                                }
                            }
                        }
                    }

                    Label {
                        visible: search.text.trim() && root.rows.length === 0 && root.matches.length === 0 && navigation.count === 0
                        text: "No settings match your search"
                        color: "#d0d7da"
                    }

                    TextArea {
                        id: result
                        visible: text.length > 0
                        Layout.fillWidth: true
                        readOnly: true
                        selectByMouse: true
                        wrapMode: Text.Wrap
                    }
                }
            }

            Label {
                visible: root.message.length > 0
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                text: root.message
                color: root.messageError ? "#ff9c9c" : "#9bd6cc"
            }

            RowLayout {
                Layout.fillWidth: true
                BusyIndicator { running: root.busy; visible: running; implicitWidth: 24; implicitHeight: 24 }
                Item { Layout.fillWidth: true }
                Button {
                    text: "Revert"
                    enabled: root.pending && !root.busy
                    onClicked: root.draft = root.copy(root.state.preferences)
                }
                Button {
                    text: "Apply"
                    highlighted: true
                    enabled: root.pending && !root.busy
                    onClicked: root.invoke("apply", {value: root.draft, expected: root.state.preferences}, root.reloadAfterWrite)
                }
            }
        }
    }

    Dialog {
        id: confirmation
        property string actionId
        title: "Change sign-in wallpaper"
        anchors.centerIn: parent
        standardButtons: Dialog.Ok | Dialog.Cancel
        Label { text: "The legacy SDDM tool may request administrative access." }
        onAccepted: root.invoke("legacy", {id: actionId, confirmed: true})
    }

    Component {
        id: styleEditor
        StyleEditor {
            settings: root
            themesOnly: root.page === "Themes"
        }
    }

    Component {
        id: shortcutEditor
        ShortcutEditor {
            settings: root
            window: root
        }
    }

    Component {
        id: wallpaperEditor
        WallpaperEditor { settings: root }
    }

    Component {
        id: pageControls
        ColumnLayout {
            spacing: 9

            Repeater {
                model: root.optionGroups[root.page] || []
                delegate: RowLayout {
                    required property var modelData
                    Label { text: parent.modelData.label; Layout.fillWidth: true; color: "#e9eeee" }
                    Switch {
                        visible: parent.modelData.kind === "toggle"
                        checked: root.currentOption(parent.modelData.key) === true
                        onToggled: root.option(parent.modelData.key, checked)
                    }
                    TextField {
                        visible: parent.modelData.kind !== "toggle"
                        Layout.preferredWidth: 150
                        text: root.currentOption(parent.modelData.key) ?? ""
                        placeholderText: "Desktop default"
                        onEditingFinished: {
                            const key = parent.modelData.key;
                            if (!text.trim())
                                root.option(key, undefined);
                            else
                                root.option(key, parent.modelData.kind === "number" ? Number(text) : text.trim());
                        }
                    }
                    Button {
                        text: "Reset"
                        enabled: root.draft.options[parent.modelData.key] !== undefined
                        onClicked: root.option(parent.modelData.key, undefined)
                    }
                }
            }

            Button {
                visible: Boolean(root.optionGroups[root.page])
                text: "Reset category"
                onClicked: {
                    const options = root.copy(root.draft.options);
                    for (const entry of root.optionGroups[root.page])
                        delete options[entry.key];
                    root.change("options", options);
                }
            }

            Loader {
                active: root.page === "Animations"
                visible: active
                Layout.fillWidth: true
                sourceComponent: AnimationEditor { settings: root }
            }

            Switch {
                visible: root.page === "Animations"
                text: "Reduce shell motion"
                checked: root.draft?.reducedMotion ?? false
                onToggled: root.change("reducedMotion", checked)
            }
            ComboBox {
                visible: root.page === "Status bar"
                model: ["left", "top", "bottom", "right"]
                currentIndex: model.indexOf(root.draft?.barEdge)
                onActivated: root.change("barEdge", currentText)
            }
            SpinBox {
                visible: root.page === "Status bar"
                from: 34
                to: 80
                value: root.draft?.barSize ?? 46
                editable: true
                onValueModified: root.change("barSize", value)
            }
            Label {
                visible: root.page === "Status bar"
                text: "Edge and thickness apply to project-owned bars."
                color: "#aebabc"
            }
            Switch {
                visible: root.page === "Notifications"
                text: "Do not disturb"
                checked: root.draft?.dnd ?? false
                onToggled: root.change("dnd", checked)
            }
            Switch {
                visible: root.page === "Glyph"
                text: "Enable Glyph indicators"
                checked: root.draft?.glyphEnabled ?? true
                onToggled: root.change("glyphEnabled", checked)
            }
            TextField {
                visible: root.page === "Dock"
                placeholderText: "Desktop entry IDs, separated by commas"
                text: root.draft?.dockApps.join(", ") ?? ""
                Layout.fillWidth: true
                onEditingFinished: root.change("dockApps", text.split(",").map(app => app.trim()).filter(Boolean))
            }
            RowLayout {
                visible: ["Displays", "Workspaces", "Input", "Animations", "Advanced"].includes(root.page)
                Button {
                    text: ({
                        Displays: "Read connected displays", Workspaces: "Inspect workspace rules", Input: "Inspect input devices",
                        Animations: "Read live curves and durations", Advanced: "Run diagnostics"
                    })[root.page] ?? ""
                    onClicked: {
                        const operation = ({Displays: "displays", Workspaces: "workspaces", Input: "devices",
                            Animations: "animations", Advanced: "diagnostics"})[root.page];
                        root.invoke(operation, {}, data => result.text = JSON.stringify(data, null, 2));
                    }
                }
            }
            RowLayout {
                visible: root.page === "Audio and connectivity"
                Button { text: "Audio devices"; enabled: Boolean(root.state?.programs.wpctl); onClicked: root.desktop("audio") }
                Button { text: "Volume −"; enabled: Boolean(root.state?.programs.wpctl); onClicked: root.desktop("volume-down") }
                Button { text: "Volume +"; enabled: Boolean(root.state?.programs.wpctl); onClicked: root.desktop("volume-up") }
                Button { text: "Mute"; enabled: Boolean(root.state?.programs.wpctl); onClicked: root.desktop("mute") }
                Button { text: "Mic mute"; enabled: Boolean(root.state?.programs.wpctl); onClicked: root.desktop("mic") }
            }
            RowLayout {
                visible: root.page === "Audio and connectivity"
                Repeater {
                    model: [{label: "Wi-Fi on", id: "wifi", enabled: true}, {label: "Wi-Fi off", id: "wifi", enabled: false},
                            {label: "Bluetooth on", id: "bluetooth", enabled: true}, {label: "Bluetooth off", id: "bluetooth", enabled: false}]
                    Button {
                        required property var modelData
                        text: modelData.label
                        enabled: Boolean(root.state?.programs[modelData.id === "wifi" ? "nmcli" : "bluetoothctl"])
                        onClicked: root.invoke("desktop", {action: modelData.id, enabled: modelData.enabled},
                            data => result.text = data || "Done")
                    }
                }
            }
            RowLayout {
                visible: root.page === "Power"
                Button { text: "Power profiles"; enabled: Boolean(root.state?.programs.powerprofilesctl); onClicked: root.desktop("power-list") }
                ComboBox { id: power; model: ["power-saver", "balanced", "performance"] }
                Button {
                    text: "Set profile"
                    enabled: Boolean(root.state?.programs.powerprofilesctl)
                    onClicked: root.invoke("desktop", {action: "power", profile: power.currentText}, () => result.text = "Profile applied")
                }
            }
            Button {
                visible: root.page === "Lock screen"
                text: "Lock now"
                enabled: Boolean(root.state?.programs.hyprlock)
                onClicked: root.desktop("lock")
            }
            RowLayout {
                visible: root.page === "Application launcher"
                ComboBox {
                    id: rofiTheme
                    Layout.fillWidth: true
                    model: root.state?.rofiThemes ?? []
                    currentIndex: model.indexOf(root.draft?.rofiTheme)
                    onActivated: root.change("rofiTheme", currentText)
                }
                Button {
                    text: "Preview Rofi theme"
                    enabled: !root.busy && rofiTheme.currentText.length > 0
                    onClicked: root.invoke("desktop", {action: "rofi", theme: rofiTheme.currentText})
                }
            }
            Button {
                visible: root.page === "Application launcher" || root.page === "Notifications"
                text: root.page === "Application launcher" ? "Open launcher" : "Open notifications"
                onClicked: root.invoke("open", {component: root.page === "Application launcher" ? "launcher" : "notifications"})
            }
            ColumnLayout {
                visible: root.page === "Backups and recovery"
                RowLayout {
                    Button {
                        text: "Undo"
                        enabled: !root.pending && !root.busy && (root.state?.history.undo ?? 0) > 0
                        onClicked: root.invoke("undo", {}, root.reloadAfterWrite)
                    }
                    Button {
                        text: "Redo"
                        enabled: !root.pending && !root.busy && (root.state?.history.redo ?? 0) > 0
                        onClicked: root.invoke("redo", {}, root.reloadAfterWrite)
                    }
                }
                TextField { id: exportPath; Layout.fillWidth: true; placeholderText: "Path to preferences JSON"; selectByMouse: true }
                RowLayout {
                    Button {
                        text: "Import"
                        enabled: exportPath.text.trim() && !root.busy
                        onClicked: root.invoke("import", {path: exportPath.text.trim()}, data => root.draft = data)
                    }
                    Button {
                        text: "Export current"
                        enabled: exportPath.text.trim() && !root.busy
                        onClicked: root.invoke("export", {path: exportPath.text.trim()}, data => result.text = "Exported to " + data)
                    }
                }
            }
            Label {
                visible: (root.page === "Startup" || root.page === "Applications") && root.rows.length === 0
                text: "This desktop has no installed adapter for this category."
                color: "#aebabc"
            }
        }
    }
}
