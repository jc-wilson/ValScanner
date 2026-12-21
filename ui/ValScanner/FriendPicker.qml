import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Button showing the chosen friend; opens a searchable list.
AppButton {
    id: picker
    text: backend.queueFriendName || "Select friend"
    iconName: "chevron-down"
    compact: true
    width: 220
    onClicked: { backend.loadFriends(); popup.open() }

    Popup {
        id: popup
        y: picker.height + 6
        x: picker.width - width
        width: 300
        height: 360
        padding: 8
        modal: false
        focus: true
        background: Rectangle { radius: Theme.radius; color: Theme.panel; border.color: Theme.borderStrong }
        onOpened: { search.text = ""; search.forceActiveFocus() }

        contentItem: ColumnLayout {
            spacing: 8
            TextField {
                id: search
                Layout.fillWidth: true
                implicitHeight: 36
                placeholderText: "Search friends"
                color: Theme.text
                placeholderTextColor: Theme.textMuted
                leftPadding: 32
                background: Rectangle { radius: 8; color: Theme.card; border.color: search.activeFocus ? Theme.accent : Theme.border
                    Icon { x: 10; anchors.verticalCenter: parent.verticalCenter; name: "search"; color: Theme.textMuted; size: 14 }
                }
            }
            Text {
                visible: backend.friendsLoading
                text: "Loading friends..."
                color: Theme.textMuted
                Layout.alignment: Qt.AlignHCenter
            }
            ListView {
                id: list
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: backend.friends.filter(function (f) { return f.name.toLowerCase().indexOf(search.text.toLowerCase()) >= 0 })
                ScrollBar.vertical: ScrollBar {}
                delegate: ItemDelegate {
                    id: friendRow
                    required property var modelData
                    width: list.width
                    height: 38
                    onClicked: { backend.selectQueueFriend(modelData.puuid); popup.close() }
                    background: Rectangle { radius: 8; color: friendRow.hovered ? Theme.cardHover : "transparent" }
                    contentItem: RowLayout {
                        Text { text: friendRow.modelData.name; color: Theme.text; font.pixelSize: Theme.fontBody; Layout.fillWidth: true; elide: Text.ElideRight }
                        Icon { visible: friendRow.modelData.puuid === backend.queueFriendPuuid; name: "check"; color: Theme.accentHover; size: 16 }
                    }
                }
                Text {
                    anchors.centerIn: parent
                    visible: list.count === 0 && !backend.friendsLoading
                    text: "No friends found"
                    color: Theme.textMuted
                }
            }
        }
    }
}
