// SPDX-License-Identifier: GPL-3.0-or-later
//@ pragma Env QT_LOGGING_RULES=qt.qpa.wayland.textinput.warning=false
import QtQuick
import Quickshell

ShellRoot {
    id: root
    settings.watchFiles: false

    function cancelAndQuit() {
        search.cleanupSession();
        Qt.quit();
    }

    SearchService {
        id: search
        onFinished: _ok => {
            // launch's EXIT trap handles retention vs immediate cleanup
            Qt.quit();
        }
        onErrorOccurred: msg => {
            Quickshell.execDetached(["notify-send", "-a", "Circle to Search", "Error", msg]);
        }
    }

    Variants {
        model: Quickshell.screens
        SelectionOverlay {
            required property ShellScreen modelData
            targetScreen: modelData
            searchService: search
            onCloseRequested: root.cancelAndQuit()
        }
    }
}
