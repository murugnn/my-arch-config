import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

ColumnLayout {
    id: root
    required property var settings
    property var collectionFiles: []

    FileDialog {
        id: files
        title: "Select wallpaper"
        nameFilters: ["Images (*.png *.jpg *.jpeg *.webp *.gif *.bmp *.avif)"]
        onAccepted: path.text = decodeURIComponent(selectedFile.toString().replace(/^file:\/\//, ""))
    }
    RowLayout {
        Layout.fillWidth: true
        TextField { id: path; placeholderText: "Wallpaper file path"; Layout.fillWidth: true }
        Button { text: "Browse"; onClicked: files.open() }
    }
    Image {
        Layout.fillWidth: true
        Layout.preferredHeight: path.text ? 145 : 0
        source: path.text ? "file://" + path.text : ""
        sourceSize: Qt.size(720, 360)
        asynchronous: true
        fillMode: Image.PreserveAspectFit
    }
    RowLayout {
        TextField { id: monitor; placeholderText: "Output name or all outputs" }
        ComboBox { id: transition; model: ["fade", "none", "simple", "wipe", "grow", "outer", "random"] }
    }
    RowLayout {
        Button {
            text: "Set wallpaper"
            enabled: path.text.length > 0 && !root.settings.busy
            onClicked: root.settings.invoke("wallpaper", {
                path: path.text, monitor: monitor.text, transition: transition.currentText
            }, () => root.settings.refresh())
        }
        Button {
            text: "Generate Wallust theme"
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
        displayText: "Choose an image from the collection"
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
