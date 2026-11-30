pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Wayland

PanelWindow {
    id: root
    required property var desktop
    implicitWidth: Math.min(485, screen?.width ?? 485)
    implicitHeight: Math.min(490, screen?.height ?? 490)
    visible: false
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "cerelac-rice-launcher"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: visible ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    color: desktop.colors.surface

    function showAt(output): void {
        screen = output;
        visible = true;
        search.clear();
        search.forceActiveFocus();
    }
    function selectCurrent(): void {
        const app = apps.model[apps.currentIndex];
        if (app) {
            visible = false;
            app.execute();
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        Label { text: "Applications"; color: root.desktop.colors.foreground; font.pixelSize: 23 }
        TextField {
            id: search
            Layout.fillWidth: true
            placeholderText: "Search applications"
            onTextChanged: apps.currentIndex = 0
            Keys.onEscapePressed: root.visible = false
            Keys.onDownPressed: apps.incrementCurrentIndex()
            Keys.onUpPressed: apps.decrementCurrentIndex()
            onAccepted: root.selectCurrent()
        }
        ListView {
            id: apps
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: {
                if (!root.visible)
                    return [];
                const match = search.text.trim().toLowerCase();
                return DesktopEntries.applications.values.filter(entry => !entry.noDisplay &&
                    (entry.name + " " + entry.genericName + " " + entry.id).toLowerCase().includes(match))
                    .sort((a, b) => a.name.localeCompare(b.name));
            }
            ScrollBar.vertical: ScrollBar {}
            delegate: ItemDelegate {
                required property int index
                required property var modelData
                width: apps.width
                highlighted: apps.currentIndex === index
                text: modelData.name
                icon.source: Quickshell.iconPath(modelData.icon, "application-x-executable")
                onClicked: {
                    apps.currentIndex = index;
                    root.selectCurrent();
                }
            }
        }
    }
}
