import QtQuick
import QtQuick.Controls

// Standard button. kind: "primary" | "secondary" | "danger" | "ghost".
Button {
    id: control
    property string iconName: ""
    property string kind: "secondary"
    property bool compact: false
    property bool busy: false

    readonly property color fg: kind === "primary" ? Theme.sidebar : kind === "danger" ? Theme.danger : Theme.text
    readonly property color base: kind === "primary" ? Theme.accent
                                 : kind === "danger" ? "transparent"
                                 : kind === "ghost" ? "transparent" : Theme.card
    readonly property color hoverColour: kind === "primary" ? Theme.accentHover
                                        : kind === "danger" ? Theme.dangerSoft
                                        : Theme.cardHover

    implicitHeight: compact ? 32 : 38
    leftPadding: compact ? 10 : 14
    rightPadding: compact ? 10 : 14
    hoverEnabled: true
    font.pixelSize: compact ? Theme.fontSmall + 1 : Theme.fontBody
    font.weight: kind === "primary" ? Font.Bold : Font.DemiBold

    contentItem: Item {
        implicitWidth: row.implicitWidth
        implicitHeight: row.implicitHeight
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 8
            Icon {
                anchors.verticalCenter: parent.verticalCenter
                visible: control.iconName !== "" || control.busy
                name: control.busy ? "refresh" : control.iconName
                color: control.fg
                size: control.compact ? 14 : 16
                RotationAnimator on rotation {
                    running: control.busy
                    from: 0; to: 360; duration: 900; loops: Animation.Infinite
                }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                visible: control.text !== ""
                text: control.text
                font: control.font
                color: control.fg
            }
        }
    }

    background: Rectangle {
        radius: Theme.radius
        color: control.down ? Qt.darker(control.hoverColour, 1.15)
             : control.hovered ? control.hoverColour : control.base
        border.width: control.kind === "secondary" ? 1 : 0
        border.color: control.hovered ? Theme.borderStrong : Theme.border
        opacity: control.enabled ? 1 : 0.45
        Behavior on color { ColorAnimation { duration: 90 } }
    }
}
