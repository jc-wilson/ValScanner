import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// One player in a team table. Column widths come from the parent TeamTable.
Rectangle {
    id: row
    required property var modelData
    required property var table
    property bool selected: false
    signal activated()
    signal menuRequested()

    readonly property var p: modelData

    // The lobby scan: ms since the beam passed this row (huge when it isn't playing).
    readonly property real scanAge: table.scanTime < 0 ? 10000
        : table.scanTime - table.scanDelay - table.scanSweep * (table.y + y + height / 2) / Math.max(1, table.scanHeight)
    readonly property real scanBar: scanAge >= 320 ? 0 : scanAge <= 0 ? 1 : 1 - ease(scanAge / 320)
    readonly property real scanShown: Math.max(0, Math.min(1, (scanAge - 120) / 100))

    // The website's cubic-bezier(.3, 0, .1, 1).
    function ease(t) {
        var lo = 0, hi = 1, s = t
        for (var i = 0; i < 12; ++i) {
            s = (lo + hi) / 2
            if (0.9 * (1 - s) * (1 - s) * s + 0.3 * (1 - s) * s * s + s * s * s < t) lo = s
            else hi = s
        }
        return 3 * (1 - s) * s * s + s * s * s
    }

    implicitHeight: 62
    color: selected ? Theme.cardActive
         : hover.hovered ? Theme.cardHover
         : p.flagged ? "#26161d"
         : p.isSelf ? Theme.card : "transparent"
    border.width: selected ? 1 : 0
    border.color: Theme.accent

    Rectangle {
        visible: !row.selected
        anchors.bottom: parent.bottom
        width: parent.width
        height: 1
        color: Theme.border
        opacity: 0.55
    }
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { onTapped: row.activated() }
    TapHandler { acceptedButtons: Qt.RightButton; onTapped: row.menuRequested() }

    component StatText: Text {
        property string band: ""
        horizontalAlignment: Text.AlignHCenter
        color: band ? Theme.band(band) : Theme.text
        font.pixelSize: Theme.fontBody
        font.weight: Font.DemiBold
    }

    // Stands in for a detail until the beam has passed, then shrinks to the right.
    component ScanBar: Rectangle {
        property real amount: 0
        property real start: 0
        property real span: 0
        property real middle: 0
        visible: amount > 0
        x: start + span * (1 - amount)
        width: span * amount
        y: Math.round(middle - height / 2)
        height: 14
        color: Theme.border
    }

    ScanBar {
        amount: row.scanBar
        start: cells.x + who.x + nameCell.x
        middle: cells.y + who.y + nameCell.y + nameLine.y + nameLine.height / 2
        span: Math.min(nameCell.width, nameText.width + (tagText.visible ? 6 + tagText.width : 0))
        height: 16
    }
    ScanBar {
        amount: row.scanBar
        start: cells.x + who.x + nameCell.x
        middle: cells.y + who.y + nameCell.y + agentText.y + agentText.height / 2
        span: agentText.implicitWidth
        height: 12
    }
    ScanBar {
        amount: row.scanBar
        start: cells.x + rankCell.x
        middle: cells.y + rankCell.y + rankCell.height / 2
        span: 34 + 10 + rankText.contentWidth
    }
    ScanBar {
        amount: peakCell.visible ? row.scanBar : 0
        start: cells.x + peakCell.x
        middle: cells.y + peakCell.y + peakCell.height / 2
        span: 24 + 8 + Math.max(peakText.contentWidth, peakActText.contentWidth)
    }
    ScanBar {
        amount: row.scanBar
        start: cells.x + recentCell.x
        middle: cells.y + recentCell.y + recentCell.height / 2
        span: recentCell.implicitWidth
    }
    Repeater {
        model: [kdText, acsText, hsText, wlText, gamesText]
        delegate: ScanBar {
            required property var modelData
            amount: modelData.visible ? row.scanBar : 0
            start: cells.x + modelData.x + (modelData.width - modelData.implicitWidth) / 2
            middle: cells.y + modelData.y + modelData.height / 2
            span: modelData.implicitWidth
        }
    }
    ScanBar {
        amount: skinsCell.visible ? row.scanBar : 0
        start: cells.x + skinsCell.x
        middle: cells.y + skinsCell.y + skinsCell.height / 2
        span: skinsCell.implicitWidth
    }

    RowLayout {
        id: cells
        anchors.fill: parent
        anchors.leftMargin: 8
        anchors.rightMargin: 12
        spacing: row.table.gap

        RowLayout {
            id: who
            Layout.fillWidth: false
            spacing: 12

        // Party colour strip.
        Rectangle {
            Layout.preferredWidth: 4
            Layout.preferredHeight: 38
            radius: 2
            color: row.p.partyIndex >= 0 ? row.p.partyColour : "transparent"
            HoverHandler { id: partyHover }
            ToolTip.visible: partyHover.hovered && row.p.partyIndex >= 0
            ToolTip.text: row.p.partyLabel || "Party"
        }

        // Agent icon with account level.
        Item {
            Layout.preferredWidth: 44
            Layout.preferredHeight: 44
            Rectangle { anchors.fill: parent; color: "transparent" }
            Image {
                anchors.fill: parent
                source: row.p.agentIcon
                sourceSize: Qt.size(88, 88)
                fillMode: Image.PreserveAspectFit
                asynchronous: true
            }
            Rectangle {
                visible: row.p.level !== ""
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: -6
                width: levelText.implicitWidth + 8
                height: 15
                radius: 4
                color: Theme.bg
                border.color: Theme.border
                Text {
                    id: levelText
                    anchors.centerIn: parent
                    text: row.p.level
                    color: Theme.textDim
                    font.pixelSize: 10
                    font.weight: Font.Bold
                }
            }
        }

        // Name, tag, badges, agent.
        ColumnLayout {
            id: nameCell
            opacity: row.scanShown
            Layout.fillWidth: false
            Layout.preferredWidth: row.table.nameWidth
            Layout.maximumWidth: row.table.nameWidth
            clip: true
            spacing: 2
            RowLayout {
                id: nameLine
                spacing: 6
                Layout.fillWidth: true
                Text {
                    id: nameText
                    text: row.p.name
                    color: row.p.nameHidden ? Theme.textDim : Theme.text
                    font.pixelSize: Theme.fontBody + 2
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                    Layout.maximumWidth: implicitWidth
                    Layout.minimumWidth: 40
                }
                Text {
                    id: tagText
                    visible: row.p.tag !== ""
                    text: "#" + row.p.tag
                    color: Theme.textMuted
                    font.pixelSize: Theme.fontSmall + 1
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                    Layout.maximumWidth: implicitWidth
                    Layout.minimumWidth: 20
                }
                Icon {
                    visible: row.p.flagged
                    name: "flag"; color: Theme.danger; size: 14
                    HoverHandler { id: flagHover }
                    ToolTip.visible: flagHover.hovered
                    ToolTip.text: row.p.flagReason
                }
                Row {
                    visible: row.p.coPlayCount > 0
                    spacing: 3
                    Icon { name: "together"; color: Theme.textDim; size: 14 }
                    Text { text: row.p.coPlayCount; color: Theme.textDim; font.pixelSize: Theme.fontSmall }
                    HoverHandler { id: coplayHover }
                    ToolTip.visible: coplayHover.hovered
                    ToolTip.text: "Played together " + row.p.coPlayCount + (row.p.coPlayCount === 1 ? " time" : " times")
                }
                Icon {
                    visible: row.p.specialBuddy
                    name: "star"; color: Theme.warning; size: 14
                }
                Image {
                    visible: row.p.remoteIcon !== ""
                    source: row.p.remoteIcon
                    sourceSize: Qt.size(32, 32)
                    Layout.preferredWidth: 16
                    Layout.preferredHeight: 16
                    HoverHandler { id: remoteHover }
                    ToolTip.visible: remoteHover.hovered
                    ToolTip.text: row.p.remoteIconTooltip
                }
                Item { Layout.fillWidth: true }
            }
            Text {
                id: agentText
                text: row.p.agent
                color: Theme.textMuted
                font.pixelSize: Theme.fontSmall + 1
            }
        }

        }

        // Current rank.
        RowLayout {
            id: rankCell
            opacity: row.scanShown
            Layout.fillWidth: false
            Layout.preferredWidth: row.table.rankWidth
            Layout.maximumWidth: row.table.rankWidth
            spacing: 10
            Image {
                source: row.p.rankIcon
                sourceSize: Qt.size(64, 64)
                Layout.preferredWidth: 34
                Layout.preferredHeight: 34
                fillMode: Image.PreserveAspectFit
            }
            ColumnLayout {
                spacing: 4
                Layout.fillWidth: true
                Text {
                    id: rankText
                    text: row.p.rank
                    color: Theme.text
                    font.pixelSize: Theme.fontBody
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                RowLayout {
                    visible: row.p.rr >= 0
                    spacing: 6
                    Rectangle {
                        Layout.preferredWidth: 56
                        Layout.preferredHeight: 4
                        radius: 2
                        color: Theme.border
                        Rectangle {
                            width: parent.width * row.p.rrProgress
                            height: parent.height
                            radius: 2
                            color: Theme.textDim
                        }
                    }
                    Text { text: row.p.rr + " RR"; color: Theme.textMuted; font.pixelSize: Theme.fontSmall - 1 }
                }
            }
        }

        // Peak rank.
        RowLayout {
            id: peakCell
            opacity: row.scanShown
            visible: row.table.showPeak
            Layout.fillWidth: false
            Layout.preferredWidth: row.table.peakWidth
            Layout.maximumWidth: row.table.peakWidth
            spacing: 8
            Image {
                source: row.p.peakRankIcon
                sourceSize: Qt.size(48, 48)
                Layout.preferredWidth: 24
                Layout.preferredHeight: 24
                fillMode: Image.PreserveAspectFit
            }
            ColumnLayout {
                spacing: 1
                Layout.fillWidth: true
                Text { id: peakText; text: row.p.peakRank; color: Theme.textDim; font.pixelSize: Theme.fontSmall + 1; elide: Text.ElideRight; Layout.fillWidth: true }
                Text { id: peakActText; text: row.p.peakAct; color: Theme.textMuted; font.pixelSize: Theme.fontSmall - 1 }
            }
        }

        // Last three RR changes.
        Row {
            id: recentCell
            opacity: row.scanShown
            Layout.preferredWidth: row.table.recentWidth
            spacing: 4
            Repeater {
                model: row.p.rrChanges.slice(0, 3)
                delegate: Pill {
                    required property var modelData
                    text: (modelData > 0 ? "+" : "") + modelData
                    bg: "transparent"
                    fg: modelData > 0 ? Theme.success : modelData < 0 ? Theme.danger : Theme.textDim
                    implicitWidth: 32
                }
            }
            Text {
                visible: row.p.rrChanges.length === 0
                text: "—"
                color: Theme.textMuted
            }
        }

        StatText { id: kdText; opacity: row.scanShown; Layout.preferredWidth: row.table.statWidth; text: row.p.kd; band: row.p.kdBand }
        StatText { id: acsText; opacity: row.scanShown; Layout.preferredWidth: row.table.statWidth; text: row.p.acs; band: row.p.acsBand }
        StatText { id: hsText; opacity: row.scanShown; Layout.preferredWidth: row.table.statWidth; text: row.p.hs === "N/A" ? "N/A" : row.p.hs + "%"; band: row.p.hsBand }
        StatText { id: wlText; opacity: row.scanShown; Layout.preferredWidth: row.table.statWidth; visible: row.table.showWl; text: row.p.wl === "N/A" ? "N/A" : row.p.wl + "%"; band: row.p.wlBand }
        StatText { id: gamesText; opacity: row.scanShown; Layout.preferredWidth: row.table.statWidth; visible: row.table.showGames; text: row.p.games; color: Theme.textDim }

        // Vandal / Phantom preview.
        Row {
            id: skinsCell
            opacity: row.scanShown
            visible: row.table.showSkins
            Layout.preferredWidth: row.table.skinsWidth
            spacing: 6
            Repeater {
                model: [row.p.vandalImage, row.p.phantomImage]
                delegate: Item {
                    required property var modelData
                    width: 62; height: 30
                    Image {
                        anchors.fill: parent
                        source: parent.modelData
                        sourceSize: Qt.size(124, 60)
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: parent.modelData === ""
                        text: "—"
                        color: Theme.textMuted
                    }
                }
            }
        }
    }
}
