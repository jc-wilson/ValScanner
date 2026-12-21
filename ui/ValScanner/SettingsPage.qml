import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page

    component Section: Card {
        id: sectionCard
        property string title
        property string subtitle: ""
        default property alias rows: rowsColumn.data
        Layout.fillWidth: true
        implicitHeight: sectionColumn.implicitHeight + 40
        ColumnLayout {
            id: sectionColumn
            anchors.fill: parent
            anchors.margins: 20
            spacing: 4
            RowLayout {
                spacing: 10
                Rectangle { Layout.preferredWidth: 4; Layout.preferredHeight: 22; radius: 2; color: Theme.accent }
                Text { text: sectionCard.title; color: Theme.text; font.pixelSize: Theme.fontLarge + 2; font.weight: Font.Bold }
            }
            Text {
                visible: sectionCard.subtitle !== ""
                text: sectionCard.subtitle
                color: Theme.textMuted
                font.pixelSize: Theme.fontBody
                Layout.leftMargin: 14
                Layout.bottomMargin: 6
            }
            ColumnLayout { id: rowsColumn; Layout.fillWidth: true; spacing: 0 }
        }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        anchors.margins: 20
        contentHeight: column.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: column
            width: Math.min(flick.width, 980)
            spacing: 16

            Text { text: "Settings"; color: Theme.text; font.pixelSize: Theme.fontTitle; font.weight: Font.Bold }

            Section {
                title: "Social"
                subtitle: "Features that need party detection."

                SettingRow {
                    title: "Party detection"
                    description: backend.partyDetection ? "On for this session." : "Off for this session. Restart ValScanner and allow the Riot Client restart to turn it on."
                    Pill {
                        text: backend.partyDetection ? "ON" : "OFF"
                        bg: backend.partyDetection ? "#173a2e" : Theme.dangerSoft
                        fg: backend.partyDetection ? Theme.success : Theme.danger
                        implicitHeight: 24
                    }
                }
                SettingRow {
                    title: "Appear Offline"
                    description: "Friends see you as offline in Valorant. Takes effect straight away, and an \"Offline\" entry shows in your friends list while it's on."
                    dimmed: !backend.partyDetection
                    Toggle { enabled: backend.partyDetection; checked: backend.appearOffline; onToggled: backend.setAppearOffline(checked) }
                }
                SettingRow {
                    title: "Queue Snipe"
                    description: "Mirror a friend's queue."
                    dimmed: !backend.partyDetection
                    Row {
                        spacing: 12
                        FriendPicker { anchors.verticalCenter: parent.verticalCenter; enabled: backend.partyDetection }
                        Toggle {
                            anchors.verticalCenter: parent.verticalCenter
                            enabled: backend.partyDetection && backend.queueFriendPuuid !== ""
                            checked: backend.queueSnipe
                            onToggled: backend.setQueueSnipe(checked)
                        }
                    }
                }
            }

            Section {
                title: "Appearance"
                SettingRow {
                    title: "Theme"
                    description: "Dark. More themes may come back later."
                    Row {
                        spacing: 6
                        Repeater {
                            model: [Theme.bg, Theme.panel, Theme.card, Theme.accent]
                            delegate: Rectangle { required property color modelData; width: 22; height: 22; radius: 6; color: modelData; border.color: Theme.borderStrong }
                        }
                    }
                }
            }

            Section {
                title: "About"
                SettingRow {
                    title: "Riot Client"
                    description: backend.riotConnected ? "Connected" : "Not connected"
                    Rectangle { width: 10; height: 10; radius: 5; color: backend.riotConnected ? Theme.success : Theme.warning }
                }
                SettingRow {
                    title: "Version"
                    description: backend.appVersion + (backend.demoMode ? "  ·  demo mode" : "")
                    AppButton { compact: true; iconName: "globe"; text: "ValScanner.com"; onClicked: backend.openWebsite() }
                }
            }
        }
    }
}
