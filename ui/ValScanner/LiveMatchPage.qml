import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page
    property string selectedPuuid: ""
    // false brings back the old side panel (PlayerDetail.qml).
    property bool fullPlayerPage: true
    signal flagRequested(string puuid, string name)

    readonly property var selectedPlayer: {
        if (!selectedPuuid) return null
        var all = backend.allyPlayers.concat(backend.enemyPlayers)
        for (var i = 0; i < all.length; ++i)
            if (all[i].puuid === selectedPuuid) return all[i]
        return null
    }
    // On narrow windows the detail panel floats over the table instead of squeezing it.
    readonly property bool floatDetail: width < 1300
    readonly property bool hasPlayers: backend.allyPlayers.length + backend.enemyPlayers.length > 0

    Shortcut {
        sequences: ["Escape"]
        enabled: page.visible && page.selectedPlayer !== null
        onActivated: page.selectedPuuid = ""
    }

    PlayerPage {
        id: playerPage
        anchors.fill: parent
        visible: page.fullPlayerPage && page.selectedPlayer !== null
        player: visible ? page.selectedPlayer : null
        onCloseRequested: page.selectedPuuid = ""
        onPlayerPicked: (puuid) => page.selectedPuuid = puuid
        onFlagRequested: (puuid, name) => page.flagRequested(puuid, name)
    }

    RowLayout {
        visible: !playerPage.visible
        anchors.fill: parent
        anchors.margins: 20
        spacing: 16

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            // Header: page title, map and actions.
            Item {
                Layout.fillWidth: true
                implicitHeight: page.height < 800 ? 64 : 84
                clip: true
                Image {
                    id: mapBanner
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    anchors.margins: 0
                    width: visible ? Math.min(300, parent.width * 0.22) : 0
                    visible: backend.mapImage !== ""
                    source: backend.mapImage
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    Rectangle {
                        anchors.fill: parent
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0.55; color: "transparent" }
                            GradientStop { position: 1.0; color: Theme.bg }
                        }
                    }
                }
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: mapBanner.visible ? mapBanner.width + 4 : 0
                    anchors.rightMargin: 0
                    spacing: 10
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        Text {
                            text: backend.mapName || (page.hasPlayers ? "Live Match" : "Waiting for a match")
                            color: Theme.text
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                            font.pixelSize: Theme.fontTitle
                            font.weight: Font.Bold
                        }
                        Text {
                            text: [backend.gameMode, backend.server].filter(function (s) { return s }).join("  ·  ") || "Enter agent select and ValScanner fills this in automatically."
                            color: Theme.textDim
                            font.pixelSize: Theme.fontBody
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                        }
                    }
                    AppButton { iconName: "chevrons-down"; text: page.width < 1150 ? "More games" : "Load 5 more games"; busy: backend.loadingMore; enabled: page.hasPlayers && !backend.loadingMore; onClicked: backend.loadMoreGames() }
                    AppButton { iconName: "exit"; text: "Dodge"; kind: "danger"; busy: backend.dodging; onClicked: backend.dodge() }
                    AppButton { iconName: "refresh"; text: "Refresh"; kind: "primary"; busy: backend.refreshing; enabled: !backend.refreshing; onClicked: backend.refresh() }
                }
            }

            Flickable {
                id: listFlick
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentHeight: teams.height
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                ColumnLayout {
                    id: teams
                    width: listFlick.width
                    height: Math.max(listFlick.height, implicitHeight)
                    spacing: 22
                    TeamTable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        title: backend.allyTitle
                        side: backend.allySide
                        accentColour: Theme.success
                        players: backend.allyPlayers
                        selectedPuuid: page.selectedPuuid
                        onPlayerClicked: (puuid) => page.selectedPuuid = (page.selectedPuuid === puuid ? "" : puuid)
                    }
                    TeamTable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        title: backend.enemyTitle
                        side: backend.enemySide
                        accentColour: Theme.danger
                        players: backend.enemyPlayers
                        selectedPuuid: page.selectedPuuid
                        onPlayerClicked: (puuid) => page.selectedPuuid = (page.selectedPuuid === puuid ? "" : puuid)
                    }
                }
            }
        }

        PlayerDetail {
            Layout.fillHeight: true
            Layout.preferredWidth: page.selectedPlayer && !page.fullPlayerPage && !page.floatDetail ? 400 : 0
            visible: Layout.preferredWidth > 1
            player: page.selectedPlayer
            onCloseRequested: page.selectedPuuid = ""
            onFlagRequested: (puuid, name) => page.flagRequested(puuid, name)
            Behavior on Layout.preferredWidth { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
        }
    }

    PlayerDetail {
        visible: !page.fullPlayerPage && page.floatDetail && page.selectedPlayer !== null
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        anchors.margins: 20
        width: Math.min(400, page.width - 80)
        player: page.floatDetail ? page.selectedPlayer : null
        border.color: Theme.borderStrong
        onCloseRequested: page.selectedPuuid = ""
        onFlagRequested: (puuid, name) => page.flagRequested(puuid, name)
    }
}
