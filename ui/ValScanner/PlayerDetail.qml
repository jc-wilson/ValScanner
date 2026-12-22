import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Right-hand panel with everything about one player.
Rectangle {
    id: panel
    property var player: null
    signal closeRequested()
    signal flagRequested(string puuid, string name)

    readonly property var p: player || ({})
    property var skins: []
    onPlayerChanged: skins = player ? backend.playerSkins(player.puuid) : []

    color: Theme.panel
    border.color: Theme.border
    radius: Theme.radiusLarge
    clip: true

    component Stat: ColumnLayout {
        property string label
        property string value
        property string band: ""
        spacing: 2
        Layout.fillWidth: true
        Text { text: parent.label; color: Theme.textMuted; font.pixelSize: Theme.fontSmall; font.capitalization: Font.AllUppercase; font.weight: Font.DemiBold }
        Text { text: parent.value; color: parent.band ? Theme.band(parent.band) : Theme.text; font.pixelSize: Theme.fontLarge + 2; font.weight: Font.Bold }
    }

    Flickable {
        anchors.fill: parent
        contentHeight: content.implicitHeight + 24
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
            id: content
            width: parent.width
            spacing: 16

            // Agent art banner.
            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 190
                clip: true
                Rectangle {
                    anchors.fill: parent
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: panel.p.partyIndex >= 0 ? Qt.darker(panel.p.partyColour, 2.6) : Theme.accentSoft }
                        GradientStop { position: 1.0; color: Theme.panel }
                    }
                }
                Image {
                    anchors.right: parent.right
                    anchors.rightMargin: -20
                    anchors.top: parent.top
                    height: parent.height + 120
                    width: parent.width * 0.8
                    source: panel.p.agentPortrait || ""
                    fillMode: Image.PreserveAspectCrop
                    verticalAlignment: Image.AlignTop
                    horizontalAlignment: Image.AlignRight
                    asynchronous: true
                    opacity: 0.95
                }
                Rectangle {
                    anchors.bottom: parent.bottom
                    width: parent.width; height: 70
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: "transparent" }
                        GradientStop { position: 1.0; color: Theme.panel }
                    }
                }
                IconButton {
                    anchors.top: parent.top
                    anchors.right: parent.right
                    anchors.margins: 10
                    iconName: "x"
                    tip: "Close"
                    iconColour: Theme.text
                    background: Rectangle { radius: Theme.radius; color: "#99000000" }
                    onClicked: panel.closeRequested()
                }
                ColumnLayout {
                    anchors.left: parent.left
                    anchors.bottom: parent.bottom
                    anchors.leftMargin: 18
                    anchors.bottomMargin: 2
                    spacing: 0
                    Text { text: panel.p.agent || ""; color: Theme.textDim; font.pixelSize: Theme.fontSmall + 1; font.weight: Font.DemiBold }
                    RowLayout {
                        spacing: 6
                        Text { text: panel.p.name || ""; color: Theme.text; font.pixelSize: 26; font.weight: Font.Bold }
                        Text { visible: !!panel.p.tag; text: "#" + (panel.p.tag || ""); color: Theme.textMuted; font.pixelSize: Theme.fontLarge }
                    }
                }
            }

            // Actions.
            RowLayout {
                Layout.leftMargin: 16
                Layout.rightMargin: 16
                spacing: 6
                AppButton { compact: true; iconName: "copy"; text: "Copy name"; onClicked: backend.copyText(panel.p.clipboardName) }
                AppButton { compact: true; iconName: "external"; text: "Tracker"; onClicked: backend.openUrl(panel.p.trackerUrl) }
                AppButton { compact: true; iconName: "external"; text: "VTL"; onClicked: backend.openUrl(panel.p.vtlUrl) }
                Item { Layout.fillWidth: true }
                IconButton {
                    iconName: "flag"
                    iconColour: panel.p.flagged ? Theme.danger : Theme.textDim
                    tip: panel.p.flagged ? "Remove flag (" + panel.p.flagReason + ")" : "Flag this player"
                    onClicked: panel.p.flagged ? backend.unflagPlayer(panel.p.puuid) : panel.flagRequested(panel.p.puuid, panel.p.clipboardName)
                }
            }

            Rectangle {
                visible: !!panel.p.flagged
                Layout.fillWidth: true
                Layout.leftMargin: 16
                Layout.rightMargin: 16
                implicitHeight: flagText.implicitHeight + 16
                radius: Theme.radius
                color: Theme.dangerSoft
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 8
                    Icon { name: "flag"; color: Theme.danger; size: 14 }
                    Text { id: flagText; text: panel.p.flagReason || ""; color: Theme.text; wrapMode: Text.WordWrap; Layout.fillWidth: true; font.pixelSize: Theme.fontSmall + 1 }
                }
            }

            // Rank and peak.
            Item {
                Layout.fillWidth: true
                Layout.leftMargin: 16
                Layout.rightMargin: 16
                implicitHeight: 86
                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 12
                    Image { source: panel.p.rankIcon || ""; sourceSize: Qt.size(112, 112); Layout.preferredWidth: 52; Layout.preferredHeight: 52; fillMode: Image.PreserveAspectFit }
                    ColumnLayout {
                        spacing: 2
                        Layout.fillWidth: true
                        Text { text: panel.p.rank || ""; color: Theme.text; font.pixelSize: Theme.fontLarge + 1; font.weight: Font.Bold }
                        Text { visible: (panel.p.rr || -1) >= 0; text: panel.p.rr + " RR"; color: Theme.textDim; font.pixelSize: Theme.fontSmall + 1 }
                    }
                    Rectangle { Layout.preferredWidth: 1; Layout.fillHeight: true; color: Theme.border }
                    Image { source: panel.p.peakRankIcon || ""; sourceSize: Qt.size(64, 64); Layout.preferredWidth: 30; Layout.preferredHeight: 30; fillMode: Image.PreserveAspectFit }
                    ColumnLayout {
                        spacing: 2
                        Text { text: "Peak"; color: Theme.textMuted; font.pixelSize: Theme.fontSmall; font.capitalization: Font.AllUppercase; font.weight: Font.DemiBold }
                        Text { text: panel.p.peakRank || ""; color: Theme.text; font.pixelSize: Theme.fontBody; font.weight: Font.DemiBold }
                        Text { text: panel.p.peakAct || ""; color: Theme.textMuted; font.pixelSize: Theme.fontSmall }
                    }
                }
            }

            // Stats.
            Item {
                Layout.fillWidth: true
                Layout.leftMargin: 16
                Layout.rightMargin: 16
                implicitHeight: statsGrid.implicitHeight + 28
                GridLayout {
                    id: statsGrid
                    anchors.fill: parent
                    anchors.margins: 14
                    columns: 3
                    rowSpacing: 14
                    Stat { label: "K/D"; value: panel.p.kd || ""; band: panel.p.kdBand || "" }
                    Stat { label: "ACS"; value: panel.p.acs || ""; band: panel.p.acsBand || "" }
                    Stat { label: "HS%"; value: panel.p.hs === "N/A" ? "N/A" : (panel.p.hs || "") + "%"; band: panel.p.hsBand || "" }
                    Stat { label: "Win rate"; value: panel.p.wl === "N/A" ? "N/A" : (panel.p.wl || "") + "%"; band: panel.p.wlBand || "" }
                    Stat { label: "Games"; value: String(panel.p.games === undefined ? "" : panel.p.games) }
                    Stat { label: "Level"; value: panel.p.level || "—" }
                }
            }

            // Recent RR.
            ColumnLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 16
                Layout.rightMargin: 16
                spacing: 8
                Text { text: "Recent RR changes"; color: Theme.text; font.pixelSize: Theme.fontBody + 1; font.weight: Font.Bold }
                Flow {
                    Layout.fillWidth: true
                    spacing: 6
                    Repeater {
                        model: panel.p.rrChanges || []
                        delegate: Pill {
                            required property var modelData
                            text: (modelData > 0 ? "+" : "") + modelData
                            bg: modelData > 0 ? "#173a2e" : modelData < 0 ? "#3d1a22" : Theme.cardHover
                            fg: modelData > 0 ? Theme.success : modelData < 0 ? Theme.danger : Theme.textDim
                            implicitHeight: 26
                            implicitWidth: 46
                            fontSize: Theme.fontBody
                        }
                    }
                    Text { visible: !(panel.p.rrChanges && panel.p.rrChanges.length); text: "No recent competitive games"; color: Theme.textMuted }
                }
            }

            // Skins.
            ColumnLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 16
                Layout.rightMargin: 16
                spacing: 8
                Text { text: "Loadout"; color: Theme.text; font.pixelSize: Theme.fontBody + 1; font.weight: Font.Bold }
                Text { visible: !panel.p.hasLoadout; text: "Loadout unavailable"; color: Theme.textMuted }
                GridLayout {
                    visible: !!panel.p.hasLoadout
                    Layout.fillWidth: true
                    columns: 2
                    rowSpacing: 8
                    columnSpacing: 8
                    Repeater {
                        model: panel.skins
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: 84
                            radius: Theme.radius
                            color: Theme.card
                            border.color: Theme.border
                            Image {
                                anchors.fill: parent
                                anchors.margins: 10
                                anchors.bottomMargin: 26
                                source: modelData.image
                                sourceSize: Qt.size(320, 120)
                                fillMode: Image.PreserveAspectFit
                                asynchronous: true
                            }
                            Image {
                                visible: modelData.buddyImage !== ""
                                anchors.left: parent.left
                                anchors.top: parent.top
                                anchors.margins: 6
                                width: 22; height: 22
                                source: modelData.buddyImage
                                sourceSize: Qt.size(44, 44)
                                fillMode: Image.PreserveAspectFit
                            }
                            Text {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom
                                anchors.margins: 8
                                text: modelData.name
                                color: Theme.textDim
                                font.pixelSize: Theme.fontSmall
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }
        }
    }
}
