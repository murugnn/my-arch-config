pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

FloatingWindow {
    id: root
    title: "cerelac-rice Customization Centre"
    implicitWidth: 1120
    implicitHeight: 790
    minimumSize: Qt.size(660, 520)
    visible: false
    color: palette.background ?? "#141618"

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
    readonly property var palette: {
        const themes = Object.assign({}, state?.themes, draft?.customThemes);
        const id = draft?.themes?.[draft?.style] ?? "graphite";
        return themes[id] ?? {background: "#141618", surface: "#1e2226", foreground: "#eff4f4", muted: "#a6b1b4", accent: "#9bd6cc"};
    }
    readonly property var categories: [
        "Overview", "Style", "Themes", "Appearance", "Keybindings", "Animations",
        "Windows", "Workspaces", "Status bar", "Dock", "Application launcher",
        "Desktop widgets", "Glyph", "Wallpaper", "Notifications", "Lock screen",
        "Displays", "Input devices", "Gestures", "Audio", "Connectivity", "Power",
        "Default applications", "Startup applications", "Fonts", "Icons and cursors",
        "Backup and recovery", "Advanced configuration", "Diagnostics"
    ]
    readonly property var optionGroups: ({
        "Appearance": [
            { key: "border", label: "Border width", kind: "number" },
            { key: "innerGap", label: "Inner gaps", kind: "number" },
            { key: "outerGap", label: "Outer gaps", kind: "number" },
            { key: "rounding", label: "Corner rounding", kind: "number" },
            { key: "activeOpacity", label: "Active opacity", kind: "number" },
            { key: "inactiveOpacity", label: "Inactive opacity", kind: "number" },
            { key: "fullscreenOpacity", label: "Fullscreen opacity", kind: "number" },
            { key: "dimInactive", label: "Dim inactive windows", kind: "toggle" },
            { key: "blur", label: "Window blur", kind: "toggle" },
            { key: "blurSize", label: "Blur size", kind: "number" },
            { key: "blurPasses", label: "Blur passes", kind: "number" },
            { key: "shadows", label: "Window shadows", kind: "toggle" },
            { key: "shadowRange", label: "Shadow range", kind: "number" }
        ],
        "Animations": [{ key: "animations", label: "Compositor animations", kind: "toggle" }],
        "Windows": [
            { key: "layout", label: "Default layout (dwindle/master/scrolling)", kind: "text" },
            { key: "dwindlePreserveSplit", label: "Dwindle preserve split", kind: "toggle" },
            { key: "dwindleSmartSplit", label: "Dwindle smart split", kind: "toggle" },
            { key: "masterMfact", label: "Master ratio (mfact)", kind: "number" }
        ],
        "Input devices": [
            { key: "naturalScroll", label: "Natural scrolling", kind: "toggle" },
            { key: "tap", label: "Tap to click", kind: "toggle" },
            { key: "disableWhileTyping", label: "Disable touchpad while typing", kind: "toggle" },
            { key: "scrollFactor", label: "Touchpad scroll factor", kind: "number" },
            { key: "sensitivity", label: "Pointer sensitivity", kind: "number" },
            { key: "accelProfile", label: "Acceleration profile (adaptive/flat)", kind: "text" },
            { key: "keyboardLayout", label: "XKB layout", kind: "text" },
            { key: "keyboardVariant", label: "XKB variant", kind: "text" },
            { key: "keyboardOptions", label: "XKB options", kind: "text" },
            { key: "repeatRate", label: "Key repeat rate", kind: "number" },
            { key: "repeatDelay", label: "Key repeat delay (ms)", kind: "number" }
        ],
        "Gestures": [
            { key: "workspaceSwipeDistance", label: "Workspace swipe distance", kind: "number" },
            { key: "workspaceSwipeInvert", label: "Invert workspace swipe", kind: "toggle" },
            { key: "workspaceSwipeCancelRatio", label: "Swipe cancel ratio", kind: "number" }
        ]
    })
    readonly property var matches: {
        const term = search.text.trim().toLowerCase();
        if (!term) return [];
        return Object.entries(optionGroups).flatMap(([category, items]) =>
            items.filter(item => item.label.toLowerCase().includes(term)).map(item => ({category: category, label: item.label})));
    }
    readonly property var rows: state ? state.legacy.filter(entry => {
        const term = search.text.trim().toLowerCase();
        return term ? (entry.category + " " + entry.label).toLowerCase().includes(term) : entry.category === page;
    }) : []

    function copy(value): var { return JSON.parse(JSON.stringify(value)); }
    function setResultText(text): void { result.text = text; }
    function open(): void { visible = true; refresh(); }
    function invoke(name, payload, callback): void {
        if (api.running) return;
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
        message = "Settings committed transactionally";
        Qt.callLater(refresh);
    }
    function loadShortcuts(): void { invoke("bindings", {}, data => shortcuts = data); }
    function change(key, value): void {
        const next = copy(draft);
        next[key] = value;
        draft = next;
    }
    function option(key, value): void {
        const values = copy(draft.options);
        if (value === undefined) delete values[key];
        else values[key] = value;
        change("options", values);
    }
    function currentOption(key): var { return draft?.options[key] ?? state?.liveOptions[key]; }
    function navigate(name): void {
        search.clear();
        page = name;
        result.text = "";
        if (name === "Keybindings") loadShortcuts();
    }
    function desktop(action): void { invoke("desktop", {action: action}, data => result.text = data || "Done"); }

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
            Layout.preferredWidth: root.width < 780 ? 175 : 230
            color: root.palette.surface ?? "#1d2125"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                Label {
                    text: "cerelac-rice"
                    color: root.palette.accent ?? "#9bd6cc"
                    font.pixelSize: 19
                    font.weight: Font.Bold
                    Layout.margins: 6
                }
                ListView {
                    id: navigation
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: root.categories.filter(name => !search.text.trim()
                        || name.toLowerCase().includes(search.text.trim().toLowerCase()))
                    currentIndex: model.indexOf(root.page)
                    keyNavigationEnabled: true
                    Keys.onReturnPressed: if (currentIndex >= 0) root.navigate(model[currentIndex])
                    ScrollBar.vertical: ScrollBar {}
                    delegate: ItemDelegate {
                        required property string modelData
                        width: ListView.view.width
                        text: modelData
                        highlighted: root.page === modelData
                        palette.text: root.palette.foreground ?? "#e2e8e8"
                        palette.highlight: root.palette.accent ?? "#39474c"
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

            RowLayout {
                Layout.fillWidth: true
                TextField {
                    id: search
                    Layout.fillWidth: true
                    placeholderText: "Search settings, controls & KoolDots actions  ·  Ctrl+F"
                    selectByMouse: true
                }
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

            Label {
                text: search.text.trim() ? "Search results" : root.page
                color: root.palette.foreground ?? "#eff4f4"
                font.pixelSize: 25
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

                    Rectangle {
                        visible: root.page === "Overview" && !search.text.trim()
                        Layout.fillWidth: true
                        Layout.preferredHeight: overviewText.implicitHeight + 24
                        radius: 10
                        color: root.palette.surface ?? "#1d2125"
                        Label {
                            id: overviewText
                            anchors.fill: parent
                            anchors.margins: 12
                            wrapMode: Text.WordWrap
                            color: root.palette.foreground ?? "#dedede"
                            text: root.state
                                ? "Active style: " + root.state.preferences.style
                                + "  ·  Theme: " + (root.state.preferences.themes?.[root.state.preferences.style] ?? "")
                                + "\nHyprland: " + (root.state.hyprland || "disconnected") + " (" + (root.state.syntax || "lua") + ")"
                                + "\nQuickshell: " + (root.state.quickshell || "unavailable")
                                + "\nProfile: " + root.state.profile
                                + "\nUndo history entries: " + (root.state.history?.undo ?? 0)
                                + ((root.state.missingDependencies ?? []).length
                                    ? "\nMissing deps: " + root.state.missingDependencies.join(", ") : "")
                                : "Reading desktop configuration…"
                        }
                    }

                    Loader {
                        Layout.fillWidth: true
                        active: root.draft !== null && !search.text.trim()
                        sourceComponent: {
                            if (root.page === "Style" || root.page === "Themes") return styleEditor;
                            if (root.page === "Keybindings") return shortcutEditor;
                            if (root.page === "Wallpaper") return wallpaperEditor;
                            return pageControls;
                        }
                    }

                    Repeater {
                        model: root.matches
                        delegate: Button {
                            required property var modelData
                            Layout.fillWidth: true
                            text: modelData.label + "  ·  " + modelData.category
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
                color: root.messageError ? "#ff9c9c" : (root.palette.accent ?? "#9bd6cc")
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

    Component { id: styleEditor; StyleEditor { settings: root; themesOnly: root.page === "Themes" } }
    Component { id: shortcutEditor; ShortcutEditor { settings: root; window: root } }
    Component { id: wallpaperEditor; WallpaperEditor { settings: root } }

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
                        Layout.preferredWidth: 165
                        text: root.currentOption(parent.modelData.key) ?? ""
                        placeholderText: "Desktop default"
                        onEditingFinished: {
                            const key = parent.modelData.key;
                            if (!text.trim()) root.option(key, undefined);
                            else root.option(key, parent.modelData.kind === "number" ? Number(text) : text.trim());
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
                    for (const entry of root.optionGroups[root.page]) delete options[entry.key];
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

            Loader {
                active: ["Windows", "Workspaces", "Gestures", "Displays", "Startup applications"].includes(root.page)
                visible: active
                Layout.fillWidth: true
                sourceComponent: RulesEditor { settings: root; section: root.page }
            }

            Loader {
                active: ["Desktop widgets", "Glyph", "Lock screen", "Audio", "Connectivity", "Power",
                         "Default applications", "Fonts", "Icons and cursors", "Diagnostics"].includes(root.page)
                visible: active
                Layout.fillWidth: true
                sourceComponent: SystemPages { settings: root; section: root.page }
            }

            RowLayout {
                visible: root.page === "Status bar"
                ComboBox {
                    model: ["left", "top", "bottom", "right"]
                    currentIndex: model.indexOf(root.draft?.barEdge)
                    onActivated: root.change("barEdge", currentText)
                }
                SpinBox {
                    from: 34; to: 80
                    value: root.draft?.barSize ?? 46
                    editable: true
                    onValueModified: root.change("barSize", value)
                }
                Label { text: "Bar edge & thickness"; color: "#aebabc" }
            }

            Switch {
                visible: root.page === "Notifications"
                text: "Do not disturb"
                checked: root.draft?.dnd ?? false
                onToggled: root.change("dnd", checked)
            }

            RowLayout {
                visible: root.page === "Dock"
                Layout.fillWidth: true
                ComboBox {
                    model: ["off", "nothing"]
                    currentIndex: Math.max(0, model.indexOf(root.draft?.components.dock ?? "off"))
                    onActivated: {
                        const c = root.copy(root.draft.components);
                        c.dock = currentText;
                        root.change("components", c);
                    }
                }
                TextField {
                    placeholderText: "Desktop entry IDs, separated by commas"
                    text: root.draft?.dockApps.join(", ") ?? ""
                    Layout.fillWidth: true
                    onEditingFinished: root.change("dockApps", text.split(",").map(app => app.trim()).filter(Boolean))
                }
            }

            RowLayout {
                visible: ["Displays", "Workspaces", "Input devices", "Animations"].includes(root.page)
                Button {
                    text: ({
                        Displays: "Read connected displays",
                        Workspaces: "Inspect live workspace rules",
                        "Input devices": "Inspect input devices",
                        Animations: "Read live curves and durations"
                    })[root.page] ?? ""
                    onClicked: {
                        const operation = ({
                            Displays: "displays", Workspaces: "workspaces",
                            "Input devices": "devices", Animations: "animations"
                        })[root.page];
                        root.invoke(operation, {}, data => result.text = JSON.stringify(data, null, 2));
                    }
                }
            }

            RowLayout {
                visible: root.page === "Application launcher"
                Layout.fillWidth: true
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
                visible: root.page === "Backup and recovery"
                Layout.fillWidth: true
                spacing: 8
                RowLayout {
                    Button {
                        text: "Undo (" + (root.state?.history.undo ?? 0) + ")"
                        enabled: !root.pending && !root.busy && (root.state?.history.undo ?? 0) > 0
                        onClicked: root.invoke("undo", {}, root.reloadAfterWrite)
                    }
                    Button {
                        text: "Redo (" + (root.state?.history.redo ?? 0) + ")"
                        enabled: !root.pending && !root.busy && (root.state?.history.redo ?? 0) > 0
                        onClicked: root.invoke("redo", {}, root.reloadAfterWrite)
                    }
                    Button {
                        text: "Reset all to defaults"
                        enabled: !root.busy
                        onClicked: root.invoke("reset", {}, root.reloadAfterWrite)
                    }
                }
                TextField { id: exportPath; Layout.fillWidth: true; placeholderText: "Path to preferences JSON"; selectByMouse: true }
                RowLayout {
                    Button {
                        text: "Import JSON"
                        enabled: exportPath.text.trim() && !root.busy
                        onClicked: root.invoke("import", {path: exportPath.text.trim()}, data => root.draft = data)
                    }
                    Button {
                        text: "Export current JSON"
                        enabled: exportPath.text.trim() && !root.busy
                        onClicked: root.invoke("export", {path: exportPath.text.trim()}, data => result.text = "Exported to " + data)
                    }
                }
            }
        }
    }
}
