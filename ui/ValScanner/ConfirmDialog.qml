import QtQuick
import QtQuick.Layouts

ModalDialog {
    id: dialog
    property string message: ""
    property string confirmText: "OK"
    property string cancelText: "Cancel"
    property bool danger: false
    signal confirmed()
    signal cancelled()

    Text {
        text: dialog.message
        color: Theme.textDim
        font.pixelSize: Theme.fontBody
        wrapMode: Text.WordWrap
        textFormat: Text.StyledText
        Layout.fillWidth: true
    }
    buttons: [
        AppButton { visible: dialog.cancelText !== ""; text: dialog.cancelText; onClicked: { dialog.close(); dialog.cancelled() } },
        AppButton { text: dialog.confirmText; kind: dialog.danger ? "danger" : "primary"; onClicked: { dialog.close(); dialog.confirmed() } }
    ]
}
