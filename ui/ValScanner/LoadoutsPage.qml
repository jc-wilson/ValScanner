import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: page
    property string selectedWeapon: "Vandal"
    property string variantsFor: ""          // skin id whose variants are showing
    property var ownedList: []
    property var variantList: []

    readonly property var selectedTile: {
        var tiles = backend.loadoutTiles
        for (var i = 0; i < tiles.length; ++i)
            if (tiles[i].weapon === selectedWeapon) return tiles[i]
        return null
    }

    function reloadOwned() {
        ownedList = backend.ownedSkins(selectedWeapon)
        variantsFor = ""
        variantList = []
    }
    onSelectedWeaponChanged: reloadOwned()
    onVisibleChanged: if (visible && (backend.loadoutState === "idle" || backend.loadoutState === "error")) backend.loadLoadouts()
    Connections {
        target: backend
        function onLoadoutChanged() { if (backend.loadoutState === "ready" && page.ownedList.length === 0) page.reloadOwned() }
    }

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 24
        spacing: 24

        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.topMargin: 18
            Layout.bottomMargin: 18
            Layout.fillHeight: true
            spacing: 14

            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Text { text: "Loadouts"; color: Theme.text; font.pixelSize: Theme.fontTitle; font.weight: Font.Bold }
                Item { Layout.preferredWidth: 10 }
                ComboBox {
                    id: presetBox
                    enabled: backend.loadoutState === "ready"
                    Layout.preferredWidth: 220
                    Layout.minimumWidth: 130
                    Layout.fillWidth: true
                    Layout.maximumWidth: 220
                    implicitHeight: 38
                    model: backend.presets
                    currentIndex: Math.max(0, backend.presets.indexOf(backend.currentPreset))
                    onActivated: (index) => backend.selectPreset(backend.presets[index])
                    font.pixelSize: Theme.fontBody
                    background: Rectangle { radius: Theme.radius; color: Theme.card; border.color: presetBox.hovered ? Theme.borderStrong : Theme.border }
                    contentItem: Text {
                        leftPadding: 12
                        text: presetBox.displayText
                        color: Theme.text
                        font: presetBox.font
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                    }
                    indicator: Icon { x: presetBox.width - width - 10; y: (presetBox.height - height) / 2; name: "chevron-down"; color: Theme.textDim; size: 16 }
                    popup: Popup {
                        y: presetBox.height + 4
                        width: presetBox.width
                        padding: 4
                        implicitHeight: Math.min(contentItem.implicitHeight + 8, 320)
                        background: Rectangle { radius: Theme.radius; color: Theme.panel; border.color: Theme.borderStrong }
                        contentItem: ListView {
                            clip: true
                            implicitHeight: contentHeight
                            model: presetBox.popup.visible ? presetBox.delegateModel : null
                        }
                    }
                    delegate: ItemDelegate {
                        id: presetItem
                        required property var modelData
                        required property int index
                        width: presetBox.width - 8
                        height: 36
                        highlighted: presetBox.highlightedIndex === index
                        contentItem: Text { text: presetItem.modelData; color: Theme.text; font.pixelSize: Theme.fontBody; verticalAlignment: Text.AlignVCenter }
                        background: Rectangle { radius: Theme.radius; color: presetItem.highlighted ? Theme.cardHover : "transparent" }
                    }
                }
                AppButton { iconName: "plus"; text: page.width < 1200 ? "New" : "New preset"; enabled: backend.loadoutState === "ready"; onClicked: newPreset.open() }
                IconButton {
                    visible: backend.currentPreset !== "Current Loadout"
                    iconName: "trash"
                    tip: "Delete this preset"
                    iconColour: Theme.danger
                    size: 36
                    onClicked: deleteConfirm.open()
                }
                Item { Layout.fillWidth: true }
            }
            Text {
                visible: backend.loadoutDirty
                text: "Unsaved changes"
                color: Theme.warning
                font.pixelSize: Theme.fontSmall + 1
            }

            // Weapon grid / states.
            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                Column {
                    anchors.centerIn: parent
                    spacing: 12
                    visible: backend.loadoutState !== "ready"
                    Icon { anchors.horizontalCenter: parent.horizontalCenter; name: backend.loadoutState === "error" ? "warning" : "refresh"; color: Theme.textDim; size: 40
                        RotationAnimator on rotation { running: backend.loadoutState === "loading"; from: 0; to: 360; duration: 900; loops: Animation.Infinite }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: backend.loadoutState === "error" ? backend.loadoutMessage : "Loading your skins..."
                        color: Theme.textDim
                        font.pixelSize: Theme.fontBody
                    }
                    AppButton { anchors.horizontalCenter: parent.horizontalCenter; visible: backend.loadoutState === "error"; text: "Try again"; onClicked: backend.loadLoadouts() }
                }

                Flickable {
                    id: gridFlick
                    visible: backend.loadoutState === "ready"
                    anchors.fill: parent
                    clip: true
                    contentHeight: Math.max(height, weaponGrid.implicitHeight)
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                GridLayout {
                    id: weaponGrid
                    width: gridFlick.width
                    height: gridFlick.contentHeight
                    columns: width >= 950 ? 7 : Math.max(3, Math.floor(width / 150))
                    rowSpacing: 1
                    columnSpacing: 1
                    Repeater {
                        model: backend.loadoutTiles
                        delegate: AbstractButton {
                            id: weaponTile
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 128
                            hoverEnabled: true
                            onClicked: page.selectedWeapon = modelData.weapon
                            readonly property bool active: page.selectedWeapon === modelData.weapon
                            background: Rectangle {
                                color: weaponTile.active ? Theme.cardActive : weaponTile.hovered ? Theme.cardHover : Theme.panel
                                Rectangle {
                                    visible: weaponTile.active
                                    width: parent.width
                                    height: 3
                                    color: Theme.accent
                                }
                            }
                            contentItem: Item {
                                Text {
                                    anchors.left: parent.left
                                    anchors.top: parent.top
                                    anchors.margins: 10
                                    text: weaponTile.modelData.weapon
                                    color: weaponTile.active ? Theme.accent : Theme.text
                                    font.pixelSize: Theme.fontBody
                                    font.weight: Font.Bold
                                }
                                Image {
                                    anchors.fill: parent
                                    anchors.topMargin: 36
                                    anchors.bottomMargin: 32
                                    anchors.leftMargin: 8
                                    anchors.rightMargin: 8
                                    id: weaponArt
                                    source: weaponTile.modelData.image
                                    sourceSize: Qt.size(360, 160)
                                    fillMode: Image.PreserveAspectFit
                                    asynchronous: true
                                }
                                Icon {
                                    visible: !weaponArt.source.toString() || weaponArt.status === Image.Error
                                    anchors.centerIn: parent
                                    name: weaponTile.modelData.weapon === "Knife" ? "swords" : "gun"
                                    color: Theme.textMuted
                                    size: 34
                                }
                                Image {
                                    visible: weaponTile.modelData.buddyImage !== ""
                                    anchors.left: parent.left
                                    anchors.bottom: parent.bottom
                                    anchors.margins: 4
                                    width: 26; height: 26
                                    source: weaponTile.modelData.buddyImage
                                    sourceSize: Qt.size(52, 52)
                                    fillMode: Image.PreserveAspectFit
                                }
                                Text {
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom
                                    anchors.margins: 10
                                    width: parent.width - (weaponTile.modelData.buddyImage ? 42 : 20)
                                    horizontalAlignment: Text.AlignRight
                                    text: weaponTile.modelData.name
                                    color: Theme.textMuted
                                    font.pixelSize: Theme.fontSmall
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }
                }
                }
            }
        }

        // Right panel: owned skins for the selected weapon.
        Rectangle {
            Layout.preferredWidth: Math.min(380, Math.max(300, page.width * 0.32))
            Layout.fillHeight: true
            color: Theme.panel
            clip: true

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 18
                spacing: 12

                Text { text: page.selectedWeapon; color: Theme.textDim; font.pixelSize: Theme.fontBody; font.weight: Font.DemiBold }
                Text {
                    text: page.selectedTile ? page.selectedTile.name : ""
                    color: Theme.text
                    font.pixelSize: 26
                    font.weight: Font.Bold
                    wrapMode: Text.WordWrap
                    Layout.fillWidth: true
                }
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 130
                    color: "transparent"
                    Image {
                        anchors.fill: parent
                        anchors.margins: 14
                        source: page.selectedTile ? page.selectedTile.image : ""
                        sourceSize: Qt.size(640, 260)
                        fillMode: Image.PreserveAspectFit
                        asynchronous: true
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    Text {
                        text: page.variantsFor ? "Variants" : "Owned skins"
                        color: Theme.text
                        font.pixelSize: Theme.fontBody + 1
                        font.weight: Font.Bold
                        Layout.fillWidth: true
                    }
                    AppButton { visible: page.variantsFor !== ""; compact: true; kind: "ghost"; iconName: "chevron-left"; text: "All skins"; onClicked: { page.variantsFor = ""; page.variantList = [] } }
                }

                ListView {
                    id: skinList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 0
                    model: page.variantsFor ? page.variantList : page.ownedList
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                    delegate: AbstractButton {
                        id: skinRow
                        required property var modelData
                        width: skinList.width
                        height: 62
                        hoverEnabled: true
                        readonly property bool equipped: page.selectedTile && page.selectedTile.skinId === modelData.id
                        onClicked: {
                            if (!page.variantsFor && modelData.variantCount > 0) {
                                page.variantsFor = modelData.id
                                page.variantList = backend.skinVariants(modelData.id)
                            } else {
                                backend.equipSkin(page.selectedWeapon, modelData.id)
                            }
                        }
                        background: Rectangle {
                            color: skinRow.equipped ? Theme.cardActive : skinRow.hovered ? Theme.cardHover : "transparent"
                            Rectangle { width: parent.width; height: 1; color: Theme.border }
                        }
                        contentItem: RowLayout {
                            spacing: 10
                            Image {
                                Layout.preferredWidth: 110
                                Layout.preferredHeight: 44
                                Layout.leftMargin: 6
                                source: skinRow.modelData.image
                                sourceSize: Qt.size(220, 88)
                                fillMode: Image.PreserveAspectFit
                                asynchronous: true
                            }
                            ColumnLayout {
                                spacing: 1
                                Layout.fillWidth: true
                                Text { text: skinRow.modelData.name; color: Theme.text; font.pixelSize: Theme.fontBody; elide: Text.ElideRight; Layout.fillWidth: true }
                                Text {
                                    visible: !page.variantsFor && skinRow.modelData.variantCount > 0
                                    text: skinRow.modelData.variantCount + (skinRow.modelData.variantCount === 1 ? " variant" : " variants")
                                    color: Theme.textMuted
                                    font.pixelSize: Theme.fontSmall
                                }
                            }
                            Icon { visible: skinRow.equipped; name: "check"; color: Theme.accentHover; size: 18; Layout.rightMargin: 10 }
                            Icon { visible: !skinRow.equipped && !page.variantsFor && skinRow.modelData.variantCount > 0; name: "chevron-right"; color: Theme.textMuted; size: 16; Layout.rightMargin: 10 }
                        }
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: skinList.count === 0 && backend.loadoutState === "ready"
                        text: "You don't own any " + page.selectedWeapon + " skins."
                        color: Theme.textMuted
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8
                    AppButton { visible: backend.loadoutDirty; compact: true; text: "Discard"; onClicked: backend.discardLoadoutChanges() }
                    AppButton {
                        visible: backend.currentPreset !== "Current Loadout"
                        compact: true
                        text: page.width < 1150 ? "Save" : "Save preset"
                        enabled: backend.loadoutDirty
                        onClicked: backend.savePreset()
                    }
                    Item { Layout.fillWidth: true }
                    AppButton {
                        kind: "primary"
                        compact: backend.currentPreset !== "Current Loadout"
                        text: "Apply in game"
                        enabled: backend.loadoutState === "ready"
                        onClicked: backend.applyLoadout()
                    }
                }
            }
        }
    }

    ModalDialog {
        id: newPreset
        title: "New preset"
        iconName: "plus"
        onOpened: { nameField.text = ""; nameField.forceActiveFocus() }
        Text { text: "Saves the skins currently shown as a new preset."; color: Theme.textDim; wrapMode: Text.WordWrap; Layout.fillWidth: true }
        TextField {
            id: nameField
            Layout.fillWidth: true
            placeholderText: "Preset name"
            color: Theme.text
            placeholderTextColor: Theme.textMuted
            font.pixelSize: Theme.fontBody
            background: Rectangle { radius: Theme.radius; color: Theme.card; border.color: nameField.activeFocus ? Theme.accent : Theme.border }
            implicitHeight: 40
            onAccepted: createButton.clicked()
        }
        buttons: [
            AppButton { text: "Cancel"; onClicked: newPreset.close() },
            AppButton { id: createButton; kind: "primary"; text: "Create"; enabled: nameField.text.trim() !== ""; onClicked: { if (backend.createPreset(nameField.text)) newPreset.close() } }
        ]
    }

    ConfirmDialog {
        id: deleteConfirm
        title: "Delete " + backend.currentPreset + "?"
        message: "This removes the preset file. Your loadout in Valorant isn't changed."
        confirmText: "Delete"
        danger: true
        onConfirmed: backend.deletePreset(backend.currentPreset)
    }
}
