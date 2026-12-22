import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Your saved Riot accounts, at the bottom of the sidebar. Click one to swap to it.
ColumnLayout {
    id: root
    spacing: 4

    // Notices a login made in Riot Client itself.
    Timer {
        interval: 3000
        repeat: true
        running: root.visible
        triggeredOnStart: true
        onTriggered: backend.refreshAccounts()
    }

    Text {
        text: backend.switchingAccount ? "Switching..." : "Accounts"
        color: Theme.textMuted
        font.pixelSize: Theme.fontSmall
        font.weight: Font.DemiBold
        Layout.leftMargin: 12
    }

    ListView {
        id: accountList
        Layout.fillWidth: true
        Layout.preferredHeight: Math.min(contentHeight, 144)
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: accountList.contentHeight > accountList.height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff }
        model: backend.accounts
        delegate: AbstractButton {
            id: row
            required property var modelData
            width: accountList.width
            height: 36
            hoverEnabled: true
            enabled: !backend.switchingAccount
            opacity: enabled ? 1 : 0.5
            onClicked: if (!modelData.current) backend.switchAccount(modelData.id)
            background: Rectangle {
                radius: Theme.radius
                color: row.hovered && !row.modelData.current ? Theme.card : "transparent"
            }
            contentItem: RowLayout {
                spacing: 8
                Rectangle {
                    Layout.leftMargin: 12
                    width: 8; height: 8; radius: 4
                    color: row.modelData.current ? Theme.accent : "transparent"
                    border.width: row.modelData.current ? 0 : 1
                    border.color: Theme.textMuted
                }
                Text {
                    text: row.modelData.name
                    textFormat: Text.PlainText
                    color: row.modelData.current ? Theme.text : Theme.textDim
                    font.pixelSize: Theme.fontBody
                    font.weight: row.modelData.current ? Font.DemiBold : Font.Normal
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                IconButton {
                    size: 26
                    opacity: row.hovered || hovered ? 1 : 0
                    iconName: "x"
                    tip: "Remove from this list"
                    onClicked: forgetDialog.showFor(row.modelData.id, row.modelData.name)
                }
            }
        }
    }

    Text {
        visible: backend.accountState === "none" && !backend.switchingAccount
        text: "Log in to Riot Client with \"Stay signed in\" ticked."
        color: Theme.textMuted
        font.pixelSize: Theme.fontSmall
        wrapMode: Text.WordWrap
        Layout.fillWidth: true
        Layout.leftMargin: 12
        Layout.rightMargin: 8
    }

    AppButton {
        visible: backend.accountState !== "none"
        enabled: !backend.switchingAccount
        Layout.fillWidth: true
        Layout.topMargin: 2
        Layout.bottomMargin: 6
        compact: true
        iconName: backend.accountState === "unsaved" ? "save" : "plus"
        text: backend.accountState === "unsaved" ? "Save this account" : "Add account"
        onClicked: backend.accountState === "unsaved" ? nameDialog.open() : addDialog.open()
    }

    ModalDialog {
        id: nameDialog
        title: "Save this account"
        iconName: "save"
        onOpened: { nameField.text = ""; nameField.forceActiveFocus() }
        Text { text: "Give the account you're signed in to a name."; color: Theme.textDim; font.pixelSize: Theme.fontBody; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        TextField {
            id: nameField
            Layout.fillWidth: true
            implicitHeight: 40
            maximumLength: 24
            placeholderText: "Main, Alt..."
            color: Theme.text
            placeholderTextColor: Theme.textMuted
            font.pixelSize: Theme.fontBody
            background: Rectangle { radius: Theme.radius; color: Theme.card; border.color: nameField.activeFocus ? Theme.accent : Theme.border }
            onAccepted: if (saveButton.enabled) saveButton.clicked()
        }
        buttons: [
            AppButton { text: "Cancel"; onClicked: nameDialog.close() },
            AppButton { id: saveButton; kind: "primary"; text: "Save"; enabled: nameField.text.trim() !== ""; onClicked: { backend.saveAccount(nameField.text); nameDialog.close() } }
        ]
    }

    ConfirmDialog {
        id: addDialog
        title: "Add another account?"
        iconName: "plus"
        message: "This closes Valorant and opens Riot Client on its login screen. Log in with <b>Stay signed in</b> ticked, then click <b>Save this account</b> here.<br><br>Don't use Sign out in Riot Client. That can end a saved login."
        confirmText: "Open login screen"
        onConfirmed: backend.addAccount()
    }

    ConfirmDialog {
        id: forgetDialog
        property string account: ""
        function showFor(id, name) { account = id; title = "Remove " + name + "?"; open() }
        iconName: "trash"
        iconColour: Theme.danger
        message: "You'd need to log in again to add it back. Nothing changes on the Riot account itself."
        confirmText: "Remove"
        danger: true
        onConfirmed: backend.forgetAccount(account)
    }
}
