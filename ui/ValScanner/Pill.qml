import QtQuick

// Small rounded label, e.g. "+24" RR change or "YOU".
Rectangle {
    id: root
    property alias text: label.text
    property color fg: Theme.text
    property color bg: Theme.cardHover
    property int fontSize: Theme.fontSmall
    implicitWidth: Math.max(height, label.implicitWidth + 12)
    implicitHeight: 20
    radius: height / 2
    color: bg
    Text {
        id: label
        anchors.centerIn: parent
        color: root.fg
        font.pixelSize: root.fontSize
        font.weight: Font.Bold
    }
}
