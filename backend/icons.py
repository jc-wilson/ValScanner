"""Resource paths and the ``image://icons/<name>/<hex colour>`` provider for QML."""
import os
import sys

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer


def resource_path(relative_path):
    """A bundled file: next to the exe first, then inside it, else the repo."""
    if getattr(sys, "frozen", False):
        external = os.path.join(os.path.dirname(sys.executable), relative_path)
        if os.path.exists(external):
            return external
        return os.path.join(getattr(sys, "_MEIPASS", ""), relative_path)
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), relative_path)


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
