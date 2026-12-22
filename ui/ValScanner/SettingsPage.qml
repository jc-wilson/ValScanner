import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page

    // Regular-weight names, so only the section headers read as headers.
    component PlainRow: SettingRow { titleWeight: Font.Normal }

    component Section: ColumnLayout {
        id: section
        property string title
        property string subtitle: ""
        default property alias rows: rowsColumn.data
        Layout.fillWidth: true
        spacing: 4

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 3
            Text {
                text: section.title
                color: Theme.accent
                font.pixelSize: 21
                font.weight: Font.Bold
            }
            Text {
                visible: section.subtitle !== ""
                text: section.subtitle
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: Theme.textMuted
                font.pixelSize: Theme.fontBody
            }
        }
        ColumnLayout { id: rowsColumn; Layout.fillWidth: true; spacing: 0 }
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
            width: Math.min(flick.width - 12, 980)
            spacing: flick.height < 660 ? 14 : 24

            Text { text: "Settings"; color: Theme.text; font.pixelSize: Theme.fontTitle; font.weight: Font.Bold }

            Section {
                title: "Social"
                subtitle: "Appear Offline and Queue Snipe require party detection."

                PlainRow {
                    title: "Party detection"
                    description: backend.partyDetection ? "On for this session." : "Off for this session. Restart ValScanner and allow the Riot Client restart to turn it on."
                    Pill {
                        text: backend.partyDetection ? "ON" : "OFF"
                        bg: backend.partyDetection ? "#173a2e" : Theme.dangerSoft
                        fg: backend.partyDetection ? Theme.success : Theme.danger
                        implicitHeight: 24
                    }
                }
                PlainRow {
                    title: "Appear Offline"
                    description: "You appear offline to friends immediately. An \"Offline\" entry appears in your friends list."
                    dimmed: !backend.partyDetection
                    Toggle { enabled: backend.partyDetection; checked: backend.appearOffline; onToggled: backend.setAppearOffline(checked) }
                }
                PlainRow {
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
                PlainRow {
                    title: "Loadouts tab"
                    description: "Show Loadouts in the sidebar, for changing your skins and saving presets."
                    Toggle { checked: backend.showLoadouts; onToggled: backend.setShowLoadouts(checked) }
                }
                PlainRow {
                    title: "Account switcher"
                    description: "Swap between your own Riot accounts from the bottom of the sidebar. Logins stay on this PC, locked to your Windows user. Your passwords are never seen or saved."
                    Toggle { checked: backend.accountSwitcher; onToggled: backend.setAccountSwitcher(checked) }
                }
                PlainRow {
                    title: "Theme"
                    description: "Dark"
                    Row {
                        spacing: 6
                        Repeater {
                            model: [Theme.bg, Theme.panel, Theme.card, Theme.accent]
                            delegate: Rectangle { required property color modelData; width: 22; height: 22; radius: Theme.radius; color: modelData; border.color: Theme.borderStrong }
                        }
                    }
                }
            }

            Section {
                title: "About"
                PlainRow {
                    title: "Riot Client"
                    description: backend.riotConnected ? "Connected" : "Not connected"
                    Rectangle { width: 10; height: 10; radius: 5; color: backend.riotConnected ? Theme.success : Theme.warning }
                }
                PlainRow {
                    title: "Saved files"
                    description: "Your settings, loadouts and downloaded pictures. They stay here when you move or update the app."
                    AppButton { compact: true; iconName: "external"; text: "Open settings folder"; onClicked: backend.openSettingsFolder() }
                }
                PlainRow {
                    title: "Version"
                    description: backend.appVersion + (backend.demoMode ? "  ·  demo mode" : "")
                    AppButton { compact: true; iconName: "globe"; text: "ValScanner.com"; onClicked: backend.openWebsite() }
                }
            }
        }
    }
}
