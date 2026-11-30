// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick

Rectangle {
    id: root

    property string mode: "circle"
    property bool busy: false
    property bool hasSelection: false

    signal modePicked(string nextMode)
    signal searchImageClicked
    signal extractTextClicked
    signal searchTextClicked
    signal translateClicked
    signal copyImageClicked
    signal saveImageClicked
    signal cancelClicked

    implicitWidth: row.implicitWidth + 24
    implicitHeight: 52
    radius: 26
    color: Qt.rgba(Settings.surfaceCard.r, Settings.surfaceCard.g, Settings.surfaceCard.b, 0.94)
    border { width: 1; color: Settings.surfaceBorder }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 6

        // Draw mode chips
        Repeater {
            model: [
                { id: "circle", label: "Circle", icon: "\u{F0766}" },
                { id: "freehand", label: "Lasso", icon: "\u{F0654}" },
                { id: "rectangle", label: "Rect", icon: "\u{F0379}" }
            ]
            delegate: ToolButton {
                required property var modelData
                iconText: modelData.icon
                labelText: modelData.label
                active: root.mode === modelData.id
                enabled: !root.busy
                onHit: root.modePicked(modelData.id)
            }
        }

        Rectangle {
            visible: root.hasSelection
            anchors.verticalCenter: parent.verticalCenter
            width: 1
            height: 24
            color: Settings.surfaceBorder
        }

        // Action buttons (visible once a region is drawn)
        ToolButton {
            visible: root.hasSelection
            iconText: "\u{F0349}"
            labelText: "Search"
            primary: true
            enabled: !root.busy
            onHit: root.searchImageClicked()
        }
        ToolButton {
            visible: root.hasSelection
            iconText: "\u{F0219}"
            labelText: "Text"
            enabled: !root.busy
            onHit: root.extractTextClicked()
        }
        ToolButton {
            visible: root.hasSelection
            iconText: "\u{F0349}"
            labelText: "Web"
            enabled: !root.busy
            onHit: root.searchTextClicked()
        }
        ToolButton {
            visible: root.hasSelection
            iconText: "\u{F05CA}"
            labelText: "Translate"
            enabled: !root.busy
            onHit: root.translateClicked()
        }
        ToolButton {
            visible: root.hasSelection
            iconText: "\u{F018F}"
            labelText: "Copy"
            enabled: !root.busy
            onHit: root.copyImageClicked()
        }
        ToolButton {
            visible: root.hasSelection
            iconText: "\u{F0193}"
            labelText: "Save"
            enabled: !root.busy
            onHit: root.saveImageClicked()
        }
        ToolButton {
            iconText: "\u{F0156}"
            labelText: "Cancel"
            enabled: !root.busy
            onHit: root.cancelClicked()
        }
    }

    component ToolButton: Rectangle {
        id: btn
        property string iconText: ""
        property string labelText: ""
        property bool active: false
        property bool primary: false
        property bool enabled: true
        signal hit

        implicitWidth: inner.implicitWidth + 18
        implicitHeight: 36
        radius: 18
        color: primary ? Settings.effectiveOutline
            : active ? Qt.rgba(Settings.effectiveOutline.r, Settings.effectiveOutline.g, Settings.effectiveOutline.b, 0.24)
            : hov.hovered ? Qt.rgba(Settings.surfaceFg.r, Settings.surfaceFg.g, Settings.surfaceFg.b, 0.10)
            : "transparent"
        border {
            width: active && !primary ? 1 : 0
            color: Settings.effectiveOutline
        }
        opacity: enabled ? 1.0 : 0.45

        Row {
            id: inner
            anchors.centerIn: parent
            spacing: 6
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: btn.iconText
                font { family: Settings.iconFont; pixelSize: 14 }
                color: btn.primary ? Settings.surfaceBg : Settings.surfaceFg
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: btn.labelText
                font { family: Settings.uiFont; pixelSize: 12; weight: btn.primary ? Font.DemiBold : Font.Medium }
                color: btn.primary ? Settings.surfaceBg : Settings.surfaceFg
            }
        }

        HoverHandler { id: hov; cursorShape: Qt.PointingHandCursor }
        TapHandler { enabled: btn.enabled; onTapped: btn.hit() }
    }
}
