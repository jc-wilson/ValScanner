import QtQuick
import QtQuick.Layouts

// A tinted SVG icon from ui/ValScanner/icons.
Image {
    property string name: ""
    property color color: Theme.text
    property int size: 18
    Layout.preferredWidth: size
    Layout.preferredHeight: size
    width: size
    height: size
    sourceSize: Qt.size(size * 2, size * 2)
    source: name ? Theme.icon(name, color) : ""
    fillMode: Image.PreserveAspectFit
    smooth: true
    mipmap: true
}
