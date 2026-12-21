import QtQuick
import QtQuick.Layouts

// A titled list of players with column headers. Columns hide as it narrows.
ColumnLayout {
    id: tableRoot
    property string title
    property var players: []
    property color accentColour: Theme.accent
    property string selectedPuuid: ""
    signal playerClicked(string puuid)

    readonly property int rankWidth: 170
    readonly property int peakWidth: 140
    readonly property int recentWidth: 108
    readonly property int statWidth: 54
    readonly property int skinsWidth: 132
    readonly property bool showSkins: width > 1240
    readonly property bool showPeak: width > 1020
    readonly property bool showGames: width > 940
    readonly property bool showWl: width > 880

    spacing: 4

    RowLayout {
        Layout.fillWidth: true
        Layout.bottomMargin: 4
        spacing: 10
        Rectangle { Layout.preferredWidth: 4; Layout.preferredHeight: 20; radius: 2; color: tableRoot.accentColour }
        Text { text: tableRoot.title; color: Theme.text; font.pixelSize: Theme.fontLarge + 1; font.weight: Font.Bold }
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
        radius: 8
        color: Theme.panel
        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 8
            anchors.rightMargin: 12
            spacing: 12
            Item { Layout.preferredWidth: 4 }
            Item { Layout.preferredWidth: 44 }
            Header { text: "Player"; Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.minimumWidth: 160 }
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
            table: tableRoot
            selected: modelData.puuid === tableRoot.selectedPuuid
            onActivated: tableRoot.playerClicked(modelData.puuid)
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
