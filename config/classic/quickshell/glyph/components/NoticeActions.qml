import QtQuick
import qs

Flow {
    id: root

    required property var notification
    readonly property var actions: notification?.actions?.filter(action => action.identifier !== "default") ?? []
    signal activated

    visible: actions.length > 0
    spacing: 6

    Repeater {
        model: root.actions

        Rectangle {
            id: button
            required property var modelData
            width: Math.min(root.width, label.implicitWidth + 20)
            height: 28
            radius: Theme.corner(14)
            color: click.containsMouse || activeFocus ? Theme.s3 : Theme.s1
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: label.text

            function activate() {
                root.activated();
                modelData.invoke();
            }

            Keys.onSpacePressed: activate()
            Keys.onReturnPressed: activate()
            Keys.onEnterPressed: activate()
            Accessible.onPressAction: activate()

            Lb {
                id: label
                anchors { left: parent.left; right: parent.right; margins: 10; verticalCenter: parent.verticalCenter }
                horizontalAlignment: Text.AlignHCenter
                text: button.modelData.text || button.modelData.identifier
                elide: Text.ElideRight
                px: 9
                color: Theme.fg
            }
            MouseArea {
                id: click
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: button.activate()
            }
        }
    }
}
