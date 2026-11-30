pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
import Quickshell.Wayland

ColumnLayout {
    id: root
    required property var settings
    required property var window
    property bool keyboardView: true
    property bool recording: false
    property int mask: 64
    property string selected: ""
    property string editing: ""
    property string note: ""
    property bool conflictCancelled: false

    readonly property string targetChord: canonical(input.text)
    readonly property var existing: settings.shortcuts
    readonly property var saved: settings.draft?.bindings ?? []
    readonly property var unbinds: settings.draft?.unbinds ?? []
    readonly property var customConflicts: saved.filter(row => row.id !== editing && row.enabled
        && !row.submap && !(row.flags || []).includes("release") && !(row.flags || []).includes("longPress")
        && canonical(row.chord) === targetChord && targetChord !== "")
    readonly property var inheritedConflicts: existing.filter(row => row.source !== "cerelac-rice override"
        && row.enabled !== false && !unbinds.some(u => canonical(u) === canonical(row.chord))
        && (!row.submap || row.universal) && !row.flags.includes("release") && !row.flags.includes("longPress")
        && canonical(row.chord) === targetChord && targetChord !== "")
    readonly property var rows: [
        ["Escape", "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12"],
        ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "BackSpace"],
        ["Tab", "Q", "W", "E", "R", "T", "Y", "U", "I", "O", "P"],
        ["Caps_Lock", "A", "S", "D", "F", "G", "H", "J", "K", "L", "Return"],
        ["Z", "X", "C", "V", "B", "N", "M", "space", "Insert", "Delete", "Home", "End"],
        ["Left", "Down", "Up", "Right", "Page_Up", "Page_Down", "Print",
         "XF86AudioMute", "XF86AudioLowerVolume", "XF86AudioRaiseVolume", "XF86AudioPlay",
         "mouse:272", "mouse:273"]
    ]
    readonly property var modifierNames: ["SHIFT", "CAPS", "CTRL", "ALT", "MOD2", "MOD3", "SUPER", "MOD5"]
    readonly property var flagOptions: ["locked", "release", "repeat", "longPress", "non_consuming", "mouse", "submap_universal"]
    readonly property var list: existing.filter(row => {
        const text = filter.text.trim().toLowerCase();
        return text ? [row.chord, row.description, row.argument, row.dispatcher, row.submap, row.source].join(" ").toLowerCase().includes(text)
            : !keyboardView || !selected || row.mask === mask && row.key.toLowerCase() === selected.toLowerCase();
    })
    readonly property bool complete: Boolean(input.text.trim() && description.text.trim() && command.text.trim())
    readonly property bool hasConflict: !conflictCancelled && enabledBox.checked && !duplicate.checked
        && !submapInput.text.trim() && (customConflicts.length > 0 || inheritedConflicts.length > 0)
    readonly property var suggestions: rows.flat().filter(key => stateFor(key) === "Available"
        && !saved.some(row => row.enabled && canonical(row.chord) === canonical(chord(key, mask)))).slice(0, 3)

    ShortcutInhibitor {
        id: inhibitor
        window: root.window
        enabled: root.recording && root.window.visible
        onCancelled: root.recording = false
    }

    FileDialog {
        id: ioDialog
        property bool saving: true
        fileMode: saving ? FileDialog.SaveFile : FileDialog.OpenFile
        nameFilters: ["JSON files (*.json)"]
        onAccepted: {
            const p = decodeURIComponent(selectedFile.toString().replace(/^file:\/\//, ""));
            if (saving) {
                root.settings.invoke("bindings-export", {path: p}, out => root.note = "Exported shortcuts to " + out);
            } else {
                root.settings.invoke("bindings-import", {path: p}, data => {
                    root.settings.change("bindings", data.bindings);
                    root.settings.change("unbinds", data.unbinds);
                    root.note = "Imported shortcuts (Apply to commit)";
                });
            }
        }
    }

    function chord(name, modifiers): string {
        return modifierNames.filter((_, index) => modifiers & (1 << index)).concat([name]).join(" + ");
    }

    function canonical(value): string {
        const parts = (value || "").toLowerCase().split("+").map(part => part.trim()).filter(Boolean);
        const key = parts.pop();
        const aliases = {mod1: "alt", mod4: "super", control: "ctrl", win: "super"};
        return key ? [...new Set(parts.map(part => aliases[part] || part))].sort().concat([key]).join("+") : "";
    }

    function stateFor(key): string {
        const low = key.toLowerCase();
        if (mask === 65 && low === "e" || mask === 64 && low === "return")
            return "Reserved";
        const currentChord = canonical(chord(key, mask));
        if (unbinds.some(u => canonical(u) === currentChord))
            return "Disabled";
        const assigned = existing.filter(row => row.mask === mask && row.key.toLowerCase() === low && !row.submap);
        const active = assigned.filter(row => row.enabled !== false && !row.flags.includes("release"));
        if (active.length > 1)
            return "Conflicting";
        if (active.length === 1)
            return "Assigned";
        if (assigned.length)
            return "Disabled";
        return "Available";
    }

    function selectedFlags(): var {
        const out = [];
        for (let i = 0; i < flagChecks.count; ++i) {
            const item = flagChecks.itemAt(i);
            if (item && item.checked) out.push(item.text);
        }
        return out;
    }

    function setFlagChecks(flags): void {
        const set = new Set(flags || []);
        for (let i = 0; i < flagChecks.count; ++i) {
            const item = flagChecks.itemAt(i);
            if (item) item.checked = set.has(item.text);
        }
    }

    function clearForm(): void {
        editing = "";
        input.clear();
        description.clear();
        command.clear();
        dispatcherBox.currentIndex = 0;
        submapInput.clear();
        duplicate.checked = false;
        enabledBox.checked = true;
        setFlagChecks([]);
        conflictCancelled = false;
    }

    function edit(row): void {
        if (!row) return;
        conflictCancelled = false;
        if (row.id) {
            const record = saved.find(binding => binding.id === row.id);
            if (!record) return;
            editing = record.id;
            input.text = record.chord;
            description.text = record.description;
            command.text = record.command;
            dispatcherBox.currentIndex = Math.max(0, dispatcherBox.model.indexOf(record.dispatcher || "exec"));
            submapInput.text = record.submap || "";
            duplicate.checked = record.duplicate;
            enabledBox.checked = record.enabled;
            setFlagChecks(record.flags || []);
            note = "";
        } else {
            // Pre-fill inherited shortcut so user can inspect, disable/unbind, or clone/replace it cleanly.
            editing = "";
            input.text = row.chord;
            description.text = row.description || row.dispatcher;
            command.text = row.argument || "";
            dispatcherBox.currentIndex = Math.max(0, dispatcherBox.model.indexOf(row.dispatcher || "exec"));
            submapInput.text = row.submap || "";
            duplicate.checked = false;
            enabledBox.checked = true;
            setFlagChecks(row.flags || []);
            note = "Inherited binding selected. Use Disable / Restore or Replace to override.";
        }
    }

    function toggleInheritedDisable(chordStr): void {
        const c = canonical(chordStr);
        if (c === "shift+super+e" || c === "return+super") {
            note = "Protected terminal and settings recovery shortcuts cannot be disabled.";
            return;
        }
        const exists = unbinds.some(u => canonical(u) === c);
        const next = exists ? unbinds.filter(u => canonical(u) !== c) : unbinds.concat([chordStr]);
        settings.change("unbinds", next);
        note = exists ? "Restored inherited shortcut (Apply to reload)" : "Staged unbind for " + chordStr + " (Apply to reload)";
    }

    function stage(resolution): void {
        conflictCancelled = false;
        const old = saved.find(row => row.id === editing);
        const newId = editing || ("shortcut-" + Date.now().toString(36));
        let next = saved.filter(row => row.id !== newId);
        let nextUnbinds = unbinds.slice();
        const flags = selectedFlags();
        const disp = dispatcherBox.currentText || "exec";
        const sm = submapInput.text.trim();
        let replaceChord = "";

        if (enabledBox.checked && (customConflicts.length || inheritedConflicts.length) && !duplicate.checked && !sm) {
            if (resolution === "replace") {
                next = next.filter(row => !customConflicts.some(c => c.id === row.id));
                for (const inh of inheritedConflicts) {
                    if (!nextUnbinds.some(u => canonical(u) === canonical(inh.chord)))
                        nextUnbinds.push(inh.chord);
                }
            } else if (resolution === "move" && moveTarget.text.trim()) {
                const dest = moveTarget.text.trim();
                if (customConflicts.length === 1 && inheritedConflicts.length === 0) {
                    const other = customConflicts[0];
                    next = next.map(row => row.id === other.id ? Object.assign({}, row, {chord: dest}) : row);
                } else if (inheritedConflicts.length === 1 && customConflicts.length === 0) {
                    const inh = inheritedConflicts[0];
                    nextUnbinds.push(inh.chord);
                    next.push({
                        id: "moved-" + Date.now().toString(36), chord: dest,
                        description: inh.description || inh.dispatcher, command: inh.argument || "",
                        dispatcher: inh.dispatcher === "Lua callback" ? "exec" : (inh.dispatcher || "exec"),
                        enabled: true, duplicate: false
                    });
                } else {
                    note = "Move supports a single occupied action; pick one binding or use Replace.";
                    return;
                }
            } else if (resolution === "swap" && old && customConflicts.length === 1 && inheritedConflicts.length === 0) {
                const other = customConflicts[0];
                next = next.map(row => row.id === other.id ? Object.assign({}, row, {chord: old.chord}) : row);
            } else {
                note = "Resolve conflict before staging.";
                return;
            }
        }

        const record = {
            id: newId, chord: input.text.trim(), description: description.text.trim(),
            command: command.text.trim(), duplicate: duplicate.checked, enabled: enabledBox.checked
        };
        if (disp !== "exec") record.dispatcher = disp;
        if (sm) record.submap = sm;
        if (flags.length) record.flags = flags;
        if (replaceChord) record.replaceChord = replaceChord;

        next.push(record);
        settings.change("bindings", next);
        if (JSON.stringify(nextUnbinds) !== JSON.stringify(unbinds))
            settings.change("unbinds", nextUnbinds);
        editing = newId;
        note = "Shortcut staged. Click Apply to persist and reload Hyprland.";
    }

    RowLayout {
        Layout.fillWidth: true
        Button { text: root.keyboardView ? "List view" : "Keyboard view"; onClicked: root.keyboardView = !root.keyboardView }
        TextField { id: filter; Layout.fillWidth: true; placeholderText: "Search shortcut, action, command, dispatcher, source or submap" }
        Button { text: "Refresh"; enabled: !root.settings.busy; onClicked: root.settings.loadShortcuts() }
        Button { text: "Import"; onClicked: { ioDialog.saving = false; ioDialog.open(); } }
        Button { text: "Export"; onClicked: { ioDialog.saving = true; ioDialog.open(); } }
    }

    RowLayout {
        visible: root.keyboardView
        Layout.fillWidth: true
        spacing: 6
        Label { text: "Modifiers:"; color: "#b7c2c4" }
        Repeater {
            model: [6, 0, 2, 3, 1]
            delegate: Button {
                required property int modelData
                text: root.modifierNames[modelData]
                checkable: true
                checked: Boolean(root.mask & (1 << modelData))
                onClicked: root.mask ^= 1 << modelData
            }
        }
        Item { Layout.fillWidth: true }
        Label { text: "■ Available  ■ Assigned  ■ Conflict  ■ Reserved  ■ Disabled"; color: "#9aa4a6"; font.pixelSize: 11 }
    }

    ColumnLayout {
        visible: root.keyboardView
        Layout.fillWidth: true
        Repeater {
            model: root.rows
            delegate: Flow {
                required property var modelData
                Layout.fillWidth: true
                spacing: 3
                Repeater {
                    model: parent.modelData
                    delegate: Button {
                        required property string modelData
                        readonly property string status: root.stateFor(modelData)
                        text: modelData.replace("XF86Audio", "Audio ").replace("mouse:", "M")
                        checkable: true
                        checked: root.selected === modelData
                        highlighted: status !== "Available"
                        palette.highlight: status === "Reserved" ? "#8a4f4f"
                            : status === "Conflicting" ? "#b07428"
                            : status === "Disabled" ? "#4e5356"
                            : "#2f7568"
                        ToolTip.visible: hovered
                        ToolTip.text: root.chord(modelData, root.mask) + " · " + status
                        onClicked: {
                            root.selected = modelData;
                            root.conflictCancelled = false;
                            if (!root.editing)
                                input.text = root.chord(modelData, root.mask);
                        }
                    }
                }
            }
        }
    }

    RowLayout {
        visible: root.keyboardView && root.selected.length > 0
        Layout.fillWidth: true
        Label {
            Layout.fillWidth: true
            color: "#e2ebeb"
            text: root.chord(root.selected, root.mask) + " · " + root.stateFor(root.selected)
        }
        Button {
            text: root.unbinds.some(u => root.canonical(u) === root.canonical(root.chord(root.selected, root.mask)))
                ? "Restore key" : "Disable key"
            onClicked: root.toggleInheritedDisable(root.chord(root.selected, root.mask))
        }
    }

    ListView {
        id: assignments
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(230, Math.max(58, count * 58))
        clip: true
        model: root.list
        ScrollBar.vertical: ScrollBar {}
        delegate: ItemDelegate {
            required property var modelData
            width: assignments.width
            height: 58
            text: (modelData.description || modelData.dispatcher) + "    [" + modelData.chord + "]"
                + (modelData.enabled === false ? " · DISABLED" : "") + "\n"
                + modelData.dispatcher + (modelData.argument ? " " + modelData.argument : "")
                + " · submap:" + (modelData.submap || "default")
                + " · " + modelData.source
                + (modelData.flags.length ? " · " + modelData.flags.join(", ") : "")
            onClicked: root.edit(modelData)
        }
    }

    RowLayout {
        Layout.fillWidth: true
        TextField { id: input; Layout.fillWidth: true; placeholderText: "Chord (e.g. SUPER + SHIFT + A)" }
        Button {
            text: root.recording ? "Cancel capture" : "Record shortcut"
            onClicked: {
                root.recording = !root.recording;
                if (root.recording) capture.forceActiveFocus();
            }
        }
        Button { text: "Clear / New"; onClicked: root.clearForm() }
    }

    Item {
        id: capture
        Layout.preferredHeight: root.recording ? 26 : 0
        Layout.fillWidth: true
        visible: root.recording
        Label {
            text: inhibitor.active ? "Press desired key combination (Esc cancels)" : "Waiting for compositor shortcut inhibitor…"
            color: "#ecd4a3"
        }
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Escape) { root.recording = false; event.accepted = true; return; }
            if (!inhibitor.active) return;
            let key = "";
            if (event.key >= Qt.Key_F1 && event.key <= Qt.Key_F35)
                key = "F" + (event.key - Qt.Key_F1 + 1);
            else if (event.key >= Qt.Key_A && event.key <= Qt.Key_Z || event.key >= Qt.Key_0 && event.key <= Qt.Key_9)
                key = String.fromCharCode(event.key);
            else
                key = ({[Qt.Key_Space]: "space", [Qt.Key_Tab]: "Tab", [Qt.Key_Return]: "Return",
                    [Qt.Key_Left]: "Left", [Qt.Key_Right]: "Right", [Qt.Key_Up]: "Up", [Qt.Key_Down]: "Down",
                    [Qt.Key_Home]: "Home", [Qt.Key_End]: "End", [Qt.Key_Delete]: "Delete",
                    [Qt.Key_VolumeMute]: "XF86AudioMute", [Qt.Key_VolumeUp]: "XF86AudioRaiseVolume",
                    [Qt.Key_VolumeDown]: "XF86AudioLowerVolume"})[event.key] || "";
            if (!key) return;
            const mods = (event.modifiers & Qt.ShiftModifier ? 1 : 0) | (event.modifiers & Qt.ControlModifier ? 4 : 0)
                | (event.modifiers & Qt.AltModifier ? 8 : 0) | (event.modifiers & Qt.MetaModifier ? 64 : 0);
            input.text = root.chord(key, mods);
            root.recording = false;
            root.conflictCancelled = false;
            event.accepted = true;
        }
    }

    RowLayout {
        Layout.fillWidth: true
        TextField { id: description; Layout.fillWidth: true; placeholderText: "Action description" }
        ComboBox {
            id: dispatcherBox
            model: ["exec", "killactive", "togglefloating", "fullscreen", "centerwindow", "pin", "workspace", "movetoworkspace"]
        }
        TextField { id: submapInput; Layout.preferredWidth: 120; placeholderText: "Submap (opt)" }
    }

    TextField { id: command; Layout.fillWidth: true; placeholderText: "Command or dispatcher argument" }

    Flow {
        Layout.fillWidth: true
        spacing: 8
        Repeater {
            id: flagChecks
            model: root.flagOptions
            delegate: CheckBox { required property string modelData; text: modelData }
        }
    }

    RowLayout {
        CheckBox { id: enabledBox; text: "Enabled"; checked: true }
        CheckBox { id: duplicate; text: "Retain multiple actions" }
        Button {
            text: "Stage shortcut"
            enabled: root.complete && !root.hasConflict
            onClicked: root.stage("")
        }
        Button {
            text: "Delete override"
            enabled: root.editing !== ""
            onClicked: {
                root.settings.change("bindings", root.saved.filter(row => row.id !== root.editing));
                root.clearForm();
                root.note = "Override deletion staged";
            }
        }
    }

    Rectangle {
        visible: root.hasConflict
        Layout.fillWidth: true
        Layout.preferredHeight: conflictBox.implicitHeight + 20
        color: "#2c2218"
        radius: 8
        border.color: "#d99b43"

        ColumnLayout {
            id: conflictBox
            anchors.fill: parent
            anchors.margins: 10
            spacing: 6

            Label {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: "#ffd99c"
                text: "Conflict: " + input.text + " is already assigned to "
                    + [...root.inheritedConflicts, ...root.customConflicts].map(r => r.description || r.dispatcher).join(", ")
            }

            RowLayout {
                Layout.fillWidth: true
                TextField { id: moveTarget; Layout.fillWidth: true; placeholderText: "Destination chord if moving existing action (e.g. SUPER + ALT + K)" }
            }

            Flow {
                Layout.fillWidth: true
                spacing: 6
                Button {
                    text: "1. Replace existing"
                    enabled: root.complete
                    onClicked: root.stage("replace")
                }
                Button {
                    text: "2. Move existing"
                    enabled: root.complete && moveTarget.text.trim().length > 0 && (root.customConflicts.length + root.inheritedConflicts.length === 1)
                    onClicked: root.stage("move")
                }
                Button {
                    text: "3. Change new chord"
                    onClicked: { input.clear(); input.forceActiveFocus(); }
                }
                Button {
                    text: "4. Swap"
                    enabled: root.complete && root.editing.length > 0 && root.inheritedConflicts.length === 0 && root.customConflicts.length === 1
                    onClicked: root.stage("swap")
                }
                Button {
                    text: "5. Keep both"
                    onClicked: root.duplicate.checked = true
                }
                Button {
                    text: "6. Cancel"
                    onClicked: { root.conflictCancelled = true; root.clearForm(); }
                }
            }

            Flow {
                visible: root.suggestions.length > 0
                Layout.fillWidth: true
                spacing: 6
                Label { text: "Available alternatives:"; color: "#d8c4a6" }
                Repeater {
                    model: root.suggestions
                    delegate: Button {
                        required property string modelData
                        text: root.chord(modelData, root.mask)
                        onClicked: input.text = text
                    }
                }
            }
        }
    }

    Label { visible: root.note.length > 0; text: root.note; color: "#9bd6cc"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
}
