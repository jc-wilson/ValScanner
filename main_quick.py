"""ValScanner with the new Qt Quick UI.

    python main_quick.py              normal start
    python main_quick.py --demo       mock data, never touches Riot Client
    python main_quick.py --capture    save real matches to dev/demo_match.json
    python main_quick.py --demo --shots dev/shots
                                      save screenshots of every page and quit
"""
import argparse
import asyncio
import os
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import qasync
from PySide6.QtCore import Q_ARG, QMetaObject, QUrl
from PySide6.QtGui import QFont, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

from backend.controller import AppController
from backend.icons import IconProvider, resource_path
from backend.tray import BackgroundTray
from core.app_identity import APP_ICON_PATH, APP_INSTANCE_KEY, APP_NAME
from core.paths import import_old_settings
from core.resource_cache import seed_runtime_resources
from core.valorant_api_cache import refresh_valorant_api_jsons


def parse_args(argv):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--shots", default="")
    args, _ = parser.parse_known_args(argv)
    return args


def notify_existing_instance(server_name):
    socket = QLocalSocket()
    socket.connectToServer(server_name)
    if not socket.waitForConnected(250):
        return False
    socket.write(b"show")
    socket.flush()
    socket.waitForBytesWritten(250)
    socket.disconnectFromServer()
    return True


def create_activation_server(server_name, on_activate):
    server = QLocalServer()
    if not server.listen(server_name):
        QLocalServer.removeServer(server_name)
        if not server.listen(server_name):
            return None

    def handle():
        while server.hasPendingConnections():
            socket = server.nextPendingConnection()
            if socket is None:
                continue
            socket.readAll()
            on_activate()
            socket.disconnectFromServer()

    server.newConnection.connect(handle)
    return server


