import QtQuick

// Line graph of rank over time. `graph` comes from backend/rank_graph.py.
Item {
    id: root
    property var graph: ({})
    property string title: ""
    property string emptyText: "No ranked history"
    property bool loading: false

    readonly property var points: graph.points || []
    readonly property var lines: graph.lines || []
    readonly property real low: graph.low || 0
    readonly property real high: graph.high || 1
    readonly property int hovered: hover.hovered && points.length > 0
        ? Math.max(0, Math.min(points.length - 1, Math.round((hover.point.position.x - inset) / Math.max(1, plot.width - inset * 2) * (points.length - 1))))
        : -1
    readonly property int inset: 8

    function px(i) { return points.length < 2 ? plot.width / 2 : inset + i * (plot.width - inset * 2) / (points.length - 1) }
    function py(v) { return plot.height - (v - low) / Math.max(1, high - low) * plot.height }

    Text {
        id: heading
        text: root.title
        color: Theme.text
        font.pixelSize: Theme.fontBody + 1
        font.weight: Font.Bold
    }
    Text {
        anchors.right: parent.right
        anchors.baseline: heading.baseline
        text: root.loading ? "Loading older games..." : root.graph.summary || ""
        color: Theme.textMuted
        font.pixelSize: Theme.fontSmall + 1
    }

    Text {
        anchors.centerIn: parent
        visible: root.points.length === 0
        text: root.loading ? "" : root.emptyText
        color: Theme.textMuted
        font.pixelSize: Theme.fontBody
    }

    Item {
        id: plot
        visible: root.points.length > 0
        anchors.left: parent.left
        anchors.leftMargin: 104
        anchors.right: parent.right
        anchors.top: heading.bottom
        anchors.topMargin: 14
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 22
        HoverHandler { id: hover }

        Repeater {
            model: root.lines
            delegate: Item {
                required property var modelData
                y: Math.round(root.py(modelData.value))
                width: plot.width
                Rectangle { width: parent.width; height: 1; color: Theme.border }
                Text {
                    anchors.right: parent.left
                    anchors.rightMargin: 10
                    anchors.verticalCenter: parent.top
                    text: parent.modelData.label
                    color: Theme.textMuted
                    font.pixelSize: Theme.fontSmall
                }
            }
        }

        Canvas {
            id: canvas
            anchors.fill: parent
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()
            onVisibleChanged: requestPaint()
            Connections {
                target: root
                function onGraphChanged() { canvas.requestPaint() }
            }
            onPaint: {
                var ctx = getContext("2d")
                ctx.reset()
                var pts = root.points
                if (pts.length < 2) return
                ctx.strokeStyle = Theme.accent
                ctx.lineWidth = 2
                ctx.lineJoin = "round"
                ctx.beginPath()
                for (var i = 0; i < pts.length; ++i) {
                    if (i === 0) ctx.moveTo(root.px(i), root.py(pts[i].value))
                    else ctx.lineTo(root.px(i), root.py(pts[i].value))
                }
                ctx.stroke()
            }
        }

        Repeater {
            model: root.points
            delegate: Rectangle {
                required property var modelData
                required property int index
                readonly property bool last: index === root.points.length - 1
                width: index === root.hovered || last ? 10 : root.points.length > 30 ? 4 : 6
                height: width
                radius: width / 2
                x: root.px(index) - width / 2
                y: root.py(modelData.value) - height / 2
                color: modelData.delta < 0 ? Theme.danger : modelData.delta > 0 ? Theme.success : Theme.accent
                border.width: last ? 2 : 0
                border.color: Theme.text
            }
        }

        Rectangle {
            readonly property var p: root.hovered >= 0 ? root.points[root.hovered] : null
            visible: p !== null
            z: 2
            width: tip.implicitWidth + 20
            height: tip.implicitHeight + 14
            x: p ? Math.max(0, Math.min(plot.width - width, root.px(root.hovered) - width / 2)) : 0
            y: p ? (root.py(p.value) - height - 12 >= -20 ? root.py(p.value) - height - 12 : root.py(p.value) + 14) : 0
            radius: Theme.radius
            color: Theme.card
            border.color: Theme.borderStrong
            Column {
                id: tip
                anchors.centerIn: parent
                spacing: 2
                Text { text: parent.parent.p ? parent.parent.p.title : ""; color: Theme.text; font.pixelSize: Theme.fontBody; font.weight: Font.DemiBold }
                Text { text: parent.parent.p ? parent.parent.p.detail : ""; color: Theme.textDim; font.pixelSize: Theme.fontSmall + 1 }
            }
        }

        Text {
            anchors.left: parent.left
            anchors.top: parent.bottom
            anchors.topMargin: 6
            visible: root.points.length > 1
            text: root.points.length ? root.points[0].label : ""
            color: Theme.textMuted
            font.pixelSize: Theme.fontSmall
        }
        Text {
            anchors.right: parent.right
            anchors.top: parent.bottom
            anchors.topMargin: 6
            text: root.points.length ? root.points[root.points.length - 1].label : ""
            color: Theme.textMuted
            font.pixelSize: Theme.fontSmall
        }
    }
}
