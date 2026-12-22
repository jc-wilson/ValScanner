import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Everything about one player on one screen. Sized to fit, so it never scrolls.
Item {
    id: page
    property var player: null
    signal closeRequested()
    signal playerPicked(string puuid)
    signal flagRequested(string puuid, string name)
    signal deepRequested(string puuid)

    readonly property var p: player || ({})
    readonly property bool compact: height < 780
    readonly property int gap: compact ? 14 : 24
    property var skins: []
    property var history: ({})
    property bool showCareer: false
    property bool loadingHistory: false

    onPlayerChanged: {
        skins = player ? backend.playerSkins(player.puuid) : []
        history = player ? backend.playerRankHistory(player.puuid) : ({})
        loadingHistory = false
        if (player) olderGames.restart()
        else olderGames.stop()
    }

    // Older games cost extra Riot requests, so clicking quickly through the lobby skips them.
    Timer {
        id: olderGames
        interval: 350
        onTriggered: page.loadingHistory = page.player !== null && backend.loadRankHistory(page.player.puuid)
    }
    Connections {
        target: backend
        function onRankHistoryLoaded(puuid) {
            if (page.player === null || page.player.puuid !== puuid) return
            page.loadingHistory = false
            page.history = backend.playerRankHistory(puuid)
        }
    }

    readonly property var mainWeapons: ["Vandal", "Phantom", "Knife"]
    readonly property var mainSkins: skins.filter(s => mainWeapons.includes(s.weapon))
        .sort((a, b) => mainWeapons.indexOf(a.weapon) - mainWeapons.indexOf(b.weapon))
    readonly property var cardWeapons: ["Classic", "Ghost", "Sheriff"]
    readonly property var cardSkins: skins.filter(s => cardWeapons.includes(s.weapon))
    readonly property var otherSkins: skins.filter(s => !mainWeapons.includes(s.weapon) && !cardWeapons.includes(s.weapon))

    function percent(value) { return value === undefined ? "" : value === "N/A" ? "N/A" : value + "%" }

    component Stat: Column {
        property string label
        property string value
        property string band: ""
        spacing: 2
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Text { text: parent.value || "N/A"; color: parent.band ? Theme.band(parent.band) : Theme.text; font.pixelSize: page.compact ? 20 : 26; font.weight: Font.Bold }
        Text { width: parent.width; text: parent.label; color: Theme.textMuted; font.pixelSize: page.compact ? Theme.fontSmall - 1 : Theme.fontSmall + 1; elide: Text.ElideRight }
    }

    component SkinTile: Rectangle {
        id: tile
        property var skin: ({})
        property bool big: false
        readonly property bool showName: height >= 58
        color: Theme.panel
        radius: Theme.radius
        Image {
            anchors.fill: parent
            anchors.margins: tile.big ? 14 : 7
            anchors.bottomMargin: tile.showName ? (tile.big ? 36 : 24) : 7
            source: tile.skin.image || ""
            sourceSize: tile.big ? Qt.size(640, 240) : Qt.size(480, 180)
            fillMode: Image.PreserveAspectFit
            asynchronous: true
            mipmap: true
        }
        Image {
            visible: !!tile.skin.buddyImage
            anchors.left: parent.left
            anchors.top: parent.top
            anchors.margins: tile.big ? 10 : 5
            width: tile.big ? 34 : 20
            height: width
            source: tile.skin.buddyImage || ""
            sourceSize: Qt.size(68, 68)
            fillMode: Image.PreserveAspectFit
            asynchronous: true
        }
        Text {
            visible: tile.showName
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.margins: tile.big ? 11 : 6
            text: tile.skin.name || ""
            color: tile.big ? Theme.text : Theme.textDim
            font.pixelSize: tile.big ? Theme.fontBody + 1 : Theme.fontSmall
            font.weight: tile.big ? Font.DemiBold : Font.Normal
            elide: Text.ElideRight
        }
        HoverHandler { id: tileHover }
        ToolTip.visible: tileHover.hovered && !!tile.skin.name
        ToolTip.delay: 350
        ToolTip.text: tile.skin.name || ""
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: page.gap

        // Who it is, and the rest of the lobby.
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: false
            spacing: 14
            IconButton {
                iconName: "chevron-left"
                size: 40
                tip: "Back to the match (Esc)"
                iconColour: Theme.text
                onClicked: page.closeRequested()
            }
            Image {
                Layout.preferredWidth: page.compact ? 52 : 68
                Layout.preferredHeight: Layout.preferredWidth
                source: page.p.agentIcon || ""
                sourceSize: Qt.size(136, 136)
                fillMode: Image.PreserveAspectFit
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0
                RowLayout {
                    spacing: 8
                    Text {
                        text: page.p.name || ""
                        color: Theme.text
                        font.pixelSize: page.compact ? 24 : Theme.fontTitle
                        font.weight: Font.Bold
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                        Layout.maximumWidth: implicitWidth
                    }
                    Text { visible: !!page.p.tag; text: "#" + (page.p.tag || ""); color: Theme.textMuted; font.pixelSize: Theme.fontLarge }
                }
                Text {
                    Layout.fillWidth: true
                    text: [page.p.agent, page.p.level ? "Level " + page.p.level : "", page.p.partyLabel,
                           page.p.coPlayCount > 0 ? "Played together " + page.p.coPlayCount + (page.p.coPlayCount === 1 ? " time" : " times") : "",
                           page.p.flagged ? "Flagged: " + page.p.flagReason : ""].filter(s => s).join("  ·  ")
                    color: page.p.flagged ? Theme.danger : Theme.textDim
                    font.pixelSize: Theme.fontBody
                    elide: Text.ElideRight
                }
            }
            Repeater {
                model: page.width > 1180 ? [backend.allyPlayers, backend.enemyPlayers] : []
                delegate: Row {
                    required property var modelData
                    Layout.rightMargin: 8
                    spacing: 4
                    Repeater {
                        model: parent.modelData
                        delegate: AbstractButton {
                            id: pick
                            required property var modelData
                            readonly property bool current: modelData.puuid === page.p.puuid
                            width: 38; height: 38
                            hoverEnabled: true
                            Accessible.name: modelData.name
                            onClicked: page.playerPicked(modelData.puuid)
                            ToolTip.visible: hovered
                            ToolTip.text: modelData.name
                            background: Rectangle {
                                radius: Theme.radius
                                color: pick.hovered ? Theme.cardHover : Theme.panel
                                border.width: pick.current ? 2 : 0
                                border.color: Theme.accent
                            }
                            contentItem: Image {
                                source: pick.modelData.agentIcon
                                sourceSize: Qt.size(76, 76)
                                fillMode: Image.PreserveAspectFit
                                opacity: pick.current || pick.hovered ? 1 : 0.6
                            }
                        }
                    }
                }
            }
            AppButton { compact: true; iconName: "insight"; text: page.width > 1000 ? "Deep Insight" : "Deep"; onClicked: page.deepRequested(page.p.puuid) }
            AppButton { compact: true; iconName: "copy"; text: page.width > 1000 ? "Copy name" : "Copy"; onClicked: backend.copyText(page.p.clipboardName) }
            AppButton { compact: true; iconName: "external"; text: "Tracker"; onClicked: backend.openUrl(page.p.trackerUrl) }
            AppButton { compact: true; iconName: "external"; text: "VTL"; onClicked: backend.openUrl(page.p.vtlUrl) }
            IconButton {
                iconName: "flag"
                size: 32
                iconColour: page.p.flagged ? Theme.danger : Theme.textDim
                tip: page.p.flagged ? "Remove flag (" + page.p.flagReason + ")" : "Flag this player"
                onClicked: page.p.flagged ? backend.unflagPlayer(page.p.puuid) : page.flagRequested(page.p.puuid, page.p.clipboardName)
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: page.gap + 8

            // Rank, stats and graphs.
            ColumnLayout {
                Layout.fillWidth: false
                Layout.preferredWidth: Math.max(320, Math.min(620, page.width * 0.37))
                Layout.fillHeight: true
                spacing: page.gap

                RowLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: false
                    spacing: 12
                    Image {
                        Layout.preferredWidth: page.compact ? 48 : 64
                        Layout.preferredHeight: Layout.preferredWidth
                        source: page.p.rankIcon || ""
                        sourceSize: Qt.size(128, 128)
                        fillMode: Image.PreserveAspectFit
                    }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 0
                        Text { Layout.fillWidth: true; text: page.p.rank || ""; color: Theme.text; font.pixelSize: page.compact ? 18 : 22; font.weight: Font.Bold; elide: Text.ElideRight }
                        Text { visible: page.p.rr >= 0; text: page.p.rr + " RR"; color: Theme.textDim; font.pixelSize: Theme.fontBody }
                    }
                    Image {
                        Layout.preferredWidth: page.compact ? 32 : 40
                        Layout.preferredHeight: Layout.preferredWidth
                        source: page.p.peakRankIcon || ""
                        sourceSize: Qt.size(80, 80)
                        fillMode: Image.PreserveAspectFit
                    }
                    ColumnLayout {
                        spacing: 0
                        Text { text: page.p.peakRank || ""; color: Theme.text; font.pixelSize: Theme.fontBody + 1; font.weight: Font.DemiBold }
                        Text { text: "Peak" + (page.p.peakAct && page.p.peakAct !== "N/A" ? ", " + page.p.peakAct : ""); color: Theme.textMuted; font.pixelSize: Theme.fontSmall + 1 }
                    }
                }

                GridLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: false
                    columns: 4
                    rowSpacing: page.compact ? 8 : 16
                    columnSpacing: 12
                    Stat { label: "K/D"; value: page.p.kd || ""; band: page.p.kdBand || "" }
                    Stat { label: "ACS"; value: page.p.acs || ""; band: page.p.acsBand || "" }
                    Stat { label: "Headshots"; value: page.percent(page.p.hs); band: page.p.hsBand || "" }
                    Stat { label: "Won, last " + (page.p.games || 0); value: page.percent(page.p.wl); band: page.p.wlBand || "" }
                    Stat { label: "Won, " + (page.history.lastAct && page.history.lastAct.act ? page.history.lastAct.act : "last act"); value: page.history.lastAct ? page.history.lastAct.winRate : "" }
                    Stat { label: "Games" + (page.history.lastAct && page.history.lastAct.act ? ", " + page.history.lastAct.act : ""); value: page.history.lastAct ? String(page.history.lastAct.games) : "" }
                    Stat { label: "Won overall"; value: page.history.allTime ? page.history.allTime.winRate : "" }
                    Stat { label: "Total ranked"; value: page.history.allTime ? String(page.history.allTime.games) : "" }
                }

                // Small windows show one graph at a time.
                Row {
                    visible: page.compact
                    Layout.fillHeight: false
                    spacing: 6
                    AppButton { compact: true; text: "Recent games"; kind: page.showCareer ? "ghost" : "secondary"; onClicked: page.showCareer = false }
                    AppButton { compact: true; text: "Every act"; kind: page.showCareer ? "secondary" : "ghost"; onClicked: page.showCareer = true }
                }
                RankGraph {
                    visible: !page.compact || !page.showCareer
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredHeight: 1
                    title: page.compact ? "" : "Recent games"
                    graph: page.history.recent || ({})
                    loading: page.loadingHistory
                    emptyText: "No recent ranked games"
                }
                RankGraph {
                    visible: !page.compact || page.showCareer
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredHeight: 1
                    title: page.compact ? "" : "Every act"
                    graph: page.history.career || ({})
                }
            }

            // The whole loadout on an even grid. The tall player card takes the left side
            // with the main pistols under it, as they are the only guns that fit a narrow
            // tile. Beside it: the three big ones, then columns of small guns, SMGs
            // and rifles, then snipers and heavies.
            Item {
                id: loadout
                Layout.fillWidth: true
                Layout.fillHeight: true
                readonly property int space: page.compact ? 6 : 8
                readonly property real rowHeight: (height - space * 6) / 7
                readonly property real bigHeight: rowHeight * 2 + space
                readonly property real cardHeight: rowHeight * 4 + space * 3
                readonly property real cardWidth: Math.round(cardHeight * 268 / 640)
                readonly property real gunsX: cardWidth + space
                readonly property real tileWidth: (width - gunsX - space * 2) / 3
                function rowY(row) { return row * (rowHeight + space) }

                Text {
                    x: loadout.gunsX + (parent.width - loadout.gunsX - width) / 2
                    anchors.verticalCenter: parent.verticalCenter
                    visible: !page.p.hasLoadout
                    text: "Loadout unavailable"
                    color: Theme.textMuted
                    font.pixelSize: Theme.fontBody
                }
                Rectangle {
                    visible: page.p.hasLoadout || !!page.p.card
                    width: loadout.cardWidth
                    height: loadout.cardHeight
                    color: Theme.panel
                    radius: Theme.radius
                    Image {
                        anchors.fill: parent
                        source: page.p.card || ""
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                        mipmap: true
                    }
                    // Their title, on a strip that keeps it readable over any art.
                    Rectangle {
                        visible: !!page.p.title
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom
                        height: cardTitle.implicitHeight + (page.compact ? 8 : 14)
                        color: Qt.alpha(Theme.bg, 0.82)
                        Text {
                            id: cardTitle
                            anchors.fill: parent
                            anchors.leftMargin: 6
                            anchors.rightMargin: 6
                            text: page.p.title || ""
                            color: Theme.text
                            font.pixelSize: page.compact ? Theme.fontSmall : Theme.fontBody
                            font.weight: Font.DemiBold
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                        }
                    }
                }
                Repeater {
                    model: page.p.hasLoadout ? page.cardSkins : []
                    delegate: SkinTile {
                        required property var modelData
                        required property int index
                        skin: modelData
                        y: loadout.rowY(4 + index)
                        width: loadout.cardWidth
                        height: loadout.rowHeight
                    }
                }
                Repeater {
                    model: page.p.hasLoadout ? page.mainSkins : []
                    delegate: SkinTile {
                        required property var modelData
                        required property int index
                        skin: modelData
                        big: true
                        x: loadout.gunsX + index * (loadout.tileWidth + loadout.space)
                        width: loadout.tileWidth
                        height: loadout.bigHeight
                    }
                }
                Repeater {
                    model: page.p.hasLoadout ? page.otherSkins : []
                    delegate: SkinTile {
                        required property var modelData
                        required property int index
                        skin: modelData
                        x: loadout.gunsX + Math.floor(index / 5) * (loadout.tileWidth + loadout.space)
                        y: loadout.rowY(2 + index % 5)
                        width: loadout.tileWidth
                        height: loadout.rowHeight
                    }
                }
            }
        }
    }
}
