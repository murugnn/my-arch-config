pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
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
    readonly property string targetChord: canonical(input.text)
    readonly property var customConflicts: saved.filter(row => row.id !== editing && row.enabled
        && canonical(row.chord) === targetChord && targetChord !== "")
    readonly property var inheritedConflicts: existing.filter(row => row.source !== "cerelac-rice override"
        && (!row.submap || row.universal) && !row.flags.includes("release")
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
    readonly property var existing: settings.shortcuts
    readonly property var saved: settings.draft?.bindings ?? []
    readonly property var list: existing.filter(row => {
        const text = filter.text.trim().toLowerCase();
        return text ? [row.chord, row.description, row.argument, row.dispatcher, row.submap].join(" ").toLowerCase().includes(text)
            : !keyboardView || !selected || row.mask === mask && row.key.toLowerCase() === selected.toLowerCase();
    })

    ShortcutInhibitor {
        id: inhibitor
        window: root.window
        enabled: root.recording && root.window.visible
        onCancelled: root.recording = false
    }

    function chord(name, modifiers): string {
        return modifierNames.filter((_, index) => modifiers & (1 << index)).concat([name]).join(" + ");
    }

    function canonical(value): string {
        const parts = value.toLowerCase().split("+").map(part => part.trim());
        const key = parts.pop();
        const aliases = {mod1: "alt", mod4: "super", control: "ctrl", win: "super"};
        return key ? [...new Set(parts.map(part => aliases[part] || part))].sort().concat([key]).join("+") : "";
    }

    function stateFor(key): string {
        const low = key.toLowerCase();
        if (mask === 65 && low === "e" || mask === 64 && low === "return")
            return "Reserved";
        const assigned = existing.filter(row => row.mask === mask && row.key.toLowerCase() === low && !row.submap);
        const active = assigned.filter(row => row.enabled && !row.flags.includes("release"));
        if (active.length > 1)
            return "Multiple actions";
        if (active.length === 1)
            return "Assigned";
        if (assigned.length)
            return "Disabled or release-only";
        return "Available";
    }

    function edit(row): void {
        if (!row?.id)
            return;
        const record = saved.find(binding => binding.id === row.id);
        if (!record)
            return;
        editing = record.id;
        input.text = record.chord;
        description.text = record.description;
        command.text = record.command;
        duplicate.checked = record.duplicate;
        enabledBox.checked = record.enabled;
        note = "";
    }

    function stage(resolution): void {
        if (enabledBox.checked && inheritedConflicts.length && !duplicate.checked) {
            note = "Already assigned to " + inheritedConflicts.map(row => row.description || row.dispatcher).join(", ");
            return;
        }
        const old = saved.find(row => row.id === editing);
        const newId = editing || ("shortcut-" + Date.now().toString(36));
        let next = saved.filter(row => row.id !== newId);
        const other = customConflicts[0];
        if (enabledBox.checked && customConflicts.length && !duplicate.checked) {
            if (resolution === "replace")
                next = next.filter(row => !customConflicts.some(conflict => conflict.id === row.id));
            else if (resolution === "swap" && old && customConflicts.length === 1)
                next = next.map(row => row.id === other.id ? Object.assign({}, row, {chord: old.chord}) : row);
            else {
                note = "Already assigned to " + customConflicts.map(row => row.description).join(", ");
                return;
            }
        }
        next.push({id: newId, chord: input.text.trim(), description: description.text.trim(), command: command.text.trim(),
                   duplicate: duplicate.checked, enabled: enabledBox.checked});
        settings.change("bindings", next);
        editing = newId;
        note = "Shortcut staged. Apply to validate and save it.";
    }

    readonly property bool complete: Boolean(input.text.trim() && description.text.trim() && command.text.trim())
    readonly property bool hasConflict: enabledBox.checked && !duplicate.checked &&
        (customConflicts.length > 0 || inheritedConflicts.length > 0)
    readonly property string suggestion: rows.flat().find(key => stateFor(key) === "Available" &&
        !saved.some(row => row.enabled && canonical(row.chord) === canonical(chord(key, mask)))) ?? ""

    RowLayout {
        Button { text: root.keyboardView ? "List view" : "Keyboard view"; onClicked: root.keyboardView = !root.keyboardView }
        TextField { id: filter; Layout.fillWidth: true; placeholderText: "Search by shortcut, action, command or submap" }
        Button { text: "Refresh"; enabled: !root.settings.busy; onClicked: root.settings.loadShortcuts() }
    }

    Flow {
        Layout.fillWidth: true
        visible: root.keyboardView
        spacing: 5
        Repeater {
            model: [0, 2, 3, 6]
            delegate: Button {
                required property int modelData
                text: root.modifierNames[modelData]
                checkable: true
                checked: Boolean(root.mask & (1 << modelData))
                onClicked: root.mask ^= 1 << modelData
            }
        }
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
                        text: modelData.replace("XF86Audio", "Audio ").replace("mouse:", "M")
                        checkable: true
                        checked: root.selected === modelData
                        highlighted: status !== "Available"
                        palette.highlight: status === "Reserved" ? "#8a4f4f" : status === "Multiple actions" ? "#8b723e" : "#3c7568"
                        ToolTip.visible: hovered
                        ToolTip.text: root.chord(modelData, root.mask) + " · " + status
                        onClicked: {
                            root.selected = modelData;
                            if (!root.editing)
                                input.text = root.chord(modelData, root.mask);
                        }
                    }
                }
            }
        }
    }

    Label {
        visible: root.keyboardView && root.selected.length > 0
        color: "#e2ebeb"
        text: root.chord(root.selected, root.mask) + " · " + root.stateFor(root.selected)
    }
    ListView {
        id: assignments
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(235, Math.max(56, count * 56))
        clip: true
        model: root.list
        ScrollBar.vertical: ScrollBar {}
        delegate: ItemDelegate {
            required property var modelData
            width: assignments.width
            height: 56
            text: (modelData.description || modelData.dispatcher) + "    " + modelData.chord +
                (modelData.enabled ? "" : " · disabled") + "\n" +
                (modelData.argument || modelData.dispatcher) + " · " + (modelData.submap || "default") +
                " · " + modelData.source + (modelData.flags.length ? " · " + modelData.flags.join(", ") : "")
            onClicked: root.edit(modelData)
            ToolTip.visible: hovered
            ToolTip.text: modelData.id ? "Edit this project-owned shortcut" :
                modelData.opaque ? "Hyprland reports an internal Lua dispatcher ID. Edit this binding in its source configuration." :
                    "Edit this binding in its source configuration"
        }
    }
    Label {
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        color: "#bdc7c7"
        text: "Add and edit project shortcuts here. Existing Lua actions stay in the originating config."
    }

    RowLayout {
        TextField { id: input; Layout.fillWidth: true; placeholderText: "SUPER + SHIFT + A" }
        Button {
            text: root.recording ? "Cancel recording" : "Record shortcut"
            onClicked: {
                root.recording = !root.recording;
                if (root.recording)
                    capture.forceActiveFocus();
            }
        }
        Button {
            text: "New"
            onClicked: {
                root.editing = "";
                input.clear();
                description.clear();
                command.clear();
                duplicate.checked = false;
                enabledBox.checked = true;
            }
        }
    }
    Item {
        id: capture
        Layout.preferredHeight: root.recording ? 25 : 0
        Layout.fillWidth: true
        visible: root.recording
        Label {
            text: inhibitor.active ? "Press a shortcut or Escape to cancel" : "Waiting for the compositor to inhibit global shortcuts"
            color: "#ecd4a3"
        }
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Escape) {
                root.recording = false;
                event.accepted = true;
                return;
            }
            if (!inhibitor.active)
                return;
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
            if (!key)
                return;
            const mods = (event.modifiers & Qt.ShiftModifier ? 1 : 0) | (event.modifiers & Qt.ControlModifier ? 4 : 0)
                | (event.modifiers & Qt.AltModifier ? 8 : 0) | (event.modifiers & Qt.MetaModifier ? 64 : 0);
            input.text = root.chord(key, mods);
            root.recording = false;
            event.accepted = true;
        }
    }
    TextField { id: description; Layout.fillWidth: true; placeholderText: "Action name" }
    TextField { id: command; Layout.fillWidth: true; placeholderText: "Command to execute" }
    RowLayout {
        CheckBox { id: enabledBox; text: "Enabled"; checked: true }
        CheckBox { id: duplicate; text: "Keep both actions" }
        Button {
            text: "Stage"
            enabled: root.complete && !root.hasConflict
            onClicked: root.stage("")
        }
        Button {
            text: "Delete"
            enabled: root.editing !== ""
            onClicked: {
                root.settings.change("bindings", root.saved.filter(row => row.id !== root.editing));
                root.editing = "";
                root.note = "Deletion staged";
            }
        }
    }
    Label {
        visible: root.hasConflict
        Layout.fillWidth: true
        wrapMode: Text.WordWrap
        text: "Assigned to " + [...root.inheritedConflicts, ...root.customConflicts].map(row => row.description || row.dispatcher).join(", ")
        color: "#ecd4a3"
    }
    RowLayout {
        visible: root.hasConflict
        Button {
            text: "Replace project assignments"
            enabled: root.complete && root.inheritedConflicts.length === 0 && root.customConflicts.length > 0
            onClicked: root.stage("replace")
        }
        Button {
            text: "Swap"
            enabled: root.complete && root.editing.length > 0 && root.inheritedConflicts.length === 0 && root.customConflicts.length === 1
            onClicked: root.stage("swap")
        }
        Button {
            visible: root.suggestion.length > 0
            text: "Use " + root.chord(root.suggestion, root.mask)
            onClicked: input.text = root.chord(root.suggestion, root.mask)
        }
    }
    Label { visible: root.note.length > 0; text: root.note; color: "#9bd6cc" }
}
