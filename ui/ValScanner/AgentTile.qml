import QtQuick
import QtQuick.Controls

// Square agent (or "Random"/role) tile for the Agent Select grid.
AbstractButton {
    id: tile
    property string label
    property string image: ""
    property string iconName: ""
    property bool owned: true
    property bool selected: false
    property bool checkedMark: false
    property real imageScale: 1.0
    hoverEnabled: true
    implicitWidth: 112
    implicitHeight: 132
    opacity: owned ? 1 : 0.35

    background: Rectangle {
        color: tile.selected ? Theme.cardActive : tile.hovered ? Theme.cardHover : "transparent"
        border.width: tile.selected ? 2 : 0
        border.color: tile.selected ? Theme.accent : Theme.border
    }
    contentItem: Item {
        Image {
            visible: tile.image !== ""
            anchors.top: parent.top
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.topMargin: 2 + (1 - tile.imageScale) * (parent.height - 30) / 2
            width: (parent.width - 4) * tile.imageScale
            height: (parent.height - 30) * tile.imageScale
            source: tile.image
            sourceSize: Qt.size(192, 192)
            fillMode: Image.PreserveAspectFit
            asynchronous: true
        }
        Icon {
            visible: tile.image === "" && tile.iconName !== ""
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -12
            name: tile.iconName
            color: Theme.textDim
            size: 44
        }
        Text {
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 5
            anchors.horizontalCenter: parent.horizontalCenter
            width: parent.width - 10
            horizontalAlignment: Text.AlignHCenter
            text: tile.label
            color: tile.selected ? Theme.accent : Theme.text
            font.pixelSize: Theme.fontBody
            font.weight: Font.DemiBold
            elide: Text.ElideRight
        }
        Rectangle {
            visible: tile.checkedMark
            anchors.top: parent.top
            anchors.right: parent.right
            anchors.margins: 6
            width: 22; height: 22; radius: 11
            color: Theme.accent
            Icon { anchors.centerIn: parent; name: "check"; color: Theme.sidebar; size: 14 }
        }
    }
}
