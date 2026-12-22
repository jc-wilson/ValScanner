import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ValScanner

ApplicationWindow {
    id: win
    width: 1600
    height: 900
    minimumWidth: 1024
    minimumHeight: 640
    visible: true

    color: Theme.bg
    title: "ValScanner"

    // Set from Python for automated screenshots.
    property alias currentPage: sidebar.currentIndex
    property alias selectedPuuid: livePage.selectedPuuid
    property alias agentMode: agentPage.mode
    property alias deepSection: deepPage.section
    property string logoSource: ""
    property bool wasMaximized: false

    onVisibilityChanged: (state) => {
        if (state === Window.Maximized) wasMaximized = true
        else if (state === Window.Windowed) wasMaximized = false
    }

    function openDeep(puuid) {
        deepPage.openPlayer(puuid)
        sidebar.currentIndex = 4
    }

    function openDialog(name) {
        if (name === "restart") restartDialog.showFor("Riot Client, VALORANT")
        else if (name === "flag") flagDialog.showFor("demo", "Moss#0001")
        else if (name === "menu") livePage.showMenu("")
        else if (name === "update") updateDialog.showFor("2.1")
    }

    function closeDialogs() {
        restartDialog.close(); flagDialog.close(); updateDialog.close(); noticeDialog.close()
    }

    onClosing: (close) => {
        close.accepted = false
        backend.requestClose()
    }

    Connections {
        target: backend
        function onRestartPromptRequested(running) { restartDialog.showFor(running) }
        function onUpdateAvailable(version) { updateDialog.showFor(version) }
        function onNotice(title, message) { noticeDialog.title = title; noticeDialog.message = message; noticeDialog.open() }
        function onBackgroundHoldStarted(running) { backgroundDialog.showFor(running) }
        function onHideWindowRequested() { backgroundDialog.close(); win.hide() }
        function onShowWindowRequested() {
            backgroundDialog.hideAfter = false
            backgroundDialog.close()
            if (win.wasMaximized) win.showMaximized()
            else win.showNormal()
            win.raise()
            win.requestActivate()
        }
    }

    RowLayout {
        anchors.fill: parent
        spacing: 0

        Sidebar {
            id: sidebar
            Layout.fillHeight: true
            logoSource: win.logoSource
            onNavigate: (index) => {
                if (index === 0 && livePage.fullPlayerPage) livePage.selectedPuuid = ""
                if (index === 4 && sidebar.currentIndex === 4) deepPage.showPlayers()
                sidebar.currentIndex = index
            }
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: sidebar.currentIndex
            LiveMatchPage {
                id: livePage
                onFlagRequested: (puuid, name) => flagDialog.showFor(puuid, name)
                onDeepRequested: (puuid) => win.openDeep(puuid)
            }
            LoadoutsPage {}
            AgentSelectPage { id: agentPage }
            SettingsPage {}
            DeepPage { id: deepPage }
        }
    }

    // Loading overlay while icons download.
    Rectangle {
        anchors.fill: parent
        color: Theme.bg
        visible: opacity > 0
        opacity: backend.loading ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 250 } }
        MouseArea { anchors.fill: parent; hoverEnabled: true }
        Column {
            anchors.centerIn: parent
            spacing: 18
            Image {
                anchors.horizontalCenter: parent.horizontalCenter
                source: win.logoSource
                sourceSize: Qt.size(128, 128)
                width: 72; height: 72
                fillMode: Image.PreserveAspectFit
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Loading ValScanner"
                color: Theme.text
                font.pixelSize: Theme.fontLarge + 2
                font.weight: Font.Bold
            }
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 260; height: 6; radius: 3
                color: Theme.card
                Rectangle {
                    width: parent.width * Math.max(0.06, backend.loadingProgress)
                    height: parent.height; radius: 3
                    color: Theme.accent
                    Behavior on width { NumberAnimation { duration: 200 } }
                }
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "Downloading agent, rank and map images"
                color: Theme.textMuted
                font.pixelSize: Theme.fontSmall + 1
            }
        }
    }

    // --- dialogs -----------------------------------------------------------------
    ModalDialog {
        id: restartDialog
        property string running: ""
        function showFor(names) { running = names; open() }
        title: "Restart Riot Client?"
        iconName: "warning"
        iconColour: Theme.warning
        width: 600
        closePolicy: Popup.NoAutoClose

        Text {
            text: "Party detection, Appear Offline and Queue Snipe need Riot Client to restart before ValScanner can finish starting."
            color: Theme.text
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
            font.pixelSize: Theme.fontBody
        }
        Text {
            text: "<b>Currently running:</b> " + restartDialog.running + "<br><br>"
                + "<b>Yes</b> closes Valorant and Riot Client, then launches Valorant for you.<br>"
                + "<b>No</b> keeps ValScanner open, but hidden names, party detection, Appear Offline and Queue Snipe stay off until you restart ValScanner."
            textFormat: Text.StyledText
            color: Theme.textDim
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
            font.pixelSize: Theme.fontBody
        }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: riskText.implicitHeight + 28
            radius: Theme.radius
            color: "#3b0000"
            border.color: "#ff2f2f"
            border.width: 2
            Text {
                id: riskText
                anchors.fill: parent
                anchors.margins: 14
                textFormat: Text.StyledText
                wrapMode: Text.WordWrap
                color: "#ffffff"
                font.pixelSize: Theme.fontBody
                text: "<font color='#ff4a4a'><b>WARNING: LAUNCH AT YOUR OWN RISK</b></font><br><br>"
                    + "There have been cooldowns and account suspensions reported when launching the game through third-party tools.<br><br>"
                    + "By pressing Yes and launching Valorant through ValScanner, you accept full responsibility for any consequences. "
                    + "ValScanner and its developer accept no liability for any account cooldowns, restrictions, suspensions, bans, or other penalties."
            }
        }
        buttons: [
            AppButton { text: "No, keep disabled"; onClicked: { restartDialog.close(); backend.answerRestartPrompt(false) } },
            AppButton { text: "Yes, launch Valorant"; kind: "danger"; onClicked: { restartDialog.close(); backend.answerRestartPrompt(true) } }
        ]
    }

    ModalDialog {
        id: flagDialog
        property string puuid: ""
        property string playerName: ""
        function showFor(id, name) { puuid = id; playerName = name; reasonField.text = ""; open(); reasonField.forceActiveFocus() }
        title: "Flag " + playerName
        iconName: "flag"
        iconColour: Theme.danger
        closePolicy: Popup.CloseOnEscape

        Text {
            text: "Flagged players are highlighted whenever you meet them again. Add a note so you remember why."
            color: Theme.textDim
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }
        TextField {
            id: reasonField
            Layout.fillWidth: true
            implicitHeight: 40
            placeholderText: "Reason (optional)"
            color: Theme.text
            placeholderTextColor: Theme.textMuted
            font.pixelSize: Theme.fontBody
            background: Rectangle { radius: Theme.radius; color: Theme.card; border.color: reasonField.activeFocus ? Theme.accent : Theme.border }
            onAccepted: flagButton.clicked()
        }
        buttons: [
            AppButton { text: "Cancel"; onClicked: flagDialog.close() },
            AppButton { id: flagButton; text: "Flag player"; kind: "danger"; onClicked: { backend.flagPlayer(flagDialog.puuid, reasonField.text); flagDialog.close() } }
        ]
    }

    ConfirmDialog {
        id: updateDialog
        property string version: ""
        function showFor(v) { version = v; open() }
        title: "Update available"
        iconName: "info"
        message: "ValScanner " + version + " is out. You're on " + backend.appVersion + "."
        confirmText: "Get the update"
        cancelText: "Later"
        onConfirmed: backend.openWebsite()
    }

    // Shown when closing while Riot Client still needs the chat proxy.
    ConfirmDialog {
        id: backgroundDialog
        property bool hideAfter: false
        function showFor(running) {
            message = "ValScanner will stay in the background until " + running + " exits, so Riot social features keep working.<br><br>You can reopen it from the icons next to the Windows clock."
            hideAfter = true
            open()
        }
        title: "Closing in background"
        iconName: "info"
        confirmText: "OK"
        cancelText: ""
        onClosed: if (hideAfter) { hideAfter = false; win.hide() }
    }

    ConfirmDialog {
        id: noticeDialog
        iconName: "info"
        confirmText: "OK"
        cancelText: ""
    }
}