def place_window(root, app):
    """Open on one monitor only: maximised if it is 1920x1080 or smaller,
    otherwise a centred 1920x1040 window. Never span two monitors."""
    screen = app.primaryScreen()
    area = screen.availableGeometry()
    if area.width() <= 1920 and area.height() <= 1080:
        root.setGeometry(area.x() + 40, area.y() + 60, min(1600, area.width() - 80), min(900, area.height() - 100))
        root.showMaximized()
    else:
        width, height = 1920, 1040
        root.setGeometry(area.x() + (area.width() - width) // 2, area.y() + (area.height() - height) // 2, width, height)
        root.showNormal()


def file_url(relative_path):
    path = resource_path(relative_path)
    return QUrl.fromLocalFile(path).toString() if os.path.exists(path) else ""


def redirect_output(path):
    """Send stdout/stderr (including Qt and QML warnings) to a log file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    log = open(path, "w", buffering=1, encoding="utf-8", errors="replace")
    for stream, fd in ((sys.stdout, 1), (sys.stderr, 2)):
        try:
            stream.flush()
            os.dup2(log.fileno(), fd)
        except (OSError, ValueError, AttributeError):
            pass
    sys.stdout = sys.stderr = log


async def take_screenshots(root, controller, directory):
    """Save a PNG of each page/state, then exit. Used to review the UI quickly."""
    while controller.loading:
        await asyncio.sleep(0.2)
    await asyncio.sleep(2.5)  # let remote images arrive

    async def shot(name, wait=1.2):
        await asyncio.sleep(wait)
        root.grabWindow().save(os.path.join(directory, f"{name}.png"))
        print(f"[shots] saved {name}.png")

    players = list(controller.allyPlayers) + list(controller.enemyPlayers)
    root.setProperty("currentPage", 0)
    await shot("01_live_match")
    for step in range(1, 5):        # the lobby scan, at four points on its way down
        controller.refresh()
        await shot(f"01c_scan_{step}", wait=0.4 * step)
    await asyncio.sleep(2)
    root.resize(1920, 1000)
    await shot("01b_live_match_1080p", wait=1.5)
    root.resize(1600, 960)
    if len(players) > 1:
        root.setProperty("selectedPuuid", players[1]["puuid"])
        await shot("02_live_match_detail", wait=2.5)
        root.resize(1920, 1000)
        await shot("02b_live_match_detail_1080p", wait=1.5)
        root.resize(1600, 960)
        root.setProperty("selectedPuuid", "")
    controller.setShowLoadouts(True)
    root.setProperty("currentPage", 1)
    await shot("03_loadouts", wait=3.0)
    controller.setShowLoadouts(False)
    root.setProperty("currentPage", 2)
    await shot("04_agent_select", wait=2.5)
    root.resize(1920, 1000)
    await shot("04d_agent_select_1080p", wait=1.5)
    root.resize(1600, 960)
    root.setProperty("agentMode", "maps")
    await shot("04b_agent_maps", wait=2.0)
    root.setProperty("agentMode", "pool")
    await shot("04c_agent_pool", wait=0.8)
    root.setProperty("agentMode", "agents")
    root.setProperty("currentPage", 3)
    await shot("05_settings")
    if players:
        root.setProperty("currentPage", 4)
        await shot("11_deep_players")
        QMetaObject.invokeMethod(root, "openDeep", Q_ARG("QVariant", players[1]["puuid"]))
        await shot("11b_deep_loading", wait=0.3)
        while controller.deepStatus(players[1]["puuid"])["state"] == "loading":
            await asyncio.sleep(0.1)
        await shot("12_deep_dashboard", wait=1.5)
        for card in ["tips", "account"] + [c["key"] for c in controller.deepReport(players[1]["puuid"])["cards"]]:
            root.setProperty("deepSection", card)
            await shot(f"13_deep_{card}", wait=1.5)
        root.setProperty("deepSection", "")
        root.resize(1920, 1000)
        await shot("12b_deep_dashboard_1080p", wait=1.5)
        root.showNormal()
        root.resize(1024, 640)
        await shot("12c_small_deep_dashboard", wait=1.5)
        root.resize(1600, 960)
        for number, player in enumerate(players[2:6]):      # different habits and account checks
            QMetaObject.invokeMethod(root, "openDeep", Q_ARG("QVariant", player["puuid"]))
            while controller.deepStatus(player["puuid"])["state"] == "loading":
                await asyncio.sleep(0.1)
            await shot(f"14_deep_player_{number}", wait=1)
            root.setProperty("deepSection", "account")
            await shot(f"14_deep_player_{number}_account", wait=0.8)
        controller._count_down_deep("demo")     # the wait after loading into a game
        QMetaObject.invokeMethod(root, "openDeep", Q_ARG("QVariant", players[7]["puuid"]))
        await shot("15_deep_waiting")
    root.setProperty("currentPage", 0)
    for dialog in ("restart", "flag", "menu"):
        QMetaObject.invokeMethod(root, "openDialog", Q_ARG("QVariant", dialog))
        await shot(f"06_dialog_{dialog}", wait=0.8)
        QMetaObject.invokeMethod(root, "closeDialogs")
    root.showNormal()
    root.resize(1024, 640)
    root.setProperty("currentPage", 0)
    await shot("07_small_live_match", wait=1.5)
    if len(players) > 1:
        root.setProperty("selectedPuuid", players[1]["puuid"])
        await shot("08_small_live_match_detail", wait=1.5)
        root.setProperty("selectedPuuid", "")
    root.setProperty("currentPage", 2)
    await shot("09_small_agent_select", wait=1.5)
    root.setProperty("currentPage", 1)
    await shot("10_small_loadouts", wait=1.5)
    print("[shots] done", flush=True)
    os._exit(0)


def main():
    args = parse_args(sys.argv[1:])
    if args.shots:
        if os.path.isdir(args.shots):
            for name in os.listdir(args.shots):
                try:
                    os.remove(os.path.join(args.shots, name))
                except OSError:
                    pass
        redirect_output(os.path.join(args.shots, "run.log"))
    QQuickStyle.setStyle("Basic")
    app = QApplication(sys.argv)    # the tray icon and its menu need the Widgets application
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    icon_path = resource_path(APP_ICON_PATH)
    if not os.path.exists(icon_path):
        icon_path = resource_path(os.path.join("assets", "logoone.png"))
    app.setWindowIcon(QIcon(icon_path))
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_NAME)

    instance_key = f"{APP_INSTANCE_KEY}-quick-demo" if args.demo else APP_INSTANCE_KEY
    if not args.shots and notify_existing_instance(instance_key):
        return 0

    # Claim the single-instance name now. Startup downloads take a few seconds, and a
    # second double-click in that time must not launch another copy with its own proxy.
    controller = None
    activation_server = None

    def on_activate():
        if controller is not None:
            controller.restore_from_activation()

    if not args.shots:
        activation_server = create_activation_server(instance_key, on_activate)

    app.setFont(QFont("Segoe UI", 10))
    loop = qasync.QEventLoop(app)
    asyncio.set_event_loop(loop)

    import_old_settings()
    seed_runtime_resources()
    if not args.demo:
        loop.run_until_complete(refresh_valorant_api_jsons())

    controller = AppController(demo=args.demo, capture=args.capture)
    tray = BackgroundTray(icon_path, controller.restore_from_activation, controller.quit_from_background)
    controller.backgroundHoldStarted.connect(tray.show)
    controller.showWindowRequested.connect(tray.hide)

    def on_final_shutdown():
        tray.hide()     # Windows leaves a dead icon behind otherwise
        if activation_server is not None:
            activation_server.close()

    controller.on_final_shutdown = on_final_shutdown
    engine = QQmlApplicationEngine()
    engine.warnings.connect(lambda warnings: [print("QML:", w.toString(), flush=True) for w in warnings])
    engine.addImageProvider("icons", IconProvider())
    engine.addImportPath(resource_path("ui"))
    engine.rootContext().setContextProperty("backend", controller)
    engine.load(QUrl.fromLocalFile(resource_path(os.path.join("ui", "Main.qml"))))
    if not engine.rootObjects():
        print("Failed to load ui/Main.qml")
        return 1
    root = engine.rootObjects()[0]
    root.setProperty("title", f"{APP_NAME} (Demo)" if args.demo else APP_NAME)
    root.setProperty("logoSource", file_url(os.path.join("assets", "logoone.png")))

    app.setQuitOnLastWindowClosed(False)
    controller.start()
    if not args.shots:
        place_window(root, app)
    if args.shots:
        root.showNormal()
        root.resize(1600, 960)
        asyncio.ensure_future(take_screenshots(root, controller, args.shots))

    with loop:
        loop.run_forever()
    # Shutdown already ran (requestClose -> _finalize_shutdown). Leave now rather
    # than wait on any worker thread that is still blocked on the network.
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    sys.exit(main())
