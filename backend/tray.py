"""System tray icon, shown only while ValScanner is hidden and waiting for Riot Client."""

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from core.app_identity import APP_NAME


class BackgroundTray:
    def __init__(self, icon_path, on_open, on_quit):
        self._on_open = on_open
        self._menu = QMenu()
        self._menu.addAction(f"Open {APP_NAME}", on_open)
        self._menu.addSeparator()
        self._menu.addAction("Quit now (disconnects Riot chat)", on_quit)
        self.icon = QSystemTrayIcon(QIcon(icon_path))
        self.icon.setContextMenu(self._menu)
        self.icon.activated.connect(self._activated)

    def _activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:   # left click
            self._on_open()

    def show(self, running):
        self.icon.setToolTip(f"{APP_NAME}: waiting for {running} to close"[:127])   # Windows' limit
        self.icon.show()

    def hide(self):
        self.icon.hide()
