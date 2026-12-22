import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Deep Insight: pick a player, get a dashboard of their ranked games, click a card for the detail.
Item {
    id: page
    property string puuid: ""        // "" shows the player list
    property string section: ""      // "" shows the dashboard

    readonly property var everyone: backend.allyPlayers.concat(backend.enemyPlayers)
    readonly property var player: everyone.find(p => p.puuid === puuid) || null
    readonly property var p: player || ({})
    property var progress: ({})
    property var report: ({})
    readonly property bool ready: progress.state === "ready" && report.cards !== undefined
    readonly property var card: ready ? report.cards.find(c => c.key === section) || null : null
    readonly property bool narrow: width < 1100
    readonly property string waitText: backend.deepWait < 0 ? "Opens 65 seconds after the game starts."
                                     : backend.deepWait > 0 ? "Opens in " + backend.deepWait + " seconds." : ""

    // Opening a player reads their games straight away, unless that's already done.
    function openPlayer(id) {
        section = ""
        puuid = id
        if (!backend.deepStatus(id).state) backend.startDeep(id)
        reload()
    }
    function reload() {
        progress = puuid ? backend.deepStatus(puuid) : ({})
        report = progress.state === "ready" ? backend.deepReport(puuid) : ({})
    }
    function showPlayers() {
        section = ""
        puuid = ""
    }
    function goBack() {
        if (section) section = ""
        else puuid = ""
    }

    onSectionChanged: {
        scroll.contentY = 0
        if (section === "rank" && puuid) backend.loadRankHistory(puuid)
    }
    onPuuidChanged: scroll.contentY = 0
    // The advice depends on the map and their agent, which can arrive after the games do.
    readonly property string context: backend.mapName + "|" + (p.agent || "")
    onContextChanged: if (player) reload()
    // The lobby changed and this player isn't in it any more.
    onPlayerChanged: if (puuid && !player && everyone.length > 0) showPlayers()

    Connections {
        target: backend
        function onDeepChanged(id) { if (id === page.puuid) page.reload() }
        function onRankHistoryLoaded(id) { if (id === page.puuid && page.ready && page.section !== "positioning") page.reload() }
    }
    Shortcut {
        sequences: ["Escape"]
        enabled: page.visible && page.puuid !== ""
        onActivated: page.goBack()
    }

    // --- the player list -----------------------------------------------------------
    component PlayerButton: AbstractButton {
        id: entry
        required property var modelData
        property var status: backend.deepStatus(modelData.puuid)
        Layout.fillWidth: true
        implicitHeight: 62
        hoverEnabled: true
        Accessible.name: modelData.name
        onClicked: page.openPlayer(modelData.puuid)
        Connections {
            target: backend
            function onDeepChanged(id) { if (id === entry.modelData.puuid) entry.status = backend.deepStatus(id) }
        }
        background: Rectangle {
            color: entry.hovered ? Theme.cardHover : entry.modelData.isSelf ? Theme.card : "transparent"
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.border; opacity: 0.55 }
        }
        contentItem: RowLayout {
            spacing: 12
            Image {
                Layout.leftMargin: 8
                Layout.preferredWidth: 44
                Layout.preferredHeight: 44
                source: entry.modelData.agentIcon
                sourceSize: Qt.size(88, 88)
                fillMode: Image.PreserveAspectFit
                asynchronous: true
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2
                Text { Layout.fillWidth: true; text: entry.modelData.name; color: Theme.text; font.pixelSize: Theme.fontBody + 2; font.weight: Font.DemiBold; elide: Text.ElideRight }
                Text { Layout.fillWidth: true; text: entry.modelData.agent; color: Theme.textMuted; font.pixelSize: Theme.fontSmall + 1; elide: Text.ElideRight }
            }
            Text {
                visible: text !== ""
                text: entry.status.state === "ready" ? "Ready" : entry.status.state === "loading" ? "Reading..." : entry.status.state === "waiting" ? "Waiting" : ""
                color: Theme.accent
                font.pixelSize: Theme.fontSmall + 1
                font.weight: Font.DemiBold
            }
            Image {
                Layout.preferredWidth: 30
                Layout.preferredHeight: 30
                source: entry.modelData.rankIcon
                sourceSize: Qt.size(60, 60)
                fillMode: Image.PreserveAspectFit
            }
            Text { Layout.preferredWidth: 96; text: entry.modelData.rank; color: Theme.textDim; font.pixelSize: Theme.fontBody; elide: Text.ElideRight }
            Icon { Layout.rightMargin: 8; name: "chevron-right"; color: Theme.textMuted; size: 18 }
        }
    }

    component TeamList: ColumnLayout {
        id: list
        property string title
        property var players: []
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.alignment: Qt.AlignTop
        spacing: 0
        Text { Layout.bottomMargin: 8; text: list.title; color: Theme.text; font.pixelSize: Theme.fontLarge + 4; font.weight: Font.Bold }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: Theme.borderStrong }
        Repeater {
            model: list.players
            delegate: PlayerButton {}
        }
    }

    // --- dashboard pieces ------------------------------------------------------------
    component TipRow: RowLayout {
        id: insight
        required property var modelData
        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.alignment: Qt.AlignTop
        spacing: 12
        Rectangle { Layout.preferredWidth: 3; Layout.fillHeight: true; color: insight.modelData.sure ? Theme.accent : Theme.borderStrong }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 3
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Text {
                    Layout.fillWidth: true
                    Layout.maximumWidth: implicitWidth
                    text: insight.modelData.title
                    color: Theme.text
                    font.pixelSize: Theme.fontLarge
                    font.weight: Font.Bold
                    elide: Text.ElideRight
                }
                Pill { text: insight.modelData.when; fg: Theme.textDim; bg: Theme.cardHover }
                Pill {
                    visible: !insight.modelData.sure
                    text: "Likely"
                    fg: Theme.textMuted
                    bg: Theme.cardHover
                    HoverHandler { id: likelyHover }
                    ToolTip.visible: likelyHover.hovered
                    ToolTip.text: "Less certain than the others. Based on fewer rounds or a smaller difference."
                }
            }
            Text { Layout.fillWidth: true; text: insight.modelData.advice; color: Theme.text; font.pixelSize: Theme.fontBody; wrapMode: Text.WordWrap }
            Text { Layout.fillWidth: true; text: insight.modelData.evidence; color: Theme.textMuted; font.pixelSize: Theme.fontSmall + 1; wrapMode: Text.WordWrap }
        }
    }

    component AccountCard: AbstractButton {
        id: account
        implicitHeight: accountColumn.implicitHeight + 36
        hoverEnabled: true
        Accessible.name: "Account check"
        onClicked: page.section = "account"
        background: Rectangle {
            radius: Theme.radiusLarge
            color: account.hovered ? Theme.card : Theme.panel
            border.width: 1
            border.color: account.hovered ? Theme.borderStrong : Theme.border
        }
        contentItem: Item {
            ColumnLayout {
                id: accountColumn
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.margins: 18
                spacing: 14
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Icon { name: "search"; color: Theme.accent; size: 17 }
                    Text { Layout.fillWidth: true; text: "Account check"; color: Theme.textDim; font.pixelSize: Theme.fontBody; font.weight: Font.DemiBold }
                    Icon { name: "chevron-right"; color: account.hovered ? Theme.text : Theme.textMuted; size: 16 }
                }
                Repeater {
                    model: page.ready ? page.report.account : []
                    delegate: RowLayout {
                        id: chance
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: 14
                        Text {
                            Layout.preferredWidth: 74
                            text: chance.modelData.value
                            color: chance.modelData.band ? Theme.band(chance.modelData.band) : Theme.text
                            font.pixelSize: 30
                            font.weight: Font.Bold
                        }
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 1
                            Text { Layout.fillWidth: true; text: chance.modelData.title; color: Theme.text; font.pixelSize: Theme.fontBody; font.weight: Font.DemiBold; elide: Text.ElideRight }
                            Text {
                                Layout.fillWidth: true
                                text: chance.modelData.signals.length > 0 ? chance.modelData.signals[0].text : chance.modelData.note
                                color: Theme.textMuted
                                font.pixelSize: Theme.fontSmall + 1
                                wrapMode: Text.WordWrap
                                maximumLineCount: 2
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }
        }
    }

    component SummaryCard: AbstractButton {
        id: tile
        required property var modelData
        readonly property var d: modelData
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.preferredWidth: 1
        padding: 16
        hoverEnabled: true
        Accessible.name: d.title
        onClicked: page.section = d.key
        background: Rectangle {
            radius: Theme.radiusLarge
            color: tile.hovered ? Theme.card : Theme.panel
            border.width: 1
            border.color: tile.hovered ? Theme.borderStrong : Theme.border
        }
        contentItem: ColumnLayout {
            spacing: 0
            RowLayout {
                Layout.fillWidth: true
                spacing: 8
                Icon { name: tile.d.icon; color: Theme.accent; size: 17 }
                Text { Layout.fillWidth: true; text: tile.d.title; color: Theme.textDim; font.pixelSize: Theme.fontBody; font.weight: Font.DemiBold; elide: Text.ElideRight }
                Icon { name: "chevron-right"; color: tile.hovered ? Theme.text : Theme.textMuted; size: 16 }
            }
            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 12
                spacing: 10
                Image {
                    visible: !!tile.d.image
                    Layout.preferredWidth: 42
                    Layout.preferredHeight: 42
                    source: tile.d.image || ""
                    sourceSize: Qt.size(84, 84)
                    fillMode: Image.PreserveAspectFit
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Text {
                        Layout.fillWidth: true
                        text: tile.d.headline.value
                        color: tile.d.headline.band ? Theme.band(tile.d.headline.band) : Theme.text
                        font.pixelSize: 26
                        font.weight: Font.Bold
                        elide: Text.ElideRight
                    }
                    Text {
                        Layout.fillWidth: true
                        text: [tile.d.headline.label, tile.d.headline.note].filter(s => s).join("  ·  ")
                        color: Theme.textMuted
                        font.pixelSize: Theme.fontSmall + 1
                        elide: Text.ElideRight
                    }
                }
            }
            Rectangle { Layout.fillWidth: true; Layout.topMargin: 12; Layout.bottomMargin: 8; implicitHeight: 1; color: Theme.border }
            Repeater {
                model: tile.d.lines
                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.preferredHeight: 25
                    Layout.maximumHeight: 38
                    spacing: 8
                    Text { Layout.fillWidth: true; text: parent.modelData.label; color: Theme.textDim; font.pixelSize: Theme.fontSmall + 1; elide: Text.ElideRight }
                    Text {
                        text: parent.modelData.value
                        color: parent.modelData.band ? Theme.band(parent.modelData.band) : Theme.text
                        font.pixelSize: Theme.fontSmall + 1
                        font.weight: Font.DemiBold
                    }
                    Text { visible: text !== ""; text: parent.modelData.note; color: Theme.textMuted; font.pixelSize: Theme.fontSmall }
                }
            }
            Item { Layout.fillHeight: true }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 18

        // Header for the player list.
        ColumnLayout {
            visible: page.puuid === ""
            Layout.fillWidth: true
            spacing: 4
            Text { text: "Deep Insight"; color: Theme.text; font.pixelSize: Theme.fontTitle; font.weight: Font.Bold }
            Text {
                Layout.fillWidth: true
                text: page.everyone.length > 0 && page.waitText ? page.waitText + " You can pick a player now and it will start by itself."
                                               : page.everyone.length > 0 ? "Pick a player to read their last 50 ranked games."
                                               : "Load into a match, then pick a player here to read their last 50 ranked games."
                color: Theme.textDim
                font.pixelSize: Theme.fontBody
                wrapMode: Text.WordWrap
            }
        }

        // Header for one player.
        RowLayout {
            visible: page.puuid !== ""
            Layout.fillWidth: true
            Layout.fillHeight: false
            spacing: 14
            IconButton {
                iconName: "chevron-left"
                size: 40
                tip: page.section ? "Back to the dashboard (Esc)" : "Back to the players (Esc)"
                iconColour: Theme.text
                onClicked: page.goBack()
            }
            Image {
                Layout.preferredWidth: 56
                Layout.preferredHeight: 56
                source: page.p.agentIcon || ""
                sourceSize: Qt.size(112, 112)
                fillMode: Image.PreserveAspectFit
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    Text {
                        Layout.fillWidth: true
                        Layout.maximumWidth: implicitWidth
                        text: page.p.name || ""
                        color: Theme.text
                        font.pixelSize: 26
                        font.weight: Font.Bold
                        elide: Text.ElideRight
                    }
                    Text { visible: !!page.p.tag; text: "#" + (page.p.tag || ""); color: Theme.textMuted; font.pixelSize: Theme.fontLarge }
                }
                Text {
                    Layout.fillWidth: true
                    text: page.ready ? page.report.summary : page.p.agent || ""
                    color: Theme.textDim
                    font.pixelSize: Theme.fontBody
                    elide: Text.ElideRight
                }
            }
            Repeater {
                model: page.width > 1180 ? [backend.allyPlayers, backend.enemyPlayers] : []
                delegate: Row {
                    id: strip
                    required property var modelData
                    Layout.rightMargin: 8
                    spacing: 4
                    Repeater {
                        model: strip.modelData
                        delegate: AbstractButton {
                            id: pick
                            required property var modelData
                            readonly property bool current: modelData.puuid === page.puuid
                            width: 38; height: 38
                            hoverEnabled: true
                            Accessible.name: modelData.name
                            onClicked: page.openPlayer(modelData.puuid)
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
        }

        // The sections, to move between them without going back.
        Flow {
            visible: page.ready && page.section !== ""
            Layout.fillWidth: true
            spacing: 6
            Repeater {
                model: page.ready ? [{ key: "tips", title: "How to beat them" }, { key: "account", title: "Account check" }].concat(page.report.cards) : []
                delegate: AppButton {
                    required property var modelData
                    compact: true
                    text: modelData.title
                    kind: page.section === modelData.key ? "secondary" : "ghost"
                    onClicked: page.section = modelData.key
                }
            }
        }

        // Reading, or nothing to show.
        Item {
            visible: page.puuid !== "" && !page.ready
            Layout.fillWidth: true
            Layout.fillHeight: true
            Column {
                anchors.centerIn: parent
                spacing: 16
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: page.progress.state === "waiting" ? "Waiting to start"
                        : page.progress.state === "loading" ? "Reading their ranked games"
                        : page.progress.state === "empty" ? "No ranked games" : "Couldn't read their games"
                    color: Theme.text
                    font.pixelSize: Theme.fontLarge + 3
                    font.weight: Font.Bold
                }
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    visible: page.progress.state === "loading"
                    width: 320; height: 6; radius: 3
                    color: Theme.card
                    Rectangle {
                        width: parent.width * (page.progress.total > 0 ? page.progress.done / page.progress.total : 0)
                        height: parent.height; radius: 3
                        color: Theme.accent
                        Behavior on width { NumberAnimation { duration: 150 } }
                    }
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    horizontalAlignment: Text.AlignHCenter
                    text: page.progress.state === "waiting"
                        ? page.waitText + "\nLoading the lobby uses up Riot's request limit, so this gives it time to reset."
                        : page.progress.message || ""
                    color: Theme.textDim
                    font.pixelSize: Theme.fontBody
                }
                AppButton {
                    anchors.horizontalCenter: parent.horizontalCenter
                    visible: page.progress.state === "error"
                    text: "Try again"
                    iconName: "refresh"
                    onClicked: { backend.startDeep(page.puuid); page.reload() }
                }
            }
        }

        Flickable {
            id: scroll
            visible: page.puuid === "" || page.ready
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: width
            contentHeight: content.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            ColumnLayout {
                id: content
                width: scroll.width
                height: page.section === "" ? Math.max(scroll.height, implicitHeight) : implicitHeight
                spacing: 16

                // Players.
                GridLayout {
                    visible: page.puuid === ""
                    Layout.fillWidth: true
                    columns: page.width > 900 ? 2 : 1
                    columnSpacing: 32
                    rowSpacing: 24
                    TeamList { visible: players.length > 0; title: backend.allyTitle; players: backend.allyPlayers }
                    TeamList { visible: players.length > 0; title: backend.enemyTitle; players: backend.enemyPlayers }
                }

                // Tips, and whether it's really them.
                GridLayout {
                    visible: page.ready && page.puuid !== "" && (page.section === "" || page.section === "tips")
                    Layout.fillWidth: true
                    Layout.fillHeight: false
                    columns: page.narrow || page.section === "tips" ? 1 : 2
                    columnSpacing: 14
                    rowSpacing: 14
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        implicitHeight: tipColumn.implicitHeight + 36
                        radius: Theme.radiusLarge
                        color: Theme.panel
                        border.width: 1
                        border.color: Theme.border
                        ColumnLayout {
                            id: tipColumn
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: 18
                            spacing: 16
                            readonly property var tips: page.ready ? page.report.tips : []
                            readonly property var more: page.ready ? page.report.moreTips : []
                            readonly property var habits: page.ready ? page.report.habits : []
                            RowLayout {
                                Layout.fillWidth: true
                                Text { Layout.fillWidth: true; text: "How to beat them"; color: Theme.accent; font.pixelSize: Theme.fontBody + 1; font.weight: Font.Bold }
                                AppButton {
                                    visible: page.section === "" && tipColumn.more.length + tipColumn.habits.length > 0
                                    compact: true
                                    kind: "ghost"
                                    text: "More"
                                    onClicked: page.section = "tips"
                                }
                            }
                            Repeater { model: tipColumn.tips; delegate: TipRow {} }
                            Text {
                                visible: tipColumn.tips.length === 0
                                Layout.fillWidth: true
                                text: page.ready ? page.report.tipNote : ""
                                color: Theme.textDim
                                font.pixelSize: Theme.fontBody
                                wrapMode: Text.WordWrap
                            }
                            Text {
                                visible: page.section === "tips"
                                Layout.fillWidth: true
                                text: "\"Normal\" is the other nine players in the same games, so it's always people around their rank."
                                color: Theme.textMuted
                                font.pixelSize: Theme.fontSmall + 1
                                wrapMode: Text.WordWrap
                            }
                        }
                    }
                    AccountCard {
                        visible: page.section === ""
                        Layout.fillWidth: page.narrow
                        Layout.preferredWidth: 380
                        Layout.fillHeight: true
                    }
                    Rectangle {
                        visible: page.section === "tips" && tipColumn.more.length > 0
                        Layout.fillWidth: true
                        implicitHeight: moreColumn.implicitHeight + 36
                        radius: Theme.radiusLarge
                        color: Theme.panel
                        border.width: 1
                        border.color: Theme.border
                        ColumnLayout {
                            id: moreColumn
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: 18
                            spacing: 16
                            Text { text: "Weaker tips"; color: Theme.text; font.pixelSize: Theme.fontBody + 1; font.weight: Font.Bold }
                            Repeater { model: tipColumn.more; delegate: TipRow {} }
                        }
                    }
                    Rectangle {
                        visible: page.section === "tips" && tipColumn.habits.length > 0
                        Layout.fillWidth: true
                        implicitHeight: habitColumn.implicitHeight + 36
                        radius: Theme.radiusLarge
                        color: Theme.panel
                        border.width: 1
                        border.color: Theme.border
                        ColumnLayout {
                            id: habitColumn
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.top: parent.top
                            anchors.margins: 18
                            spacing: 10
                            Text { text: "Also unusual"; color: Theme.text; font.pixelSize: Theme.fontBody + 1; font.weight: Font.Bold }
                            Repeater {
                                model: tipColumn.habits
                                delegate: RowLayout {
                                    required property var modelData
                                    Layout.fillWidth: true
                                    spacing: 12
                                    Text { Layout.preferredWidth: 110; text: parent.modelData.title; color: Theme.textDim; font.pixelSize: Theme.fontBody; font.weight: Font.DemiBold }
                                    Text { Layout.fillWidth: true; text: parent.modelData.text; color: Theme.textDim; font.pixelSize: Theme.fontBody; wrapMode: Text.WordWrap }
                                }
                            }
                        }
                    }
                }

                // The account check in full.
                GridLayout {
                    visible: page.ready && page.section === "account"
                    Layout.fillWidth: true
                    columns: page.narrow ? 1 : 2
                    columnSpacing: 14
                    rowSpacing: 14
                    Repeater {
                        model: page.ready ? page.report.account : []
                        delegate: Rectangle {
                            id: check
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            Layout.fillHeight: true
                            implicitHeight: checkColumn.implicitHeight + 36
                            radius: Theme.radiusLarge
                            color: Theme.panel
                            border.width: 1
                            border.color: Theme.border
                            ColumnLayout {
                                id: checkColumn
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top
                                anchors.margins: 18
                                spacing: 10
                                Text { text: check.modelData.title; color: Theme.textDim; font.pixelSize: Theme.fontBody + 1; font.weight: Font.Bold }
                                Text { text: check.modelData.value; color: check.modelData.band ? Theme.band(check.modelData.band) : Theme.text; font.pixelSize: 40; font.weight: Font.Bold }
                                Text { Layout.fillWidth: true; Layout.bottomMargin: 6; text: check.modelData.note; color: Theme.textMuted; font.pixelSize: Theme.fontBody; wrapMode: Text.WordWrap }
                                Repeater {
                                    model: check.modelData.signals
                                    delegate: RowLayout {
                                        required property var modelData
                                        Layout.fillWidth: true
                                        spacing: 10
                                        Icon { name: parent.modelData.up ? "plus" : "minus"; color: parent.modelData.up ? Theme.warning : Theme.success; size: 14 }
                                        Text { Layout.fillWidth: true; text: parent.modelData.text; color: Theme.text; font.pixelSize: Theme.fontBody; wrapMode: Text.WordWrap }
                                    }
                                }
                            }
                        }
                    }
                    Text {
                        Layout.columnSpan: page.narrow ? 1 : 2
                        Layout.fillWidth: true
                        text: "These are estimates, not proof. A plus makes it more likely and a minus makes it less likely. Learning a new role or moving to a new PC can look like someone else playing."
                        color: Theme.textMuted
                        font.pixelSize: Theme.fontSmall + 1
                        wrapMode: Text.WordWrap
                    }
                }

                // Dashboard.
                GridLayout {
                    visible: page.ready && page.puuid !== "" && page.section === ""
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    columns: page.narrow ? 2 : 4
                    columnSpacing: 14
                    rowSpacing: 14
                    Repeater {
                        model: page.ready ? page.report.cards : []
                        delegate: SummaryCard {}
                    }
                }

                // One section in detail.
                Flow {
                    visible: page.card !== null && page.card.stats.length > 0
                    Layout.fillWidth: true
                    spacing: 36
                    Repeater {
                        model: page.card ? page.card.stats : []
                        delegate: Column {
                            required property var modelData
                            spacing: 1
                            Text {
                                text: parent.modelData.value
                                color: parent.modelData.band ? Theme.band(parent.modelData.band) : Theme.text
                                font.pixelSize: 28
                                font.weight: Font.Bold
                            }
                            Text { text: parent.modelData.label; color: Theme.textDim; font.pixelSize: Theme.fontSmall + 1 }
                            Text { visible: text !== ""; text: parent.modelData.note; color: Theme.textMuted; font.pixelSize: Theme.fontSmall }
                        }
                    }
                }
                Column {
                    id: blocks
                    visible: page.card !== null
                    Layout.fillWidth: true
                    spacing: 14
                    readonly property int columns: page.width > 1150 ? 3 : page.width > 960 ? 2 : 1
                    readonly property real unit: (width - spacing * (columns - 1)) / columns
                    // Panels side by side until a row is full, so each row can share one height.
                    readonly property var rows: {
                        var out = [], used = columns
                        for (const block of page.card ? page.card.blocks : []) {
                            const span = Math.min(block.width, columns)
                            if (used + span > columns) { out.push([]); used = 0 }
                            out[out.length - 1].push(block)
                            used += span
                        }
                        return out
                    }
                    Repeater {
                        model: blocks.rows
                        delegate: Row {
                            id: blockRow
                            required property var modelData
                            readonly property real tallest: {
                                var height = 0
                                for (let i = 0; i < children.length; ++i) height = Math.max(height, children[i].implicitHeight)
                                return height
                            }
                            spacing: blocks.spacing
                            Repeater {
                                model: blockRow.modelData
                                delegate: DeepBlock {
                                    required property var modelData
                                    readonly property int span: Math.min(modelData.width, blocks.columns)
                                    block: modelData
                                    puuid: page.puuid
                                    width: blocks.unit * span + blocks.spacing * (span - 1)
                                    height: blockRow.tallest
                                }
                            }
                        }
                    }
                }
                Item { visible: page.section !== "" || page.puuid === ""; Layout.fillHeight: true }
            }
        }
    }
}
