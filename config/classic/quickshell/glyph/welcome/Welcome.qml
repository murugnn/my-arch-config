import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs
import qs.components
import "../prefs"

PanelWindow {
    id: root

    property var entries: []
    property string status: ""
    readonly property var matches: {
        const words = search.text.toLowerCase().trim().split(/[\s+]+/).filter(Boolean);
        return entries.filter(entry => words.every(word => entry.searchText.includes(word)));
    }

    function toggle(targetScreen) {
        if (visible && screen === targetScreen) close();
        else open(targetScreen);
    }

    function open(targetScreen) {
        screen = targetScreen;
        search.clear();
        grid.positionViewAtBeginning();
        if (!binds.running) {
            entries = [];
            status = "Loading shortcuts…";
            binds.running = true;
        }
        visible = true;
        search.forceActiveFocus();
    }

    function close() { visible = false; }

    function decode(bind) {
        const modifiers = ["Shift", "Caps", "Ctrl", "Alt", "Mod2", "Mod3", "Super", "Mod5"];
        const keyNames = {
            "mouse:272": "Left click", "mouse:273": "Right click", "mouse:274": "Middle click",
            "mouse_up": "Scroll up", "mouse_down": "Scroll down",
            "switch:on:Lid Switch": "Lid closes", "switch:off:Lid Switch": "Lid opens"
        };
        const keys = modifiers.filter((_, bit) => bind.modmask & (1 << bit));
        const key = keyNames[bind.key] ?? (bind.key || (bind.keycode ? `Keycode ${bind.keycode}` : "Any key"));
        keys.push(key);
        const chord = keys.join(" + ");
        const dispatcher = /^HL\.Dispatcher\(([^)]+)\)$/.exec(bind.dispatcher)?.[1];
        const action = bind.description || dispatcher || "No description";
        const details = [bind.submap, bind.release ? "On release" : ""].filter(Boolean).join(" · ");
        return { chord, action, details, searchText: `${chord} ${bind.key} ${action} ${details}`.toLowerCase() };
    }

    visible: false
    anchors { left: true; right: true; top: true; bottom: true }
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
    WlrLayershell.namespace: "glyph-keybinds"

    Process {
        id: binds
        command: ["hyprctl", "-j", "binds"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const rows = JSON.parse(text);
                    root.entries = rows.map(root.decode);
                    root.status = rows.length ? "" : "No shortcuts registered.";
                } catch (error) {
                    root.entries = [];
                    root.status = "Couldn't read Hyprland shortcuts.";
                }
            }
        }
        onExited: code => {
            if (code !== 0) root.status = "Couldn't read Hyprland shortcuts.";
        }
    }

    Rectangle {
        anchors.fill: parent
        color: Theme.scrim
        TapHandler { onTapped: root.close() }
    }

    Stage {
        FocusScope {
            id: card
            anchors.centerIn: parent
            width: Math.min(1120, parent.width - 48)
            height: Math.min(800, parent.height - 48)
            Keys.onEscapePressed: root.close()
            Keys.onPressed: event => {
                if (event.key !== Qt.Key_PageDown && event.key !== Qt.Key_PageUp) return;
                const delta = event.key === Qt.Key_PageDown ? grid.height : -grid.height;
                grid.contentY = Math.max(0, Math.min(grid.contentHeight - grid.height, grid.contentY + delta));
                event.accepted = true;
            }

            Rectangle {
                anchors.fill: parent
                radius: Theme.corner(44)
                color: Theme.s1
                border { width: 1; color: Theme.s2 }
                MouseArea { anchors.fill: parent }
            }

            Row {
                id: heading
                anchors { top: parent.top; left: parent.left; margins: 40 }
                spacing: 20
                Ring { width: 64; height: 64; n: 16; dot: 4; f: 1 }
                Num {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Keyboard shortcuts"
                    font.pixelSize: card.width < 650 ? 32 : 44
                }
            }

            Rectangle {
                id: field
                anchors { left: parent.left; right: parent.right; top: heading.bottom; leftMargin: 40; rightMargin: 40; topMargin: 24 }
                height: 50
                radius: Theme.corner(22)
                color: Theme.s2
                border { width: search.activeFocus ? 1 : 0; color: Theme.grey }
                Lb {
                    anchors { left: parent.left; leftMargin: 16; verticalCenter: parent.verticalCenter }
                    text: "Search shortcuts"
                    visible: !search.text
                }
                TextInput {
                    id: search
                    anchors { left: parent.left; right: parent.right; margins: 16; verticalCenter: parent.verticalCenter }
                    color: Theme.fg
                    font { family: Theme.ui; pixelSize: 17 }
                    clip: true
                    selectByMouse: true
                    Accessible.name: "Search shortcuts"
                    onTextChanged: grid.positionViewAtBeginning()
                }
            }

            GridView {
                id: grid
                anchors {
                    top: field.bottom; bottom: footer.top; left: field.left; right: field.right
                    topMargin: 16; bottomMargin: 12
                }
                clip: true
                cellWidth: Math.floor(width / (width >= 760 ? 2 : 1))
                cellHeight: 58
                boundsBehavior: Flickable.StopAtBounds
                model: root.matches
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                delegate: Item {
                    id: row
                    required property var modelData
                    width: grid.cellWidth - 14
                    height: grid.cellHeight
                    Rectangle {
                        id: keycap
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.min(cap.implicitWidth + 20, parent.width * 0.54)
                        height: 34
                        radius: Theme.corner(16)
                        color: Theme.s2
                        Lb {
                            id: cap
                            anchors { left: parent.left; right: parent.right; margins: 10; verticalCenter: parent.verticalCenter }
                            horizontalAlignment: Text.AlignHCenter
                            text: row.modelData.chord
                            elide: Text.ElideRight
                            px: 10
                            color: Theme.fg
                        }
                    }
                    Column {
                        anchors { left: keycap.right; leftMargin: 12; right: parent.right; verticalCenter: parent.verticalCenter }
                        spacing: 3
                        Text {
                            width: parent.width
                            text: row.modelData.action
                            textFormat: Text.PlainText
                            font { family: Theme.ui; pixelSize: 16 }
                            color: Theme.fg
                            wrapMode: Text.Wrap
                            maximumLineCount: row.modelData.details ? 1 : 2
                            elide: Text.ElideRight
                        }
                        Lb {
                            width: parent.width
                            text: row.modelData.details
                            visible: text.length > 0
                            elide: Text.ElideRight
                            px: 9
                        }
                    }
                }
            }

            Lb {
                anchors.centerIn: grid
                visible: grid.count === 0
                text: root.status || "No matching shortcuts"
            }

            Item {
                id: footer
                anchors { left: field.left; right: field.right; bottom: parent.bottom; bottomMargin: 32 }
                height: 64
                Lb {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: root.entries.length > 0
                    text: search.text.trim()
                        ? `${grid.count} of ${root.entries.length} shortcuts`
                        : `${root.entries.length} shortcuts`
                }
                Act { anchors.right: parent.right; icon: "\u{F0156}"; text: "close"; onHit: root.close() }
            }
        }
    }
}
