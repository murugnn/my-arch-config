pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Services.Notifications

// Notifications server: feeds top Dynamic Island (Glyph.qml) and Quick panel card stack
Singleton {
    id: root

    readonly property var list: server.trackedNotifications.values
    property var times: ({})
    signal arrived(var n)

    readonly property var task: list.slice().reverse().find(n => n.hints?.value !== undefined) ?? null

    NotificationServer {
        id: server
        actionsSupported: true
        imageSupported: true
        keepOnReload: false
        onNotification: n => {
            const syncTag = String(n.hints?.["x-canonical-private-synchronous"] ?? "");
            if (syncTag === "volume_notif" || syncTag === "brightness_notif") {
                return;
            }
            if (syncTag) {
                for (const prev of root.list.slice()) {
                    if (String(prev.hints?.["x-canonical-private-synchronous"] ?? "") === syncTag) {
                        prev.dismiss();
                    }
                }
            }
            n.tracked = true;
            root.times = Object.assign({}, root.times, { [n.id]: Date.now() });
            if (!Theme.state.dnd || n.urgency === NotificationUrgency.Critical) root.arrived(n);
        }
    }

    function clear() { for (const n of list.slice()) n.dismiss(); }
    function ago(n, now) {
        const m = Math.floor((now - (times[n.id] ?? now)) / 60000);
        return m < 1 ? "now" : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h`;
    }

    onListChanged: if (Theme.state.unread !== list.length) Theme.state.unread = list.length
}
