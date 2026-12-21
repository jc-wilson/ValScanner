import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    property int currentIndex: 0
    property string logoSource: ""
    signal navigate(int index)

    implicitWidth: 232
    color: Theme.sidebar

    Rectangle { anchors.right: parent.right; width: 1; height: parent.height; color: Theme.border }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 6

        RowLayout {
            Layout.leftMargin: 6
            Layout.topMargin: 6
            Layout.bottomMargin: 18
            spacing: 10
            Image {
                source: root.logoSource
                sourceSize: Qt.size(64, 64)
                Layout.preferredWidth: 30
                Layout.preferredHeight: 30
                fillMode: Image.PreserveAspectFit
                visible: root.logoSource !== ""
            }
            Text {
                text: "ValScanner"
                color: Theme.text
                font.pixelSize: 19
                font.weight: Font.Bold
            }
            Pill {
                visible: backend.demoMode
                text: "DEMO"
                bg: Theme.accentSoft
                fg: Theme.accentHover
                fontSize: 10
            }
        }

        Repeater {
            model: [
                { label: "Live Match", icon: "live" },
                { label: "Loadouts", icon: "gun" },
                { label: "Agent Select", icon: "users" },
                { label: "Settings", icon: "settings" }
            ]
            delegate: AbstractButton {
                id: navButton
                required property var modelData
                required property int index
                readonly property bool active: root.currentIndex === index
                Layout.fillWidth: true
                implicitHeight: 44
                hoverEnabled: true
                onClicked: root.navigate(index)
                background: Rectangle {
                    radius: Theme.radius
                    color: navButton.active ? Theme.accent : navButton.hovered ? Theme.card : "transparent"
                }
                contentItem: RowLayout {
                    spacing: 12
                    Icon {
                        Layout.leftMargin: 12
                        name: navButton.modelData.icon
                        color: navButton.active ? "#ffffff" : Theme.textDim
                        size: 19
                    }
                    Text {
                        text: navButton.modelData.label
                        color: navButton.active ? "#ffffff" : Theme.textDim
                        font.pixelSize: Theme.fontBody + 1
                        font.weight: navButton.active ? Font.DemiBold : Font.Medium
                        Layout.fillWidth: true
                    }
                }
            }
        }

        Item { Layout.fillHeight: true }

        // Connection + status at the bottom.
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: statusColumn.implicitHeight + 24
            radius: Theme.radius
            color: Theme.panel
            border.color: Theme.border
            ColumnLayout {
                id: statusColumn
                anchors.fill: parent
                anchors.margins: 12
                spacing: 6
                RowLayout {
                    spacing: 8
                    Rectangle {
                        width: 8; height: 8; radius: 4
                        color: backend.riotConnected ? Theme.success : Theme.warning
                    }
                    Text {
                        text: backend.riotConnected ? "Riot Client connected" : "Riot Client not connected"
                        color: Theme.textDim
                        font.pixelSize: Theme.fontSmall
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    Icon {
                        visible: backend.appearOffline
                        name: "offline"
                        color: Theme.textMuted
                        size: 14
                        HoverHandler { id: offlineHover }
                        ToolTip.visible: offlineHover.hovered
                        ToolTip.text: "Appear Offline is on"
                    }
                }
                Text {
                    text: backend.status
                    color: Theme.textMuted
                    font.pixelSize: Theme.fontSmall
                    wrapMode: Text.WordWrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
            }
        }
    }
}
