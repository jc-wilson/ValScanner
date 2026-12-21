pragma Singleton
import QtQuick

// One dark theme for now. Every colour and size the UI uses lives here.
QtObject {
    readonly property color bg: "#0d121b"
    readonly property color sidebar: "#0a0f17"
    readonly property color panel: "#121a26"
    readonly property color card: "#162030"
    readonly property color cardHover: "#1b2739"
    readonly property color cardActive: "#1d2d45"
    readonly property color border: "#22304a"
    readonly property color borderStrong: "#2e3f5e"

    readonly property color text: "#e9eef6"
    readonly property color textDim: "#a3afc2"
    readonly property color textMuted: "#6c7a91"

    readonly property color accent: "#4f8cff"
    readonly property color accentHover: "#6a9dff"
    readonly property color accentSoft: "#1d3358"
    readonly property color danger: "#ff5468"
    readonly property color dangerSoft: "#3a1720"
    readonly property color success: "#35d39a"
    readonly property color warning: "#f5c451"

    // Stat colour bands, same thresholds as the old UI.
    readonly property color bandBad: "#ff5f6f"
    readonly property color bandOk: "#f5c451"
    readonly property color bandGood: "#5fe08a"
    readonly property color bandGreat: "#4fd6ff"

    readonly property int radius: 10
    readonly property int radiusLarge: 14
    readonly property int pad: 16

    readonly property int fontSmall: 12
    readonly property int fontBody: 14
    readonly property int fontLarge: 17
    readonly property int fontTitle: 24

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
