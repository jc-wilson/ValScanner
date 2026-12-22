import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// A titled list of players with column headers. Columns hide as it narrows.
ColumnLayout {
    id: tableRoot
    property string title
    property string side: ""   // "Attack" / "Defense" starting side
    property var players: []
    property color accentColour: Theme.accent
    property string selectedPuuid: ""
    signal playerClicked(string puuid)
    signal playerMenuRequested(string puuid)

    // The lobby scan, run by LiveMatchPage. -1 means it isn't playing.
    property real scanTime: -1
    property real scanDelay: 0
    property real scanSweep: 1
    property real scanHeight: 1

    readonly property int rankWidth: 170
    readonly property int peakWidth: 140
    readonly property int recentWidth: 108
    readonly property int skinsWidth: 132
    readonly property int statWidth: 58

    // Columns: [colour bar + agent + name] Rank Peak Recent stats... Skins.
    // The name gets a fixed width; spare room is spread evenly between the
    // columns so the table always reaches the right edge.
    readonly property int statCount: 3 + (showWl ? 1 : 0) + (showGames ? 1 : 0)
    readonly property int columnCount: 3 + (showPeak ? 1 : 0) + statCount + (showSkins ? 1 : 0)
    readonly property int otherWidth: 20 + (4 + 12 + 44 + 12) + rankWidth + (showPeak ? peakWidth : 0) + recentWidth
                                      + statCount * statWidth + (showSkins ? skinsWidth : 0)
    readonly property int nameWidth: Math.max(150, Math.min(250, width - otherWidth - 12 * (columnCount - 1)))
    readonly property int gap: Math.max(12, Math.floor((width - otherWidth - nameWidth) / (columnCount - 1)))
    readonly property bool showSkins: width > 1240
    readonly property bool showPeak: width > 1020
    readonly property bool showGames: width > 940
    readonly property bool showWl: width > 880

    spacing: 0

    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: false
        Layout.bottomMargin: 4
        spacing: 10
        Text { text: tableRoot.title; color: Theme.text; font.pixelSize: Theme.fontLarge + 4; font.weight: Font.Bold }
        Pill {
            visible: tableRoot.side !== ""
            text: tableRoot.side.toUpperCase()
            bg: "transparent"
            fg: tableRoot.accentColour
            fontSize: 11
            implicitHeight: 22
            HoverHandler { id: sideHover }
            ToolTip.visible: sideHover.hovered
            ToolTip.text: "Starting side"
        }
        Item { Layout.fillWidth: true }
        Text { text: tableRoot.players.length + (tableRoot.players.length === 1 ? " player" : " players"); color: Theme.textMuted; font.pixelSize: Theme.fontSmall + 1 }
    }

    component Header: Text {
        color: Theme.textMuted
        font.pixelSize: Theme.fontSmall
        font.weight: Font.DemiBold
        font.capitalization: Font.AllUppercase
        font.letterSpacing: 0.6
    }

    Rectangle {
        Layout.fillWidth: true
        implicitHeight: 30
        color: "transparent"
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.borderStrong }
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 8
            anchors.rightMargin: 12
            spacing: tableRoot.gap
            Header {
                text: "Player"
                leftPadding: 4 + 12 + 44 + 12
                Layout.preferredWidth: 4 + 12 + 44 + 12 + tableRoot.nameWidth
                Layout.maximumWidth: Layout.preferredWidth
            }
            Header { text: "Rank"; Layout.preferredWidth: tableRoot.rankWidth }
            Header { text: "Peak"; visible: tableRoot.showPeak; Layout.preferredWidth: tableRoot.peakWidth }
            Header { text: "Recent RR"; Layout.preferredWidth: tableRoot.recentWidth }
            Header { text: "K/D"; Layout.preferredWidth: tableRoot.statWidth; horizontalAlignment: Text.AlignHCenter }
            Header { text: "ACS"; Layout.preferredWidth: tableRoot.statWidth; horizontalAlignment: Text.AlignHCenter }
            Header { text: "HS%"; Layout.preferredWidth: tableRoot.statWidth; horizontalAlignment: Text.AlignHCenter }
            Header { text: "W/L"; visible: tableRoot.showWl; Layout.preferredWidth: tableRoot.statWidth; horizontalAlignment: Text.AlignHCenter }
            Header { text: "Games"; visible: tableRoot.showGames; Layout.preferredWidth: tableRoot.statWidth; horizontalAlignment: Text.AlignHCenter }
            Header { text: "Skins"; visible: tableRoot.showSkins; Layout.preferredWidth: tableRoot.skinsWidth }
        }
    }

    Repeater {
        model: tableRoot.players
        delegate: PlayerRow {
            Layout.fillWidth: true
            // Rows grow to fill the window; below the minimum the list scrolls.
            Layout.fillHeight: true
            Layout.minimumHeight: 56
            Layout.maximumHeight: 110
            table: tableRoot
            selected: modelData.puuid === tableRoot.selectedPuuid
            onActivated: tableRoot.playerClicked(modelData.puuid)
            onMenuRequested: tableRoot.playerMenuRequested(modelData.puuid)
        }
    }

    Text {
        visible: tableRoot.players.length === 0
        Layout.fillWidth: true
        Layout.topMargin: 10
        Layout.bottomMargin: 10
        horizontalAlignment: Text.AlignHCenter
        text: "No players yet"
        color: Theme.textMuted
        font.pixelSize: Theme.fontBody
    }
}
