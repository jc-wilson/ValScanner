import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Centered modal card. Put content inside; add buttons via the footer row.
Popup {
    id: dialog
    property string title: ""
    property string iconName: ""
    property color iconColour: Theme.accent
    default property alias body: bodyColumn.data
    property alias buttons: buttonRow.data

    parent: Overlay.overlay
    anchors.centerIn: parent
    width: Math.min(520, parent ? parent.width - 80 : 520)
    modal: true
    focus: true
    padding: 24
    closePolicy: Popup.CloseOnEscape

    Overlay.modal: Rectangle { color: "#aa05080d" }
    background: Rectangle {
        radius: Theme.radiusLarge + 2
        color: Theme.panel
        border.color: Theme.borderStrong
    }
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 120 } }
    exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 90 } }

    contentItem: ColumnLayout {
        spacing: 16
        RowLayout {
            spacing: 10
            visible: dialog.title !== ""
            Icon { visible: dialog.iconName !== ""; name: dialog.iconName; color: dialog.iconColour; size: 22 }
            Text {
                text: dialog.title
                color: Theme.text
                font.pixelSize: Theme.fontLarge + 2
                font.weight: Font.Bold
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
        ColumnLayout {
            id: bodyColumn
            Layout.fillWidth: true
            spacing: 12
        }
        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 4
            spacing: 10
            Item { Layout.fillWidth: true }
            Row { id: buttonRow; spacing: 10 }
        }
    }
}
