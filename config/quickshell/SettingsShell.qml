//@ pragma Env QT_QUICK_CONTROLS_STYLE=Fusion
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    SettingsWindow { id: settingsWindow }

    IpcHandler {
        target: "settings"
        function openWindow(): void { settingsWindow.open() }
        function hide(): void { settingsWindow.visible = false }
        function shown(): bool { return settingsWindow.visible }
    }
}
