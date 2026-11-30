// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import Quickshell
import Quickshell.Wayland

PanelWindow {
    id: root

    required property ShellScreen targetScreen
    required property var searchService
    signal closeRequested

    readonly property string safeMonitorName: ((targetScreen && targetScreen.name) ? targetScreen.name : "default").replace(/[^A-Za-z0-9_.-]/g, "_")
    readonly property string frameUrl: {
        const sdir = Settings.sessionDir;
        if (!sdir) return "";
        return "file://" + sdir + "/full-" + safeMonitorName + ".png";
    }

    property real reveal: 0.0
    Behavior on reveal {
        enabled: Settings.animMs > 0
        NumberAnimation { duration: Settings.animMs; easing.type: Easing.OutCubic }
    }

    NumberAnimation on glowPhase {
        running: Settings.animMs > 0 && (canvas.drawing || canvas.hasSelection)
        from: 0; to: 1; duration: 1800; loops: Animation.Infinite
    }
    property real glowPhase: 0.0

    screen: targetScreen
    visible: true
    anchors { left: true; right: true; top: true; bottom: true }
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
    WlrLayershell.namespace: "circle-to-search"

    Component.onCompleted: {
        reveal = 1.0;
        focusRoot.forceActiveFocus();
    }

    function runAction(kind) {
        if (!canvas.hasSelection || searchService.busy) return;
        const dpr = (targetScreen && targetScreen.devicePixelRatio) ? targetScreen.devicePixelRatio : 1;
        const imgW = bgImage.sourceSize.width > 0 ? bgImage.sourceSize.width : Math.round(root.width * dpr);
        const imgH = bgImage.sourceSize.height > 0 ? bgImage.sourceSize.height : Math.round(root.height * dpr);
        const pts = canvas.lassoPoints.map(p => ({ x: p.x, y: p.y }));
        if (kind === "searchImage") {
            searchService.searchImage(bgImage.localPath, canvas.selectionRect, imgW, imgH, root.width, root.height, canvas.mode, pts);
        } else if (kind === "extractText") {
            searchService.extractText(bgImage.localPath, canvas.selectionRect, imgW, imgH, root.width, root.height, canvas.mode, pts, "copy");
        } else if (kind === "searchText") {
            searchService.extractText(bgImage.localPath, canvas.selectionRect, imgW, imgH, root.width, root.height, canvas.mode, pts, "search");
        } else if (kind === "translate") {
            searchService.extractText(bgImage.localPath, canvas.selectionRect, imgW, imgH, root.width, root.height, canvas.mode, pts, "translate");
        } else if (kind === "copyImage") {
            searchService.copyImage(bgImage.localPath, canvas.selectionRect, imgW, imgH, root.width, root.height, canvas.mode, pts);
        } else if (kind === "saveImage") {
            searchService.saveImage(bgImage.localPath, canvas.selectionRect, imgW, imgH, root.width, root.height, canvas.mode, pts);
        }
    }

    FocusScope {
        id: focusRoot
        anchors.fill: parent
        focus: true

        Keys.onPressed: e => {
            if (e.key === Qt.Key_Escape) {
                root.closeRequested();
            } else if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && canvas.hasSelection) {
                root.runAction("searchImage");
            } else if (e.key === Qt.Key_1) {
                canvas.mode = "circle";
            } else if (e.key === Qt.Key_2) {
                canvas.mode = "freehand";
            } else if (e.key === Qt.Key_3) {
                canvas.mode = "rectangle";
            } else if (e.key === Qt.Key_Tab) {
                const order = ["circle", "freehand", "rectangle"];
                canvas.mode = order[(order.indexOf(canvas.mode) + 1) % order.length];
            } else {
                return;
            }
            e.accepted = true;
        }

        // Frozen screenshot frame captured prior to displaying this overlay
        Image {
            id: bgImage
            readonly property string localPath: Settings.sessionDir + "/full-" + root.safeMonitorName + ".png"
            anchors.fill: parent
            source: root.frameUrl
            fillMode: Image.Stretch
            asynchronous: false
            cache: false
            smooth: false
        }

        SelectionCanvas {
            id: canvas
            anchors.fill: parent
            reveal: root.reveal
            glowPhase: root.glowPhase
            onSelectionFinished: shiftHeld => {
                if (Settings.autoSearch && !shiftHeld) {
                    root.runAction("searchImage");
                }
            }
        }

        // Compact dimension pill near active selection
        Rectangle {
            visible: canvas.drawing || canvas.hasSelection
            x: Math.max(12, Math.min(root.width - width - 12, canvas.selX))
            y: canvas.selY > 40 ? canvas.selY - height - 8 : canvas.selY + 10
            width: dimText.implicitWidth + 18
            height: 26
            radius: 13
            color: Qt.rgba(Settings.surfaceCard.r, Settings.surfaceCard.g, Settings.surfaceCard.b, 0.9)
            border { width: 1; color: Settings.surfaceBorder }

            Text {
                id: dimText
                anchors.centerIn: parent
                readonly property real scaleFactor: bgImage.sourceSize.width > 0 ? (bgImage.sourceSize.width / Math.max(1, root.width)) : 1
                text: `${Math.round(canvas.selW * scaleFactor)} × ${Math.round(canvas.selH * scaleFactor)}`
                font { family: Settings.monoFont; pixelSize: 11 }
                color: Settings.surfaceFg
            }
        }

        // Floating Circle-to-Search Action Toolbar
        ActionToolbar {
            id: toolbar
            visible: Settings.showToolbar && (canvas.hasSelection || !canvas.drawing)
            opacity: root.reveal
            mode: canvas.mode
            busy: searchService.busy
            hasSelection: canvas.hasSelection
            x: Math.max(16, Math.min(root.width - width - 16,
                canvas.hasSelection ? (canvas.selX + canvas.selW / 2 - width / 2) : (root.width / 2 - width / 2)))
            y: canvas.hasSelection
                ? (canvas.selY + canvas.selH + height + 24 <= root.height ? canvas.selY + canvas.selH + 14 : Math.max(16, canvas.selY - height - 14))
                : (root.height - height - 34)

            onModePicked: nextMode => canvas.mode = nextMode
            onSearchImageClicked: root.runAction("searchImage")
            onExtractTextClicked: root.runAction("extractText")
            onSearchTextClicked: root.runAction("searchText")
            onTranslateClicked: root.runAction("translate")
            onCopyImageClicked: root.runAction("copyImage")
            onSaveImageClicked: root.runAction("saveImage")
            onCancelClicked: root.closeRequested()
        }

        // Subtle status hint when idle
        Rectangle {
            visible: !canvas.hasSelection && !canvas.drawing
            anchors { horizontalCenter: parent.horizontalCenter; bottom: toolbar.top; bottomMargin: 12 }
            width: hintText.implicitWidth + 24
            height: 28
            radius: 14
            opacity: 0.88 * root.reveal
            color: Qt.rgba(Settings.surfaceCard.r, Settings.surfaceCard.g, Settings.surfaceCard.b, 0.86)
            border { width: 1; color: Settings.surfaceBorder }

            Text {
                id: hintText
                anchors.centerIn: parent
                text: Settings.autoSearch
                    ? "Circle or draw to search with Google Lens · Right-click clears · Esc cancels"
                    : "Circle or draw to select · Click Search or press Enter · Esc cancels"
                font { family: Settings.uiFont; pixelSize: 12 }
                color: Settings.surfaceMuted
            }
        }
    }
}
