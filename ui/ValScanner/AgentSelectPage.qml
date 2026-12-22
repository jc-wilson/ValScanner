import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page
    // "agents": normal picking. "pool": editing the custom random pool.
    // "map": choosing the agent for mapTarget. "maps": the per-map overview.
    property string mode: "agents"
    property var mapTarget: null
    property string roleFilter: "All"

    readonly property var tokens: ["Random", "Duelist", "Initiator", "Controller", "Sentinel"]
    readonly property string shownAgent: backend.selectedAgent

    component SectionLabel: Text {
        color: Theme.textDim
        font.pixelSize: Theme.fontSmall
        font.weight: Font.Bold
        font.capitalization: Font.AllUppercase
        font.letterSpacing: 0.8
    }

    function isToken(name) { return tokens.indexOf(name) >= 0 }
    function tileClicked(name) {
        if (mode === "pool") {
            backend.toggleCustomRandomEntry(name)
        } else if (mode === "map" && mapTarget) {
            backend.setMapSelection(mapTarget.uuid, name)
            mode = "maps"
            mapTarget = null
        } else {
            backend.selectAgent(name)
        }
    }

    onVisibleChanged: if (visible) backend.refreshOwnedAgents()

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 24
        spacing: 24

        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.topMargin: 18
            Layout.bottomMargin: 18
            Layout.fillHeight: true
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                Text {
                    text: page.mode === "maps" ? "Per-map agents" : "Agent Select"
                    color: Theme.text
                    font.pixelSize: Theme.fontTitle
                    font.weight: Font.Bold
                }
                Item { Layout.fillWidth: true }
                AppButton {
                    visible: page.mode === "maps"
                    iconName: "chevron-left"
                    text: "Back to agents"
                    onClicked: page.mode = "agents"
                }
            }

            // Banner for the special picking modes.
            Rectangle {
                visible: page.mode === "pool" || page.mode === "map"
                Layout.fillWidth: true
                implicitHeight: 52
                radius: Theme.radius
                color: Theme.accentSoft
                border.color: Theme.accent
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 16
                    anchors.rightMargin: 8
                    Icon { name: page.mode === "pool" ? "dice" : "map"; color: Theme.accentHover; size: 18 }
                    Text {
                        text: page.mode === "pool"
                              ? "Pick the agents and roles Random can choose from. " + backend.customRandomPool.length + " selected."
                              : "Choose the agent to lock on " + (page.mapTarget ? page.mapTarget.name : "")
                        color: Theme.text
                        font.pixelSize: Theme.fontBody
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    AppButton {
                        compact: true
                        kind: page.mode === "pool" ? "primary" : "secondary"
                        text: page.mode === "pool" ? "Done" : "Cancel"
                        onClicked: { page.mode = page.mode === "map" ? "maps" : "agents"; page.mapTarget = null }
                    }
                }
            }

            // Role filter.
            Rectangle {
                visible: page.mode !== "maps"
                Layout.fillWidth: true
                implicitHeight: 38
                color: "transparent"
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.border }
                RowLayout {
                    anchors.fill: parent
                    anchors.rightMargin: Math.max(0, parent.width - 560)
                    spacing: 4
                    Repeater {
                        model: ["All", "Duelist", "Initiator", "Controller", "Sentinel"]
                        delegate: AbstractButton {
                            id: filterButton
                            required property string modelData
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            hoverEnabled: true
                            onClicked: page.roleFilter = modelData
                            background: Rectangle {
                                color: filterButton.hovered ? Theme.card : "transparent"
                                Rectangle {
                                    visible: page.roleFilter === filterButton.modelData
                                    anchors.bottom: parent.bottom
                                    width: parent.width
                                    height: 2
                                    color: Theme.accent
                                }
                            }
                            contentItem: Text {
                                text: filterButton.modelData
                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter
                                color: page.roleFilter === filterButton.modelData ? Theme.accent : Theme.textDim
                                font.pixelSize: Theme.fontBody
                                font.weight: Font.DemiBold
                            }
                        }
                    }
                }
            }

            // Agent grid: a "Random" strip, then one section per role.
            Flickable {
                id: gridFlick
                visible: page.mode !== "maps"
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentHeight: agentColumn.implicitHeight
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                // Same column count and tile width everywhere so every row lines up.
                readonly property int gridGap: 10
                readonly property int columns: Math.max(4, Math.floor((width + gridGap) / 128))
                readonly property real tileWidth: (width - gridGap * (columns - 1)) / columns

                ColumnLayout {
                    id: agentColumn
                    width: gridFlick.width
                    spacing: 10

                    SectionLabel { text: "Random"; visible: page.roleFilter === "All" }
                    RowLayout {
                        visible: page.roleFilter === "All"
                        Layout.fillWidth: true
                        spacing: gridFlick.gridGap
                        Repeater {
                            model: page.tokens
                            delegate: AbstractButton {
                                id: tokenTile
                                required property string modelData
                                readonly property bool active: page.mode === "agents" && page.shownAgent === modelData && !backend.mapSpecific
                                readonly property bool inPool: page.mode === "pool" && backend.customRandomPool.indexOf(modelData) >= 0
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1
                                implicitHeight: 44
                                hoverEnabled: true
                                onClicked: page.tileClicked(modelData)
                                background: Rectangle {
                                    radius: Theme.radius
                                    color: tokenTile.active ? Theme.cardActive : tokenTile.hovered ? Theme.cardHover : Theme.card
                                    border.width: tokenTile.active || tokenTile.inPool ? 1 : 0
                                    border.color: tokenTile.active || tokenTile.inPool ? Theme.accent : Theme.border
                                }
                                contentItem: Item {
                                    Row {
                                        anchors.centerIn: parent
                                        spacing: page.width < 1000 ? 3 : 10
                                        Icon {
                                            visible: tokenTile.modelData === "Random"
                                            anchors.verticalCenter: parent.verticalCenter
                                            name: "dice"; color: Theme.text; size: page.width < 1000 ? 15 : 20
                                        }
                                        Image {
                                            visible: tokenTile.modelData !== "Random"
                                            anchors.verticalCenter: parent.verticalCenter
                                            source: tokenTile.modelData === "Random" ? "" : backend.roleIcon(tokenTile.modelData)
                                            sourceSize: Qt.size(44, 44)
                                            width: page.width < 1000 ? 15 : 20; height: width
                                            fillMode: Image.PreserveAspectFit
                                        }
                                        Text {
                                            anchors.verticalCenter: parent.verticalCenter
                                            text: tokenTile.modelData
                                            color: Theme.text
                                            font.pixelSize: page.width < 1000 ? 12 : Theme.fontBody
                                            font.weight: Font.DemiBold
                                        }
                                    }
                                }
                            }
                        }
                    }

                    Repeater {
                        model: page.roleFilter === "All" ? ["Duelist", "Initiator", "Controller", "Sentinel"] : [page.roleFilter]
                        delegate: ColumnLayout {
                            id: roleSection
                            required property string modelData
                            Layout.fillWidth: true
                            Layout.topMargin: 8
                            spacing: 10
                            SectionLabel { text: roleSection.modelData + "s" }
                            Grid {
                                columns: gridFlick.columns
                                spacing: gridFlick.gridGap
                                Repeater {
                                    model: backend.agentRoster.filter(function (a) { return a.role === roleSection.modelData })
                                    delegate: AgentTile {
                                        required property var modelData
                                        width: gridFlick.tileWidth
                                        height: Math.round(gridFlick.tileWidth * 1.06)
                                        label: modelData.name
                                        image: modelData.icon
                                        owned: modelData.owned
                                        enabled: modelData.owned || page.mode === "pool"
                                        selected: page.mode === "agents" && page.shownAgent === modelData.name && !backend.mapSpecific
                                        checkedMark: page.mode === "pool" && backend.customRandomPool.indexOf(modelData.name) >= 0
                                        onClicked: page.tileClicked(modelData.name)
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Per-map overview.
            Flickable {
                id: mapsFlick
                visible: page.mode === "maps"
                Layout.fillWidth: true
                Layout.fillHeight: true
                contentHeight: mapsColumn.implicitHeight
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

                ColumnLayout {
                    id: mapsColumn
                    width: mapsFlick.width
                    spacing: 18
                    Text {
                        text: "With Auto-Lock and Map Specific on, ValScanner locks the agent you pick here for each map. Click a map to change it."
                        color: Theme.textDim
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                        font.pixelSize: Theme.fontBody
                    }
                    Repeater {
                        model: backend.mapSections
                        delegate: ColumnLayout {
                            id: section
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 10
                            Text { text: section.modelData.name; color: Theme.text; font.pixelSize: Theme.fontLarge; font.weight: Font.Bold }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 10
                                Repeater {
                                    model: section.modelData.maps
                                    delegate: AbstractButton {
                                        id: mapCard
                                        required property var modelData
                                        width: 220
                                        height: 128
                                        hoverEnabled: true
                                        onClicked: { page.mapTarget = modelData; page.mode = "map" }
                                        background: Rectangle {
                                            radius: Theme.radius
                                            color: Theme.card
                                            border.color: mapCard.hovered ? Theme.accent : Theme.border
                                            clip: true
                                            Image {
                                                anchors.fill: parent
                                                anchors.margins: 1
                                                source: mapCard.modelData.image
                                                fillMode: Image.PreserveAspectCrop
                                                asynchronous: true
                                                opacity: 0.55
                                            }
                                            Rectangle {
                                                anchors.fill: parent
                                                radius: Theme.radius
                                                gradient: Gradient {
                                                    GradientStop { position: 0.3; color: "transparent" }
                                                    GradientStop { position: 1.0; color: "#e0101722" }
                                                }
                                            }
                                        }
                                        contentItem: Item {
                                            Text {
                                                anchors.left: parent.left
                                                anchors.top: parent.top
                                                anchors.margins: 4
                                                text: mapCard.modelData.name
                                                color: Theme.text
                                                font.pixelSize: Theme.fontLarge
                                                font.weight: Font.Bold
                                            }
                                            Row {
                                                anchors.left: parent.left
                                                anchors.bottom: parent.bottom
                                                anchors.margins: 4
                                                spacing: 8
                                                Image {
                                                    visible: mapCard.modelData.selectionIcon !== ""
                                                    source: mapCard.modelData.selectionIcon
                                                    sourceSize: Qt.size(56, 56)
                                                    width: 28; height: 28
                                                    fillMode: Image.PreserveAspectFit
                                                }
                                                Text {
                                                    anchors.verticalCenter: parent.verticalCenter
                                                    width: mapCard.width - 60
                                                    elide: Text.ElideRight
                                                    text: mapCard.modelData.selection || "Not set"
                                                    color: mapCard.modelData.selection ? Theme.text : Theme.textMuted
                                                    font.pixelSize: Theme.fontBody
                                                    font.weight: Font.DemiBold
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // Right panel: chosen agent and lock settings.
        Rectangle {
            id: sidePanel
            Layout.preferredWidth: Math.min(380, Math.max(310, page.width * 0.34))
            Layout.fillHeight: true
            color: Theme.panel
            clip: true

            ColumnLayout {
                anchors.fill: parent
                spacing: 0

                Item {
                    Layout.fillWidth: true
                    // Short windows drop the art so Lock Agent always stays visible.
                    Layout.preferredHeight: sidePanel.height < 720 ? 12 : Math.min(230, sidePanel.height - 470)
                    clip: true
                    Rectangle {
                        anchors.fill: parent
                        anchors.margins: 1
                        radius: Theme.radiusLarge
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: Theme.cardHover }
                            GradientStop { position: 1.0; color: Theme.panel }
                        }
                    }
                    Image {
                        anchors.fill: parent
                        visible: !backend.mapSpecific && !page.isToken(page.shownAgent)
                        source: page.isToken(page.shownAgent) ? "" : backend.agentPortrait(page.shownAgent)
                        fillMode: Image.PreserveAspectCrop
                        verticalAlignment: Image.AlignTop
                        asynchronous: true
                    }
                    Icon {
                        anchors.centerIn: parent
                        visible: backend.mapSpecific || page.isToken(page.shownAgent)
                        name: backend.mapSpecific ? "map" : "dice"
                        color: Theme.textDim
                        size: 84
                    }
                    Rectangle {
                        anchors.bottom: parent.bottom
                        width: parent.width; height: 60
                        gradient: Gradient {
                            GradientStop { position: 0.0; color: "transparent" }
                            GradientStop { position: 1.0; color: Theme.panel }
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 20
                    Layout.rightMargin: 20
                    spacing: 2
                    Text {
                        text: backend.lockLabel
                        color: Theme.text
                        font.pixelSize: 30
                        font.weight: Font.Bold
                    }
                    Text {
                        text: backend.mapSpecific ? "Different agent for each map"
                              : page.shownAgent === "Random" ? (backend.customRandomEnabled ? "Random from your custom pool" : "Random owned agent")
                              : page.isToken(page.shownAgent) ? "Random " + page.shownAgent.toLowerCase()
                              : backend.agentRole(page.shownAgent)
                        color: Theme.textDim
                        font.pixelSize: Theme.fontBody
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 20
                    Layout.rightMargin: 20
                    Layout.topMargin: 10
                    spacing: 0

                    SettingRow {
                        title: "Auto-Lock"
                        description: "Lock automatically when agent select starts"
                        Toggle { checked: backend.autoLock; onToggled: backend.setAutoLock(checked) }
                    }
                    SettingRow {
                        title: "Delay"
                        description: "Seconds to wait before locking. 0 locks immediately."
                        dimmed: !backend.autoLock
                        DelayField {}
                    }
                    SettingRow {
                        title: "Map Specific"
                        description: backend.autoLock ? "Use a different agent for each map" : "Turn on Auto-Lock first"
                        dimmed: !backend.autoLock
                        Row {
                            spacing: 8
                            IconButton { iconName: "chevron-right"; tip: "Choose agents per map"; anchors.verticalCenter: parent.verticalCenter; onClicked: page.mode = "maps" }
                            Toggle { enabled: backend.autoLock; checked: backend.mapSpecific; onToggled: backend.setMapSpecific(checked) }
                        }
                    }
                    SettingRow {
                        title: "Custom random"
                        description: backend.customRandomEnabled ? backend.customRandomPool.length + " agents/roles in the pool" : "Pick from your own pool"
                        Row {
                            spacing: 8
                            IconButton { iconName: "edit"; tip: "Edit the random pool"; anchors.verticalCenter: parent.verticalCenter; onClicked: page.mode = "pool" }
                            Toggle { checked: backend.customRandomEnabled; onToggled: backend.setCustomRandom(checked) }
                        }
                    }
                }

                Item { Layout.fillHeight: true }

                AppButton {
                    Layout.fillWidth: true
                    Layout.margins: 20
                    implicitHeight: 54
                    kind: "primary"
                    iconName: "lock"
                    text: "Lock Agent"
                    font.pixelSize: Theme.fontLarge + 1
                    busy: backend.locking
                    onClicked: backend.lockAgent()
                }
            }
        }
    }
}
