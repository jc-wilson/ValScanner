pragma Singleton
import QtQuick

// One dark theme for now. Every colour and size the UI uses lives here.
QtObject {
    readonly property color bg: "#131416"
    readonly property color sidebar: "#0f1012"
    readonly property color panel: "#191b1e"
    readonly property color card: "#202226"
    readonly property color cardHover: "#292c30"
    readonly property color cardActive: "#392e23"
    readonly property color border: "#303338"
    readonly property color borderStrong: "#545960"

    readonly property color text: "#f4f5f2"
    readonly property color textDim: "#bfc2c6"
    readonly property color textMuted: "#969ba3"

    readonly property color accent: "#efb372"
    readonly property color accentHover: "#ffca93"
    readonly property color accentSoft: "#413020"
    readonly property color visor: "#378ce7"    // the logo's visor, and the lobby scan
    readonly property color danger: "#ff6976"
    readonly property color dangerSoft: "#3a1720"
    readonly property color success: "#35d39a"
    readonly property color warning: "#f5c451"

    // Stat colour bands, same thresholds as the old UI.
    readonly property color bandBad: "#ff5f6f"
    readonly property color bandOk: "#f5c451"
    readonly property color bandGood: "#5fe08a"
    readonly property color bandGreat: "#4fd6ff"

    readonly property int radius: 3
    readonly property int radiusLarge: 4
    readonly property int pad: 16

    readonly property int fontSmall: 12
    readonly property int fontBody: 14
    readonly property int fontLarge: 17
    readonly property int fontTitle: 32

    function band(name) {
        if (name === "bad") return bandBad
        if (name === "ok") return bandOk
        if (name === "good") return bandGood
        if (name === "great") return bandGreat
        return text
    }

    function icon(name, colour) {
        // "#" would start a URL fragment, so the colour goes in without it.
        return "image://icons/" + name + "/" + String(colour).replace("#", "")
    }
}
