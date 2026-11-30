pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property var settings
    required property string section
    readonly property var draft: settings.draft
    spacing: 10

    // Window rules
    ColumnLayout {
        visible: root.section === "Windows"
        Layout.fillWidth: true
        spacing: 8
        Label { text: "Project window rules"; color: "#eff4f4"; font.pixelSize: 15; font.weight: Font.DemiBold }
        RowLayout {
            Layout.fillWidth: true
            TextField { id: wrClass; placeholderText: "Class regex (e.g. ^(kitty)$)"; Layout.fillWidth: true }
            TextField { id: wrTitle; placeholderText: "Title regex (opt)"; Layout.fillWidth: true }
            TextField { id: wrWs; placeholderText: "Workspace"; Layout.preferredWidth: 90 }
        }
        RowLayout {
            CheckBox { id: wrFloat; text: "Float" }
            CheckBox { id: wrCenter; text: "Center" }
            CheckBox { id: wrNoBlur; text: "No blur" }
            TextField { id: wrOpacity; placeholderText: "Opacity (0.9)"; Layout.preferredWidth: 110 }
            Button {
                text: "Add window rule"
                enabled: wrClass.text.trim() !== "" || wrTitle.text.trim() !== ""
                onClicked: {
                    const next = root.settings.copy(root.draft.windowRules);
                    next.push({
                        id: "wr-" + Date.now().toString(36),
                        matchClass: wrClass.text.trim(),
                        matchTitle: wrTitle.text.trim(),
                        workspace: wrWs.text.trim(),
                        float: wrFloat.checked,
                        center: wrCenter.checked,
                        noblur: wrNoBlur.checked,
                        opacity: wrOpacity.text.trim() ? Number(wrOpacity.text) : null,
                        size: "", move: "", rounding: null, enabled: true
                    });
                    root.settings.change("windowRules", next);
                    wrClass.clear(); wrTitle.clear(); wrWs.clear(); wrOpacity.clear();
                }
            }
        }
        Repeater {
            model: root.draft?.windowRules ?? []
            delegate: RowLayout {
                id: wrItem
                required property var modelData
                required property int index
                Layout.fillWidth: true
                Switch {
                    checked: wrItem.modelData.enabled
                    onToggled: {
                        const next = root.settings.copy(root.draft.windowRules);
                        next[wrItem.index].enabled = checked;
                        root.settings.change("windowRules", next);
                    }
                }
                Label {
                    Layout.fillWidth: true
                    color: "#dfe6e7"
                    text: (wrItem.modelData.matchClass || wrItem.modelData.matchTitle)
                        + (wrItem.modelData.float ? " · float" : "")
                        + (wrItem.modelData.workspace ? " · ws:" + wrItem.modelData.workspace : "")
                }
                Button {
                    text: "Remove"
                    onClicked: {
                        const next = root.settings.copy(root.draft.windowRules);
                        next.splice(wrItem.index, 1);
                        root.settings.change("windowRules", next);
                    }
                }
            }
        }
    }

    // Workspace rules
    ColumnLayout {
        visible: root.section === "Workspaces"
        Layout.fillWidth: true
        spacing: 8
        Label { text: "Project workspace rules"; color: "#eff4f4"; font.pixelSize: 15; font.weight: Font.DemiBold }
        RowLayout {
            Layout.fillWidth: true
            TextField { id: wsName; placeholderText: "Workspace (e.g. 1)"; Layout.preferredWidth: 100 }
            TextField { id: wsMon; placeholderText: "Monitor (e.g. eDP-1)"; Layout.fillWidth: true }
            ComboBox { id: wsLayout; model: ["", "dwindle", "master", "scrolling"] }
            CheckBox { id: wsDefault; text: "Default" }
            CheckBox { id: wsPersistent; text: "Persistent" }
            Button {
                text: "Add"
                enabled: wsName.text.trim() !== ""
                onClicked: {
                    const next = root.settings.copy(root.draft.workspaceRules);
                    next.push({
                        id: "ws-" + Date.now().toString(36),
                        workspace: wsName.text.trim(),
                        monitor: wsMon.text.trim(),
                        layout: wsLayout.currentText,
                        default: wsDefault.checked,
                        persistent: wsPersistent.checked,
                        enabled: true
                    });
                    root.settings.change("workspaceRules", next);
                    wsName.clear();
                }
            }
        }
        Repeater {
            model: root.draft?.workspaceRules ?? []
            delegate: RowLayout {
                id: wsItem
                required property var modelData
                required property int index
                Layout.fillWidth: true
                Switch {
                    checked: wsItem.modelData.enabled
                    onToggled: {
                        const next = root.settings.copy(root.draft.workspaceRules);
                        next[wsItem.index].enabled = checked;
                        root.settings.change("workspaceRules", next);
                    }
                }
                Label {
                    Layout.fillWidth: true
                    color: "#dfe6e7"
                    text: "WS " + wsItem.modelData.workspace
                        + (wsItem.modelData.monitor ? " → " + wsItem.modelData.monitor : "")
                        + (wsItem.modelData.layout ? " · " + wsItem.modelData.layout : "")
                }
                Button {
                    text: "Remove"
                    onClicked: {
                        const next = root.settings.copy(root.draft.workspaceRules);
                        next.splice(wsItem.index, 1);
                        root.settings.change("workspaceRules", next);
                    }
                }
            }
        }
    }

    // Gestures
    ColumnLayout {
        visible: root.section === "Gestures"
        Layout.fillWidth: true
        spacing: 8
        Label { text: "Touchpad & compositor gestures"; color: "#eff4f4"; font.pixelSize: 15; font.weight: Font.DemiBold }
        RowLayout {
            Layout.fillWidth: true
            SpinBox { id: gFingers; from: 2; to: 5; value: 3 }
            ComboBox { id: gDir; model: ["horizontal", "vertical", "left", "right", "up", "down", "pinch"] }
            TextField { id: gAction; text: "workspace"; placeholderText: "Action (workspace, close, fullscreen, float)"; Layout.fillWidth: true }
            Button {
                text: "Add gesture"
                enabled: gAction.text.trim() !== ""
                onClicked: {
                    const next = root.settings.copy(root.draft.gestures);
                    next.push({
                        id: "gest-" + Date.now().toString(36),
                        fingers: gFingers.value,
                        direction: gDir.currentText,
                        action: gAction.text.trim(),
                        enabled: true
                    });
                    root.settings.change("gestures", next);
                }
            }
        }
        Repeater {
            model: root.draft?.gestures ?? []
            delegate: RowLayout {
                id: gItem
                required property var modelData
                required property int index
                Layout.fillWidth: true
                Switch {
                    checked: gItem.modelData.enabled
                    onToggled: {
                        const next = root.settings.copy(root.draft.gestures);
                        next[gItem.index].enabled = checked;
                        root.settings.change("gestures", next);
                    }
                }
                Label {
                    Layout.fillWidth: true
                    color: "#dfe6e7"
                    text: gItem.modelData.fingers + "-finger " + gItem.modelData.direction + " → " + gItem.modelData.action
                }
                Button {
                    text: "Remove"
                    onClicked: {
                        const next = root.settings.copy(root.draft.gestures);
                        next.splice(gItem.index, 1);
                        root.settings.change("gestures", next);
                    }
                }
            }
        }
    }

    // Displays
    ColumnLayout {
        visible: root.section === "Displays"
        Layout.fillWidth: true
        spacing: 8
        Label { text: "Monitor configuration overrides"; color: "#eff4f4"; font.pixelSize: 15; font.weight: Font.DemiBold }
        RowLayout {
            Layout.fillWidth: true
            TextField { id: mOut; placeholderText: "Output (e.g. eDP-1)"; Layout.preferredWidth: 110 }
            TextField { id: mMode; text: "preferred"; placeholderText: "1920x1080@60"; Layout.fillWidth: true }
            TextField { id: mPos; text: "auto"; placeholderText: "0x0 or auto"; Layout.preferredWidth: 90 }
            TextField { id: mScale; text: "1"; placeholderText: "Scale"; Layout.preferredWidth: 70 }
            Button {
                text: "Add monitor"
                enabled: mOut.text.trim() !== ""
                onClicked: {
                    const next = root.settings.copy(root.draft.monitors);
                    next.push({
                        id: "mon-" + Date.now().toString(36),
                        output: mOut.text.trim(), mode: mMode.text.trim() || "preferred",
                        position: mPos.text.trim() || "auto", scale: mScale.text.trim() || "auto",
                        transform: 0, disabled: false, mirror: "", enabled: true
                    });
                    root.settings.change("monitors", next);
                    mOut.clear();
                }
            }
        }
        Repeater {
            model: root.draft?.monitors ?? []
            delegate: RowLayout {
                id: monItem
                required property var modelData
                required property int index
                Layout.fillWidth: true
                Switch {
                    checked: monItem.modelData.enabled
                    onToggled: {
                        const next = root.settings.copy(root.draft.monitors);
                        next[monItem.index].enabled = checked;
                        root.settings.change("monitors", next);
                    }
                }
                Label {
                    Layout.fillWidth: true
                    color: "#dfe6e7"
                    text: monItem.modelData.output + " · " + monItem.modelData.mode
                        + " @ " + monItem.modelData.position + " scale " + monItem.modelData.scale
                }
                Button {
                    text: "Remove"
                    onClicked: {
                        const next = root.settings.copy(root.draft.monitors);
                        next.splice(monItem.index, 1);
                        root.settings.change("monitors", next);
                    }
                }
            }
        }
    }

    // Startup applications
    ColumnLayout {
        visible: root.section === "Startup applications"
        Layout.fillWidth: true
        spacing: 8
        Label { text: "Project startup commands"; color: "#eff4f4"; font.pixelSize: 15; font.weight: Font.DemiBold }
        RowLayout {
            Layout.fillWidth: true
            TextField { id: stDesc; placeholderText: "Name"; Layout.preferredWidth: 160 }
            TextField { id: stCmd; placeholderText: "Command (e.g. wl-paste --watch cliphist store)"; Layout.fillWidth: true }
            Button {
                text: "Add"
                enabled: stCmd.text.trim() !== ""
                onClicked: {
                    const next = root.settings.copy(root.draft.startupApps);
                    next.push({
                        id: "start-" + Date.now().toString(36),
                        command: stCmd.text.trim(),
                        description: stDesc.text.trim() || stCmd.text.trim(),
                        enabled: true
                    });
                    root.settings.change("startupApps", next);
                    stDesc.clear(); stCmd.clear();
                }
            }
        }
        Repeater {
            model: root.draft?.startupApps ?? []
            delegate: RowLayout {
                id: stItem
                required property var modelData
                required property int index
                Layout.fillWidth: true
                Switch {
                    checked: stItem.modelData.enabled
                    onToggled: {
                        const next = root.settings.copy(root.draft.startupApps);
                        next[stItem.index].enabled = checked;
                        root.settings.change("startupApps", next);
                    }
                }
                Label { Layout.fillWidth: true; color: "#dfe6e7"; text: stItem.modelData.description + " · " + stItem.modelData.command }
                Button {
                    text: "Remove"
                    onClicked: {
                        const next = root.settings.copy(root.draft.startupApps);
                        next.splice(stItem.index, 1);
                        root.settings.change("startupApps", next);
                    }
                }
            }
        }
    }
}
