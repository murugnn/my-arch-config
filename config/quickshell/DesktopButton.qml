import QtQuick
import QtQuick.Controls

Button {
    id: root
    required property var colors
    palette.button: colors.surface
    palette.buttonText: colors.foreground
    palette.highlight: colors.accent
    palette.highlightedText: colors.background
    hoverEnabled: true

    background: Rectangle {
        radius: 7
        color: root.down || root.highlighted ? root.colors.accent : root.colors.surface
        border.width: root.visualFocus || root.hovered ? 1 : 0
        border.color: root.colors.accent
        opacity: root.enabled ? 1 : 0.55
    }

    contentItem: Text {
        text: root.text
        font: root.font
        color: root.down || root.highlighted ? root.colors.background : root.colors.foreground
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
}
