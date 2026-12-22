import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page
    property string selectedPuuid: ""
    // false brings back the old side panel (PlayerDetail.qml).
    property bool fullPlayerPage: true
    signal flagRequested(string puuid, string name)
    signal deepRequested(string puuid)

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

    // The scan: when a new lobby loads, every detail starts as a bar, the beam passes
    // down both teams and each row resolves. Same timings (ms) as the website.
    // Rows work out how they look from scanTime alone, so a table that is rebuilt
    // halfway through carries on, and -1 always means everything is shown.
    readonly property int scanDelay: 250
    readonly property int scanSweep: 1212
    property real scanTime: -1
    property bool scanWaiting: false

    function startScan() {
        // Don't play it behind the "Loading ValScanner" screen.
        scanWaiting = backend.loading
        if (scanWaiting) return
        scanTime = 0
        scanAnimation.restart()
    }

    Connections {
        target: backend
        function onLobbyLoaded() { page.startScan() }
        function onLoadingChanged() { if (page.scanWaiting && !backend.loading) page.startScan() }
    }
    NumberAnimation {
        id: scanAnimation
        target: page
        property: "scanTime"
        from: 0
        to: page.scanDelay + page.scanSweep + 340
        duration: to
        onFinished: page.scanTime = -1
    }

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
        onDeepRequested: (puuid) => page.deepRequested(puuid)
    }

    function showMenu(puuid) { playerMenu.showFor(puuid) }

    // Right-click a player.
    Menu {
        id: playerMenu
        property string puuid: ""
        function showFor(id) { puuid = id; popup() }
        padding: 4
        background: Rectangle { implicitWidth: 180; radius: Theme.radius; color: Theme.card; border.color: Theme.borderStrong }
        MenuItem {
            id: deepItem
            implicitHeight: 36
            onTriggered: page.deepRequested(playerMenu.puuid)
            background: Rectangle { radius: Theme.radius; color: deepItem.highlighted || deepItem.hovered ? Theme.cardHover : "transparent" }
            contentItem: Row {
                spacing: 10
                leftPadding: 6
                Icon { name: "insight"; color: Theme.accent; size: 16; anchors.verticalCenter: parent.verticalCenter }
                Text { text: "Deep Insight"; color: Theme.text; font.pixelSize: Theme.fontBody; anchors.verticalCenter: parent.verticalCenter }
            }
        }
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

                Rectangle {
                    readonly property real travelled: (page.scanTime - page.scanDelay) / page.scanSweep
                    z: 1
                    visible: travelled >= 0 && opacity > 0
                    width: teams.width
                    height: 4
                    radius: 2
                    color: Theme.visor
                    y: teams.height * Math.min(1, travelled)
                    opacity: travelled <= 1 ? 1 : Math.max(0, 1 - (page.scanTime - page.scanDelay - page.scanSweep) / 38)
                }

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
                        scanTime: page.scanTime
                        scanDelay: page.scanDelay
                        scanSweep: page.scanSweep
                        scanHeight: teams.height
                        selectedPuuid: page.selectedPuuid
                        onPlayerClicked: (puuid) => page.selectedPuuid = (page.selectedPuuid === puuid ? "" : puuid)
                        onPlayerMenuRequested: (puuid) => page.showMenu(puuid)
                    }
                    TeamTable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        title: backend.enemyTitle
                        side: backend.enemySide
                        accentColour: Theme.danger
                        players: backend.enemyPlayers
                        scanTime: page.scanTime
                        scanDelay: page.scanDelay
                        scanSweep: page.scanSweep
                        scanHeight: teams.height
                        selectedPuuid: page.selectedPuuid
                        onPlayerClicked: (puuid) => page.selectedPuuid = (page.selectedPuuid === puuid ? "" : puuid)
                        onPlayerMenuRequested: (puuid) => page.showMenu(puuid)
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
