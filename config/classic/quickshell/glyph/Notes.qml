pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Services.Notifications

// notifications: a new one — the island at the top and a Glyph flash, history — as cards in quick settings
Singleton {
    id: root

    readonly property var list: server.trackedNotifications.values
    property var times: ({}) // id → when it arrived: Notification has no time of its own
    signal arrived(var n)

    // progress of long tasks — the hint value (notify-send -h int:value:64 …): the bottom Glyph bar. One that reached 100 is no longer
    // a task: otherwise a notification left by an app would keep the bar lit until closed
    readonly property var task: list.slice().reverse().find(n => n.hints?.value !== undefined && n.hints.value < 100) ?? null

    NotificationServer {
        id: server
        actionsSupported: true
        imageSupported: true
        keepOnReload: true
        onNotification: n => {
            const syncTag = String(n.hints?.["x-canonical-private-synchronous"] ?? "");
            if (syncTag === "volume_notif" || syncTag === "brightness_notif") return;
            if (syncTag) {
                for (const prev of root.list.slice()) {
                    if (String(prev.hints?.["x-canonical-private-synchronous"] ?? "") === syncTag) prev.dismiss();
                }
            }
            n.tracked = true;
            root.times = Object.assign({}, root.times, { [n.id]: Date.now() });
            if (!n.lastGeneration && (!Theme.state.dnd || n.urgency === NotificationUrgency.Critical)) root.arrived(n);
        }
    }

    function clear() { for (const n of list.slice()) n.dismiss(); }
    function ago(n, now) {
        const m = Math.floor((now - (times[n.id] ?? now)) / 60000);
        return m < 1 ? "now" : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h`;
    }

    // the count — into the state: the lock shows «3 notifications»
    onListChanged: {
        const activeTimes = {};
        for (const n of list) if (times[n.id] !== undefined) activeTimes[n.id] = times[n.id];
        times = activeTimes;
        if (Theme.state.unread !== list.length) Theme.state.unread = list.length;
    }
}
