pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property var settings
    property var leaves: []
    property var curves: []
    readonly property string name: leaf.currentText
    readonly property var current: settings.draft?.motion[name] ?? leaves.find(entry => entry.name === name) ?? {}
    readonly property var bezier: curves.find(entry => entry.name === curve.currentText)

    function load(): void {
        settings.invoke("animations", {}, data => {
            leaves = data[0];
            curves = data[1];
        });
    }

    RowLayout {
        Button { text: "Load live animations"; enabled: !root.settings.busy; onClicked: root.load() }
        ComboBox {
            id: leaf
            Layout.fillWidth: true
            enabled: count > 0
            model: root.leaves.map(entry => entry.name).sort()
        }
    }

    GridLayout {
        visible: leaf.count > 0
        columns: 2
        Layout.fillWidth: true

        Label { text: "Speed"; color: "#e9eeee" }
        TextField { id: speed; text: root.current.speed || "3"; Layout.fillWidth: true }
        Label { text: "Curve"; color: "#e9eeee" }
        ComboBox {
            id: curve
            Layout.fillWidth: true
            model: root.curves.map(entry => entry.name).sort()
            currentIndex: Math.max(0, model.indexOf(root.current.curve || root.current.bezier || "default"))
        }
        Label { text: "Style"; color: "#e9eeee" }
        TextField { id: animationStyle; text: root.current.style ?? ""; placeholderText: "Compositor default"; Layout.fillWidth: true }
        Label { text: "Enabled"; color: "#e9eeee" }
        Switch { id: enabledSwitch; checked: root.current.enabled ?? true }
    }

    Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 54
        visible: leaf.count > 0
        color: "#25292b"
        radius: 6
        Rectangle {
            id: sample
            width: 30
            height: 30
            x: 12
            anchors.verticalCenter: parent.verticalCenter
            color: "#9bd6cc"
            radius: 4
            NumberAnimation on x {
                id: preview
                running: false
                from: 12
                to: sample.parent.width - sample.width - 12
                duration: Math.round(Math.max(80, Math.min(2000, Number(speed.text) * 100)))
                easing.type: root.bezier ? Easing.BezierSpline : Easing.Linear
                easing.bezierCurve: root.bezier ? [
                    root.bezier.X0, root.bezier.Y0, root.bezier.X1, root.bezier.Y1, 1, 1
                ] : [0, 0, 1, 1, 1, 1]
            }
        }
    }

    RowLayout {
        visible: leaf.count > 0
        Button { text: "Preview"; onClicked: preview.restart() }
        Button {
            text: "Stage animation"
            enabled: Boolean(root.name && curve.currentText && Number(speed.text) >= 0.05 && Number(speed.text) <= 100)
            onClicked: {
                const edited = root.settings.copy(root.settings.draft.motion);
                edited[root.name] = {
                    speed: Number(speed.text), curve: curve.currentText, style: animationStyle.text.trim(),
                    enabled: enabledSwitch.checked
                };
                root.settings.change("motion", edited);
            }
        }
        Button {
            text: "Reset animation"
            enabled: root.settings.draft?.motion[root.name] !== undefined
            onClicked: {
                const edited = root.settings.copy(root.settings.draft.motion);
                delete edited[root.name];
                root.settings.change("motion", edited);
            }
        }
    }
}
