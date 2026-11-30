import QtQuick
import qs
import qs.components
import qs.settings
import "../prefs"

// ---- NOTICES: DND, island banner timeout & stack depth, edge glyph lights, and game quiet mode ----
Sheet {
    id: root
    caption: Theme.state.dnd ? "notices · do not disturb" : "notices · banners & leds"

    readonly property Component bannerPreview: Component {
        Rectangle {
            width: 440
            height: 220
            radius: Theme.corner(22)
            color: Theme.bg
            border { width: 1; color: Theme.s2 }

            // Top edge flash bar preview
            Rectangle {
                visible: Theme.state.edges && !Theme.state.dnd
                anchors { top: parent.top; topMargin: 8; horizontalCenter: parent.horizontalCenter }
                width: 110
                height: 4
                radius: 2
                color: Theme.fg
            }

            // Dynamic island stack preview
            Column {
                anchors { top: parent.top; topMargin: 22; horizontalCenter: parent.horizontalCenter }
                spacing: 8
                Repeater {
                    model: Math.min(3, Math.max(1, Rules.store.noteDeck || 1))
                    Rectangle {
                        required property int index
                        width: 280 - index * 18
                        anchors.horizontalCenter: parent.horizontalCenter
                        height: index === 0 ? 44 : 18
                        radius: Theme.corner(height / 2)
                        color: Theme.s1
                        border { width: 1; color: index === 0 ? Theme.fg : Theme.s3 }
                        opacity: Theme.state.dnd ? 0.3 : (1 - index * 0.25)

                        Row {
                            visible: index === 0
                            anchors { fill: parent; leftMargin: 12; rightMargin: 12 }
                            spacing: 10
                            Rectangle {
                                anchors.verticalCenter: parent.verticalCenter
                                width: 8; height: 8; radius: 4
                                color: Theme.state.dnd ? Theme.red : Theme.accent
                            }
                            Column {
                                anchors.verticalCenter: parent.verticalCenter
                                Lb { text: Theme.state.dnd ? "muted in quick panel" : "island popup"; px: 10; color: Theme.fg }
                            }
                        }
                    }
                }
            }
            Lb {
                anchors { bottom: parent.bottom; bottomMargin: 14; horizontalCenter: parent.horizontalCenter }
                px: 10
                text: `${Rules.store.noteDeck} stacked · ${Rules.store.noteTime === 0 ? "manual dismiss" : Rules.store.noteTime + "s hold"}`
            }
        }
    }

    Lb { topPadding: 8; bottomPadding: 4; text: "banners & island" }
    Opt {
        title: "Do not disturb"
        hint: "Hold notifications instead of showing banners."
        about: "New notifications stay quiet in the Quick panel history instead of popping up in the island or flashing the top edge. Critical alerts (such as low battery) still appear."
        value: Theme.state.dnd ? "on" : "off"
        preview: root.bannerPreview
        Switch { on: Theme.state.dnd; onFlip: Theme.state.dnd = !Theme.state.dnd }
    }
    Opt {
        title: "Popup duration"
        hint: "Seconds an island banner stays open (0 waits until dismissed)."
        about: "Applies when the sending app does not specify its own timeout. Hovering over a card pauses the countdown; zero keeps popups until clicked or swiped away."
        value: nt.v === 0 ? "manual" : `${Math.round(nt.v)} s`
        preview: root.bannerPreview
        Dial {
            id: nt
            size: 72; from: 0; to: 15; step: 1; n: 15
            value: Rules.store.noteTime
            text: nt.v === 0 ? "∞" : `${Math.round(nt.v)}s`
            onMoved: v => Rules.store.noteTime = Math.round(v)
        }
    }
    Opt {
        title: "Island stack size"
        hint: "Maximum popup cards shown at once in the top island."
        about: "Controls how many live notifications can stack simultaneously at the top of the screen. Older ones still remain in the Quick panel history."
        value: String(Math.round(nd.v))
        preview: root.bannerPreview
        Dial {
            id: nd
            size: 72; from: 1; to: 6; step: 1; n: 5
            value: Rules.store.noteDeck
            onMoved: v => Rules.store.noteDeck = Math.round(v)
        }
    }

    Lb { topPadding: 40; bottomPadding: 4; text: "quiet & edge lighting" }
    Opt {
        title: "Edge Glyph lights"
        hint: "Flash screen edges on alerts, volume, brightness and progress."
        about: "Draws thin LED bars along the screen edges for incoming notification pulses, volume/brightness steps, and timed progress indicators."
        value: Theme.state.edges ? "on" : "off"
        preview: root.bannerPreview
        Switch { on: Theme.state.edges; onFlip: Theme.state.edges = !Theme.state.edges }
    }
    Opt {
        title: "Quiet while gaming"
        hint: "Enable Do not disturb automatically during games."
        about: "Turns on Do not disturb while fullscreen/auto game mode is active and restores your previous notification state when you leave the game."
        value: Rules.store.gameDnd ? "on" : "off"
        preview: root.bannerPreview
        Switch { on: Rules.store.gameDnd; onFlip: Rules.store.gameDnd = !Rules.store.gameDnd }
    }
}
