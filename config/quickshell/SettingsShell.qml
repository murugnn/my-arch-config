//@ pragma Env QT_QUICK_CONTROLS_STYLE=Fusion
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    SettingsWindow { id: settingsWindow }

    IpcHandler {
        target: "settings"
        function show(): void { settingsWindow.open() }
    }
}
