import QtQuick
import QtQuick.Layouts

// Title + description on the left, any control on the right.
Item {
    id: root
    property string title
    property string description: ""
    property bool dimmed: false
    property int titleWeight: Font.DemiBold
    default property alias control: slot.data
    implicitHeight: Math.max(64, textColumn.implicitHeight + 24)
    Layout.fillWidth: true

    ColumnLayout {
        id: textColumn
        anchors.left: parent.left
        anchors.right: slot.left
        anchors.rightMargin: 16
        anchors.verticalCenter: parent.verticalCenter
        spacing: 3
        Text {
            text: root.title
            color: root.dimmed ? Theme.textMuted : Theme.text
            font.pixelSize: Theme.fontBody + 1
            font.weight: root.titleWeight
            Layout.fillWidth: true
            elide: Text.ElideRight
        }
        Text {
            visible: root.description !== ""
            text: root.description
            color: Theme.textMuted
            font.pixelSize: Theme.fontSmall + 1
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
    }
    Item {
        id: slot
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        width: childrenRect.width
        height: childrenRect.height
    }
    Rectangle {
        anchors.bottom: parent.bottom
        width: parent.width
        height: 1
        color: Theme.border
        opacity: 0.6
    }
}
