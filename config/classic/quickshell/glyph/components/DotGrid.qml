import QtQuick
import qs

// Keep dots legible over both light and dark photographs.
Image {
    id: root

    property bool overWallpaper: false
    property int cell: 32
    property real dot: 1.5

    visible: Theme.state.grid
    fillMode: Image.Tile
    source: "data:image/svg+xml," + encodeURIComponent(
        `<svg xmlns="http://www.w3.org/2000/svg" width="${cell}" height="${cell}">`
        + (overWallpaper ? `<circle cx="${cell / 2}" cy="${cell / 2}" r="${root.dot + 0.5}" fill="#000" opacity=".35"/>` : "")
        + `<circle cx="${cell / 2}" cy="${cell / 2}" r="${root.dot}" fill="#${Theme.hex(overWallpaper ? Theme.fg : Theme.s2)}" opacity="${overWallpaper ? 0.5 : 1}"/>`
        + "</svg>")
}
