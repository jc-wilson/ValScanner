import QtQuick
import QtQuick.Controls

// Number input for the auto-lock delay, in seconds.
Row {
    spacing: 4
    enabled: backend.autoLock
    opacity: enabled ? 1 : 0.45
    IconButton { iconName: "minus"; size: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: backend.setLockDelay(Math.max(0, backend.lockDelay - 0.5)) }
    TextField {
        id: field
        width: 74
        height: 32
        horizontalAlignment: Text.AlignHCenter
        text: backend.lockDelay.toFixed(2) + " s"
        color: Theme.text
        font.pixelSize: Theme.fontBody
        selectByMouse: true
        validator: RegularExpressionValidator { regularExpression: /^\s*\d{0,4}([.,]\d{0,2})?\s*s?\s*$/ }
        background: Rectangle { radius: 8; color: Theme.card; border.color: field.activeFocus ? Theme.accent : Theme.border }
        onEditingFinished: {
            var value = parseFloat(text.replace(",", ".").replace("s", ""))
            if (!isNaN(value)) backend.setLockDelay(value)
            text = Qt.binding(function () { return backend.lockDelay.toFixed(2) + " s" })
            focus = false
        }
    }
    IconButton { iconName: "plus"; size: 28; anchors.verticalCenter: parent.verticalCenter; onClicked: backend.setLockDelay(backend.lockDelay + 0.5) }
}
