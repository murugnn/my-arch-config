import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs
import qs.components

PanelWindow {
    id: root

    property int mode: 0
    property int sel: 0
    readonly property var modes: ["apps", "run", "windows", "calc"]
    readonly property string query: input.text
    property var uses: ({})

    function icon(name) {
        return Quickshell.iconPath(name || "application-x-executable", "application-x-executable");
    }

    // Applications from DesktopEntries, debounced while populating
    property var apps: []
    Timer {
        id: appsT
        interval: 250
        running: true
        onTriggered: root.apps = DesktopEntries.applications.values.filter(e => !e.noDisplay).map(e => ({
            id: e.id,
            name: e.name,
            src: root.icon(e.icon),
            extra: `${e.id} ${e.genericName} ${(e.keywords ?? []).join(" ")}`.toLowerCase(),
            run: () => e.execute()
        })).sort((a, b) => a.name.localeCompare(b.name))
    }
    Connections {
        target: DesktopEntries.applications
        function onValuesChanged() { appsT.restart(); }
    }

    function iconForClass(cls) {
        const c = (cls ?? "").toLowerCase();
        if (!c) return root.icon("application-x-executable");
        const found = apps.find(a =>
            a.id.toLowerCase() === c
            || a.id.toLowerCase().endsWith("." + c)
            || a.name.toLowerCase() === c
        );
        return found ? found.src : root.icon(c);
    }

    // PATH executables for RUN mode (cached)
    property var pathBins: []
    Process {
        id: binsProc
        command: ["sh", "-c", "IFS=:; for d in $PATH; do [ -d \"$d\" ] && ls -1 \"$d\" 2>/dev/null; done | sort -u"]
        stdout: StdioCollector {
            onStreamFinished: {
                const lines = text.trim().split("\n").filter(Boolean);
                root.pathBins = lines.map(cmd => ({
                    name: cmd,
                    glyph: "\u{F018D}",
                    extra: cmd.toLowerCase(),
                    run: () => Quickshell.execDetached(["sh", "-c", cmd])
                }));
            }
        }
    }

    // Open windows from hyprctl clients -j for WINDOWS mode
    property var winItems: []
    Process {
        id: winProc
        command: ["hyprctl", "clients", "-j"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const list = JSON.parse(text).filter(w => w.mapped && !w.hidden);
                    root.winItems = list.map(w => {
                        const cls = w.class || w.initialClass || "window";
                        const title = w.title || cls;
                        const ws = w.workspace?.name ? `ws ${w.workspace.name}` : "";
                        const addr = w.address;
                        return {
                            name: title,
                            src: root.iconForClass(cls),
                            extra: `${cls} ${title} ${ws}`.toLowerCase(),
                            run: () => Quickshell.execDetached(["hyprctl", "dispatch", "focuswindow", `address:${addr}`])
                        };
                    });
                } catch (e) {
                    root.winItems = [];
                }
            }
        }
    }

    function match(s, q) {
        if (!q) return { score: 1, hl: [] };
        const l = s.toLowerCase(), hl = [], at = l.indexOf(q);
        if (at >= 0) {
            for (let k = 0; k < q.length; k++) hl.push(at + k);
            return { score: (at === 0 ? 100 : 50) - at, hl };
        }
        let i = 0;
        for (const c of q) {
            i = l.indexOf(c, i);
            if (i < 0) return null;
            hl.push(i++);
        }
        return { score: 10, hl };
    }

    function filter(src, q) {
        const out = [];
        for (const it of src) {
            const m = match(it.name, q);
            if (m) out.push(Object.assign({}, it, { hl: m.hl, score: m.score }));
            else if (it.extra.includes(q)) out.push(Object.assign({}, it, { hl: [], score: 1 }));
        }
        return out.sort((a, b) => b.score - a.score || (uses[b.id] ?? 0) - (uses[a.id] ?? 0));
    }

    readonly property var blocks: {
        const q = query.trim();
        const ql = q.toLowerCase();
        let b;
        if (mode === 3) {
            b = [];
        } else if (mode === 1) {
            const matched = ql ? filter(pathBins, ql).slice(0, 60) : pathBins.slice(0, 48);
            const items = q
                ? [{
                    name: `Run: ${q}`,
                    glyph: "\u{F018D}",
                    hl: [],
                    run: () => Quickshell.execDetached(["sh", "-c", q])
                }].concat(matched.filter(m => m.name !== q))
                : matched;
            b = [{ head: "commands", sub: String(pathBins.length), items }];
        } else if (mode === 2) {
            const r = ql ? filter(winItems, ql) : winItems;
            b = [{ head: "windows", sub: String(r.length), items: r }];
        } else if (ql) {
            const r = filter(apps, ql);
            b = [{ head: "results", sub: String(r.length), items: r }];
        } else {
            const recent = apps.filter(a => uses[a.id]).sort((a, b) => uses[b.id] - uses[a.id]).slice(0, 6);
            b = (recent.length ? [{ head: "recent", items: recent }] : []).concat([
                { head: "all apps", sub: String(apps.length), all: true, items: apps }
            ]);
        }
        let row = 0, k = 0;
        for (const x of b) {
            x.items = x.items.map((it, i) => Object.assign({}, it, { row: row + Math.floor(i / 6), col: i % 6, k: k++ }));
            row += Math.ceil(x.items.length / 6);
        }
        return b;
    }

    readonly property var flat: blocks.reduce((a, x) => a.concat(x.items), [])
    readonly property var cur: flat[sel] ?? null

    property bool shown: false
    property real t: shown ? 1 : 0
    Behavior on t {
        NumberAnimation {
            duration: Theme.t
            easing.type: Easing.BezierSpline
            easing.bezierCurve: Theme.glide
        }
    }

    function openMode(m) {
        input.text = "";
        mode = Math.max(0, Math.min(3, m));
        sel = 0;
        flick.contentY = 0;
        if (mode === 1 && !pathBins.length) binsProc.running = true;
        if (mode === 2) winProc.running = true;
        shown = true;
        input.forceActiveFocus();
    }
    function open() { openMode(0); }
    function close() { shown = false; }
    function toggle() { shown ? close() : open(); }

    function move(dr, dc) {
        if (!flat.length) return;
        if (dc) {
            sel = (sel + dc + flat.length) % flat.length;
            return;
        }
        const c = cur;
        if (!c) return;
        const row = flat.filter(x => x.row === c.row + dr);
        if (row.length) sel = row.reduce((a, x) => Math.abs(x.col - c.col) < Math.abs(a.col - c.col) ? x : a).k;
    }

    function launch() {
        if (!shown) return;
        if (mode === 3) {
            if (calcOut) Quickshell.execDetached(["wl-copy", "--", calcOut]);
            return close();
        }
        const it = cur;
        if (!it) return;
        close();
        if (it.id) {
            uses = Object.assign({}, uses, { [it.id]: (uses[it.id] ?? 0) + 1 });
            usesFile.setText(JSON.stringify(uses));
        }
        it.run();
    }

    FileView {
        id: usesFile
        path: Quickshell.statePath("glyph-launcher-uses.json")
        printErrors: false
        onLoaded: try { root.uses = JSON.parse(text()); } catch (e) {}
    }

    property string calcOut: ""
    Process {
        id: calc
        stdout: StdioCollector { onStreamFinished: root.calcOut = text.trim() }
    }
    onQueryChanged: {
        sel = 0;
        if (mode === 3 && query.trim()) calc.exec(["qalc", "-t", query]);
        else calcOut = "";
    }
    onModeChanged: {
        sel = 0;
        flick.contentY = 0;
        if (mode === 1 && !pathBins.length) binsProc.running = true;
        if (mode === 2) winProc.running = true;
        if (mode === 3) queryChanged();
    }
    onFlatChanged: sel = Math.max(0, Math.min(sel, flat.length - 1))
    onVisibleChanged: if (visible) input.forceActiveFocus()

    visible: t > 0
    anchors { left: true; right: true; top: true; bottom: true }
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: shown ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    WlrLayershell.namespace: "glyph-launcher"

    MouseArea {
        anchors.fill: parent
        onClicked: root.close()
    }

    Stage {
        id: stage

        Rectangle {
            id: panel
            x: (stage.width - width) / 2
            y: 120 + 24 * (1 - root.t)
            width: 860
            height: Math.min(stage.height - 240, Math.max(260, 30 + 66 + 20 + body.height + 34))
            opacity: root.t
            radius: Theme.corner(44)
            color: Theme.s1
            border { width: 1; color: Theme.s2 }
            MouseArea { anchors.fill: parent }

            Rectangle {
                id: search
                x: 34
                y: 30
                width: parent.width - 68
                height: 66
                radius: Theme.corner(33)
                color: Theme.s2

                Icon {
                    id: lens
                    x: 24
                    anchors.verticalCenter: parent.verticalCenter
                    text: "\u{F0349}"
                    color: Theme.grey
                    font.pixelSize: 22
                }
                TextInput {
                    id: input
                    anchors {
                        left: lens.right
                        leftMargin: 16
                        right: chips.left
                        rightMargin: 12
                        verticalCenter: parent.verticalCenter
                    }
                    font { family: Theme.ui; pixelSize: 21 }
                    color: Theme.fg
                    selectionColor: Theme.s3
                    clip: true
                    cursorDelegate: Rectangle {
                        width: 2
                        color: Theme.accent
                        Timer {
                            running: input.activeFocus
                            interval: 500
                            repeat: true
                            onTriggered: parent.opacity = 1 - parent.opacity
                        }
                    }
                    Text {
                        visible: !input.text
                        x: 6
                        text: [
                            "Search apps, files, commands",
                            "Run shell command...",
                            "Switch open window...",
                            "2 + 2, 20 usd to eur..."
                        ][root.mode]
                        font: input.font
                        color: Theme.mute
                    }
                    Keys.onPressed: e => {
                        if (e.key === Qt.Key_Escape) root.close();
                        else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) root.launch();
                        else if (e.key === Qt.Key_Tab) root.mode = (root.mode + 1) % 4;
                        else if (e.key === Qt.Key_Backtab) root.mode = (root.mode + 3) % 4;
                        else if (e.key === Qt.Key_Down) root.move(1, 0);
                        else if (e.key === Qt.Key_Up) root.move(-1, 0);
                        else if (e.key === Qt.Key_Right && (!input.text || input.cursorPosition === input.text.length) && root.flat.length) root.move(0, 1);
                        else if (e.key === Qt.Key_Left && (!input.text || input.cursorPosition === 0) && root.flat.length) root.move(0, -1);
                        else return;
                        e.accepted = true;
                    }
                }
                Row {
                    id: chips
                    anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                    spacing: 6
                    Repeater {
                        model: root.modes
                        Rectangle {
                            required property string modelData
                            required property int index
                            width: chip.width + 30
                            height: chip.height + 20
                            radius: height / 2
                            color: root.mode === index ? Theme.fg : "transparent"
                            Lb {
                                id: chip
                                anchors.centerIn: parent
                                text: parent.modelData
                                px: 11
                                color: root.mode === parent.index ? Theme.ink : Theme.grey
                            }
                            TapHandler {
                                onTapped: {
                                    root.mode = parent.index;
                                    input.forceActiveFocus();
                                }
                            }
                        }
                    }
                }
            }

            Flickable {
                id: flick
                anchors {
                    left: parent.left
                    right: parent.right
                    top: search.bottom
                    bottom: parent.bottom
                    topMargin: 20
                    leftMargin: 34
                    rightMargin: 34
                    bottomMargin: 34
                }
                contentHeight: body.height
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                function ensure(y, h) {
                    if (y < contentY) contentY = Math.max(0, y);
                    else if (y + h > contentY + height) contentY = y + h - height;
                }

                Column {
                    id: body
                    width: flick.width

                    Column {
                        visible: root.mode === 3
                        topPadding: 10
                        spacing: 10
                        Lb { text: root.calcOut ? "↵ copy" : "qalc" }
                        Num {
                            width: body.width
                            elide: Text.ElideRight
                            text: root.calcOut || "—"
                            font.pixelSize: 96
                        }
                    }

                    Repeater {
                        id: blockRep
                        model: root.blocks.length

                        Column {
                            id: block
                            required property int index
                            readonly property var modelData: root.blocks[index] ?? ({ head: "", items: [] })
                            readonly property Item g: grid
                            width: body.width
                            topPadding: index ? 30 : 10

                            Row {
                                spacing: 14
                                bottomPadding: 18
                                Num {
                                    visible: !!block.modelData.all
                                    anchors.baseline: blab.baseline
                                    text: root.range
                                    font.pixelSize: 34
                                }
                                Lb {
                                    id: blab
                                    text: block.modelData.head + (block.modelData.sub ? ` · ${block.modelData.sub}` : "")
                                }
                            }
                            Grid {
                                id: grid
                                columns: 6
                                rowSpacing: 22
                                Repeater {
                                    model: block.modelData.items.length
                                    Cell { items: block.modelData.items; gy: block.y + grid.y }
                                }
                            }
                        }
                    }
                }
            }

            Column {
                visible: root.mode === 0 && !root.query && !!root.allGrid
                anchors { right: parent.right; rightMargin: 12; top: parent.top; topMargin: 130 }
                spacing: 3
                Repeater {
                    model: [..."ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
                    Text {
                        required property string modelData
                        width: 12
                        horizontalAlignment: Text.AlignHCenter
                        text: modelData
                        font { family: Theme.mono; pixelSize: 10 }
                        color: root.range.includes(modelData) ? Theme.fg : Theme.mute
                        TapHandler { onTapped: root.jump(parent.modelData) }
                    }
                }
            }
        }
    }

    readonly property var allItems: blocks.find(b => b.all)?.items ?? []
    readonly property Item allGrid: {
        const i = blocks.findIndex(b => b.all);
        return blockRep.count > i && i >= 0 ? blockRep.itemAt(i)?.g ?? null : null;
    }
    readonly property string range: {
        if (!allGrid || !allItems.length) return "";
        const top = allGrid.mapToItem(body, 0, 0).y, rh = 88 + 10 + 20 + 22;
        const r0 = Math.max(0, Math.floor((flick.contentY - top) / rh));
        const r1 = Math.floor((flick.contentY + flick.height - top) / rh);
        const seen = allItems.slice(r0 * 6, (r1 + 1) * 6).map(a => (a.name[0] ?? "").toUpperCase()).filter(Boolean);
        return seen.length ? (seen[0] === seen[seen.length - 1] ? seen[0] : `${seen[0]}–${seen[seen.length - 1]}`) : "";
    }
    function jump(l) {
        const i = allItems.findIndex(a => (a.name[0] ?? "").toUpperCase() >= l);
        if (i < 0) return;
        sel = allItems[i].k;
        flick.contentY = Math.min(
            Math.max(0, flick.contentHeight - flick.height),
            allGrid.mapToItem(body, 0, 0).y + Math.floor(i / 6) * (88 + 10 + 20 + 22)
        );
    }

    component Cell: Column {
        id: cell
        required property int index
        property var items: []
        readonly property var modelData: items[index] ?? ({ name: "", hl: [] })
        readonly property bool on: root.sel === modelData.k
        property real gy
        readonly property bool near: gy + y < flick.contentY + flick.height + 140 && gy + y + height > flick.contentY - 140
        width: body.width / 6
        height: 88 + spacing + label.implicitHeight
        spacing: 10
        onOnChanged: if (on) flick.ensure(mapToItem(body, 0, 0).y - 8, height + 8)

        Rectangle {
            id: disc
            visible: cell.near
            anchors.horizontalCenter: parent.horizontalCenter
            width: 88
            height: 88
            radius: 44
            color: cell.on ? Theme.fg : Theme.s2

            Icon {
                anchors.centerIn: parent
                visible: !!cell.modelData.glyph
                text: cell.modelData.glyph ?? ""
                font.pixelSize: 28
                color: cell.on ? Theme.ink : Theme.fg
            }

            Image {
                anchors.centerIn: parent
                visible: !cell.modelData.glyph && status === Image.Ready
                width: 44
                height: 44
                source: cell.near && !cell.modelData.glyph ? (cell.modelData.src ?? "") : ""
                sourceSize: Qt.size(44, 44)
                asynchronous: true
                retainWhileLoading: true
                layer.enabled: cell.near && !cell.modelData.glyph
                layer.effect: Dm { step: 2.5 }
            }
            TapHandler {
                onTapped: {
                    root.sel = cell.modelData.k;
                    root.launch();
                }
            }
            HoverHandler { cursorShape: Qt.PointingHandCursor }
        }
        Text {
            id: label
            visible: cell.near
            width: parent.width - 8
            anchors.horizontalCenter: parent.horizontalCenter
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            textFormat: Text.StyledText
            readonly property var hl: cell.modelData.hl ?? []
            text: [...cell.modelData.name].map((c, i) => {
                const e = c === "<" ? "&lt;" : c === "&" ? "&amp;" : c;
                return hl.includes(i) ? `<font color="${Theme.fg}">${e}</font>` : e;
            }).join("")
            font { family: Theme.ui; pixelSize: 14 }
            color: cell.on ? Theme.fg : Theme.grey
        }
    }
}
