pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property var settings
    property var collectionFiles: []
    readonly property var bundled: settings.state?.bundledWallpapers ?? []
    readonly property var backends: settings.state?.wallpaperBackends ?? []

    FileDialog {
        id: files
        title: "Select wallpaper"
        nameFilters: ["Images (*.png *.jpg *.jpeg *.webp *.gif *.bmp *.avif)"]
        onAccepted: path.text = decodeURIComponent(selectedFile.toString().replace(/^file:\/\//, ""))
    }

    Label {
        Layout.fillWidth: true
        color: "#b7c2c4"
        text: {
            if (!root.backends.length) return "Wallpaper daemon: none detected (install awww or swww)";
            return "Wallpaper backends: " + root.backends.map(b => b.name + (b.running ? " (active)" : " (ready)")).join(", ");
        }
    }

    RowLayout {
        Layout.fillWidth: true
        TextField { id: path; placeholderText: "Wallpaper file path"; Layout.fillWidth: true }
        Button { text: "Browse"; onClicked: files.open() }
    }
    Image {
        Layout.fillWidth: true
        Layout.preferredHeight: path.text ? 150 : 0
        source: path.text ? "file://" + path.text : ""
        sourceSize: Qt.size(720, 360)
        asynchronous: true
        fillMode: Image.PreserveAspectFit
    }
    RowLayout {
        Layout.fillWidth: true
        TextField { id: monitor; placeholderText: "Output name or empty for all"; Layout.fillWidth: true }
        ComboBox { id: transition; model: ["fade", "none", "simple", "wipe", "grow", "outer", "random"] }
        CheckBox { id: syncWallust; text: "Sync Wallust"; checked: Boolean(root.settings.state?.programs.wallust) }
    }
    RowLayout {
        Button {
            text: "Set wallpaper"
            enabled: path.text.length > 0 && !root.settings.busy
            onClicked: root.settings.invoke("wallpaper", {
                path: path.text, monitor: monitor.text, transition: transition.currentText,
                syncWallust: syncWallust.checked
            }, () => root.settings.refresh())
        }
        Button {
            text: "Generate dynamic palette"
            enabled: path.text.length > 0 && Boolean(root.settings.state?.programs.wallust) && !root.settings.busy
            onClicked: root.settings.invoke("wallpaper-palette", {path: path.text}, data => {
                const themes = root.settings.copy(root.settings.draft.customThemes);
                themes["wallpaper-colors"] = data;
                root.settings.change("customThemes", themes);
                const selections = root.settings.copy(root.settings.draft.themes);
                selections[root.settings.draft.style] = "wallpaper-colors";
                root.settings.change("themes", selections);
            })
        }
    }
    ComboBox {
        Layout.fillWidth: true
        visible: count > 0
        model: root.bundled
        displayText: "Pick from local & bundled Nothing wallpapers"
        onActivated: path.text = currentText
    }
    RowLayout {
        Layout.fillWidth: true
        TextField { id: folder; Layout.fillWidth: true; placeholderText: "Wallpaper collection directory" }
        Button {
            text: "List images"
            enabled: folder.text.trim().length > 0 && !root.settings.busy
            onClicked: root.settings.invoke("wallpaper-collection", {path: folder.text}, data => root.collectionFiles = data)
        }
        Button {
            text: "Random"
            enabled: folder.text.trim().length > 0 && !root.settings.busy
            onClicked: root.settings.invoke("wallpaper-random", {
                path: folder.text, monitor: monitor.text, transition: transition.currentText
            }, data => {
                path.text = data.path;
                root.settings.refresh();
            })
        }
    }
    ComboBox {
        Layout.fillWidth: true
        visible: count > 0
        model: root.collectionFiles
        displayText: "Choose an image from collection"
        onActivated: path.text = currentText
    }
    ComboBox {
        id: history
        Layout.fillWidth: true
        visible: count > 0
        model: root.settings.state?.wallpapers ?? []
        textRole: "path"
        displayText: "Recent wallpapers"
        onActivated: {
            path.text = model[currentIndex].path;
            monitor.text = model[currentIndex].monitor;
        }
    }
}
