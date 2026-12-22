"""Resource paths and the ``image://icons/<name>/<hex colour>`` provider for QML."""
import os

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer

from core.paths import resource_path


class IconProvider(QQuickImageProvider):
    """Renders ui/ValScanner/icons/<name>.svg in any colour, at any size."""

    def __init__(self):
        super().__init__(QQuickImageProvider.Image)
        self._directory = resource_path(os.path.join("ui", "ValScanner", "icons"))
        self._svg_cache = {}

    def _svg(self, name):
        if name not in self._svg_cache:
            path = os.path.join(self._directory, f"{name}.svg")
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    self._svg_cache[name] = handle.read()
            except OSError:
                self._svg_cache[name] = ""
        return self._svg_cache[name]

    def requestImage(self, icon_id, size, requested_size):
        name, _, colour = icon_id.partition("/")
        colour = "#" + (colour.lstrip("#") or "ffffff")
        width = requested_size.width() if requested_size.width() > 0 else 48
        height = requested_size.height() if requested_size.height() > 0 else width
        image = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)
        svg = self._svg(name)
        if svg:
            renderer = QSvgRenderer(QByteArray(svg.replace("currentColor", colour).encode("utf-8")))
            painter = QPainter(image)
            painter.setRenderHint(QPainter.Antialiasing)
            renderer.render(painter)
            painter.end()
        return image
