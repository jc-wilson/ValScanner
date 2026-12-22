import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// One panel of detail on the Deep Insight page. `block.kind` picks how it is drawn;
// the data comes from backend/deep_view.py.
Rectangle {
    id: root
    property var block: ({})
    property string puuid: ""

    implicitHeight: column.implicitHeight + 32
    radius: Theme.radiusLarge
    color: Theme.panel
    border.width: 1
    border.color: Theme.border

    ColumnLayout {
        id: column
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 16
        spacing: 14
        RowLayout {
            visible: !!root.block.title
            Layout.fillWidth: true
            Text { Layout.fillWidth: true; text: root.block.title || ""; color: Theme.text; font.pixelSize: Theme.fontBody + 1; font.weight: Font.Bold; elide: Text.ElideRight }
            Text { visible: text !== ""; text: root.block.note || ""; color: Theme.textMuted; font.pixelSize: Theme.fontSmall }
        }
        Loader {
            Layout.fillWidth: true
            sourceComponent: ({ compare: compareView, bars: barsView, columns: columnsView, table: tableView, map: mapView, rank: rankView })[root.block.kind] || null
        }
    }

    component BarRow: RowLayout {
        property var row: ({})
        property int labelWidth: 92
        Layout.fillWidth: true
        spacing: 10
        Text { Layout.preferredWidth: parent.labelWidth; Layout.maximumWidth: parent.labelWidth; text: parent.row.label; color: Theme.textDim; font.pixelSize: Theme.fontSmall + 1; elide: Text.ElideRight }
        Item {
            Layout.fillWidth: true
            implicitHeight: 8
            Rectangle { width: parent.width * parent.parent.row.bar; height: parent.height; radius: 2; color: Theme.accent }
        }
        Text { Layout.preferredWidth: 38; horizontalAlignment: Text.AlignRight; text: parent.row.value; color: Theme.text; font.pixelSize: Theme.fontSmall + 1; font.weight: Font.DemiBold }
    }

    // Their number against normal: a bar for them, a tick for everyone else.
    Component {
        id: compareView
        ColumnLayout {
            spacing: 14
            Repeater {
                model: root.block.rows
                delegate: ColumnLayout {
                    id: compareRow
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 6
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Text { Layout.fillWidth: true; text: compareRow.modelData.label; color: Theme.textDim; font.pixelSize: Theme.fontSmall + 1; elide: Text.ElideRight }
                        Text { text: compareRow.modelData.own; color: Theme.text; font.pixelSize: Theme.fontBody; font.weight: Font.Bold }
                        Text { Layout.preferredWidth: 82; horizontalAlignment: Text.AlignRight; text: "Normal " + compareRow.modelData.normal; color: Theme.textMuted; font.pixelSize: Theme.fontSmall }
                    }
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: 6
                        radius: 2
                        color: Theme.cardHover
                        Rectangle { width: parent.width * compareRow.modelData.ownBar; height: parent.height; radius: 2; color: Theme.accent }
                        Rectangle { x: Math.round((parent.width - width) * compareRow.modelData.normalBar); y: -3; width: 2; height: 12; color: Theme.text }
                    }
                }
            }
        }
    }

    Component {
        id: barsView
        ColumnLayout {
            spacing: 11
            Repeater {
                model: root.block.rows
                delegate: BarRow { required property var modelData; row: modelData }
            }
            Text { visible: root.block.rows.length === 0; text: "Nothing to show"; color: Theme.textMuted; font.pixelSize: Theme.fontSmall + 1 }
        }
    }

    Component {
        id: columnsView
        Item {
            implicitHeight: 150
            Row {
                id: columnsRow
                anchors.fill: parent
                spacing: 3
                Repeater {
                    model: root.block.rows
                    delegate: Item {
                        id: slot
                        required property var modelData
                        width: (columnsRow.width - columnsRow.spacing * (root.block.rows.length - 1)) / root.block.rows.length
                        height: columnsRow.height
                        Rectangle {
                            anchors.bottom: parent.bottom
                            anchors.bottomMargin: 22
                            width: parent.width
                            height: Math.max(2, (parent.height - 22) * slot.modelData.bar)
                            radius: 2
                            color: slot.modelData.bar === 0 ? Theme.border : slotHover.hovered ? Theme.accentHover : Theme.accent
                        }
                        Text { anchors.bottom: parent.bottom; text: slot.modelData.label; color: Theme.textMuted; font.pixelSize: Theme.fontSmall }
                        HoverHandler { id: slotHover }
                        ToolTip.visible: slotHover.hovered
                        ToolTip.text: slot.modelData.tip
                    }
                }
            }
        }
    }

    Component {
        id: tableView
        ColumnLayout {
            id: table
            spacing: 0
            readonly property int cellWidth: Math.max(54, Math.min(112, (width - 200) / Math.max(1, root.block.columns.length)))
            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 26
                spacing: 0
                Item { Layout.fillWidth: true }
                Repeater {
                    model: root.block.columns
                    delegate: Text {
                        required property var modelData
                        Layout.preferredWidth: table.cellWidth
                        horizontalAlignment: Text.AlignRight
                        text: modelData
                        color: Theme.textMuted
                        font.pixelSize: Theme.fontSmall
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }
                }
            }
            Repeater {
                model: root.block.rows
                delegate: Item {
                    id: tableRow
                    required property var modelData
                    Layout.fillWidth: true
                    implicitHeight: 44
                    opacity: modelData.faded ? 0.5 : 1
                    HoverHandler { id: rowHover }
                    ToolTip.visible: rowHover.hovered && modelData.faded
                    ToolTip.delay: 400
                    ToolTip.text: "Too few games to read much into"
                    Rectangle { width: parent.width; height: 1; color: Theme.border }
                    RowLayout {
                        anchors.fill: parent
                        spacing: 0
                        Image {
                            visible: !!tableRow.modelData.icon
                            Layout.preferredWidth: 30
                            Layout.preferredHeight: 30
                            Layout.rightMargin: 10
                            source: tableRow.modelData.icon
                            sourceSize: Qt.size(60, 60)
                            fillMode: Image.PreserveAspectFit
                            asynchronous: true
                        }
                        Text { text: tableRow.modelData.label; color: Theme.text; font.pixelSize: Theme.fontBody; font.weight: Font.DemiBold }
                        Text {
                            Layout.fillWidth: true
                            Layout.leftMargin: 10
                            text: tableRow.modelData.note
                            color: tableRow.modelData.note === "Playing now" ? Theme.accent : Theme.textMuted
                            font.pixelSize: Theme.fontSmall
                            elide: Text.ElideRight
                        }
                        Repeater {
                            model: tableRow.modelData.cells
                            delegate: Text {
                                required property var modelData
                                Layout.preferredWidth: table.cellWidth
                                horizontalAlignment: Text.AlignRight
                                text: modelData.text
                                color: modelData.band ? Theme.band(modelData.band) : Theme.text
                                font.pixelSize: Theme.fontBody
                            }
                        }
                    }
                }
            }
        }
    }

    // Kills and deaths on Riot's own map picture.
    Component {
        id: mapView
        ColumnLayout {
            id: mapRoot
            spacing: 12
            property int chosen: 0
            property string side: "def"
            property bool earlyOnly: false
            readonly property var current: root.block.maps[Math.min(chosen, root.block.maps.length - 1)]
            readonly property var dots: current.dots.filter(d => d.side === side && (d.early || !earlyOnly))

            Flow {
                Layout.fillWidth: true
                spacing: 4
                Repeater {
                    model: root.block.maps
                    delegate: AppButton {
                        required property var modelData
                        required property int index
                        compact: true
                        text: modelData.name + " (" + modelData.games + ")"
                        kind: mapRoot.chosen === index ? "secondary" : "ghost"
                        onClicked: mapRoot.chosen = index
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 20
                Rectangle {
                    id: board
                    Layout.preferredWidth: Math.min(460, mapRoot.width * 0.6)
                    Layout.preferredHeight: Layout.preferredWidth
                    Layout.alignment: Qt.AlignTop
                    color: Theme.bg
                    radius: Theme.radius
                    clip: true
                    Image {
                        anchors.fill: parent
                        source: mapRoot.current.image
                        sourceSize: Qt.size(920, 920)
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                        mipmap: true
                        opacity: 0.55
                    }
                    Repeater {
                        model: mapRoot.dots
                        delegate: Rectangle {
                            required property var modelData
                            width: 9; height: 9; radius: 4.5
                            x: board.width * modelData.x - width / 2
                            y: board.height * modelData.y - height / 2
                            color: modelData.won ? Theme.success : "transparent"
                            border.width: modelData.won ? 0 : 2
                            border.color: Theme.danger
                        }
                    }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.alignment: Qt.AlignTop
                    spacing: 12
                    Row {
                        spacing: 4
                        AppButton { compact: true; text: "Defence"; kind: mapRoot.side === "def" ? "secondary" : "ghost"; onClicked: mapRoot.side = "def" }
                        AppButton { compact: true; text: "Attack"; kind: mapRoot.side === "atk" ? "secondary" : "ghost"; onClicked: mapRoot.side = "atk" }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 10
                        Toggle { checked: mapRoot.earlyOnly; onToggled: mapRoot.earlyOnly = checked }
                        Text { Layout.fillWidth: true; text: "First 20 seconds only"; color: Theme.textDim; font.pixelSize: Theme.fontSmall + 1; wrapMode: Text.WordWrap }
                    }
                    Row {
                        spacing: 6
                        Rectangle { width: 9; height: 9; radius: 4.5; color: Theme.success; anchors.verticalCenter: parent.verticalCenter }
                        Text { text: "Kill"; color: Theme.textDim; font.pixelSize: Theme.fontSmall + 1 }
                        Item { width: 8; height: 1 }
                        Rectangle { width: 9; height: 9; radius: 4.5; color: "transparent"; border.width: 2; border.color: Theme.danger; anchors.verticalCenter: parent.verticalCenter }
                        Text { text: "Death"; color: Theme.textDim; font.pixelSize: Theme.fontSmall + 1 }
                    }
                    Text { Layout.topMargin: 6; text: "Most fights at"; color: Theme.text; font.pixelSize: Theme.fontSmall + 1; font.weight: Font.Bold }
                    Repeater {
                        model: mapRoot.current.spots[mapRoot.side]
                        delegate: BarRow { required property var modelData; row: modelData; labelWidth: 130 }
                    }
                }
            }
        }
    }

    Component {
        id: rankView
        GridLayout {
            id: graphs
            property var history: backend.playerRankHistory(root.puuid)
            columns: width > 760 ? 2 : 1
            columnSpacing: 40
            rowSpacing: 20
            Connections {
                target: backend
                function onRankHistoryLoaded(puuid) { if (puuid === root.puuid) graphs.history = backend.playerRankHistory(puuid) }
            }
            RankGraph { Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: 280; title: "Recent games"; graph: graphs.history.recent || ({}); emptyText: "No recent ranked games" }
            RankGraph { Layout.fillWidth: true; Layout.preferredWidth: 1; Layout.preferredHeight: 280; title: "Every act"; graph: graphs.history.career || ({}) }
        }
    }
}
