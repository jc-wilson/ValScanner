import QtQuick
import QtQuick.Controls

// Small square icon-only button with a tooltip.
AbstractButton {
    id: control
    property string iconName: ""
    property string tip: ""
    property color iconColour: Theme.textDim
    property int size: 30
    implicitWidth: size
    implicitHeight: size
    hoverEnabled: true

    contentItem: Item {
        Icon {
            anchors.centerIn: parent
            name: control.iconName
            color: control.hovered ? Theme.text : control.iconColour
            size: Math.round(control.size * 0.55)
        }
    }
    background: Rectangle {
        radius: Theme.radius
        color: control.down ? Theme.cardActive : control.hovered ? Theme.cardHover : "transparent"
    }
    ToolTip.visible: hovered && tip !== ""
    ToolTip.text: tip
    ToolTip.delay: 250
}
