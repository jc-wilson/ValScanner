"""AppController: everything the app does, exposed to QML.

The logic here is lifted from ``frontend/QApplication.py`` (the old Widgets
UI) so the two behave the same. QML reads the properties, calls the slots and
listens to the signals; it never talks to Riot or the disk directly.
"""
import asyncio
import base64
import json
import math
import os
import random
import ssl
import time
import traceback

import aiohttp
import requests
import websockets
from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication

from backend import assets, deep_view, loadouts
from backend import rank_graph
from backend.players import build_row, player_skins, split_teams, starting_side
from core.agent_selection import AGENT_NAMES, ROLE_AGENTS, SELECTION_TOKENS, normalize_random_selections, random_agent_pool
from core.api_client import ValoRank
from core.app_state import (
    APP_STATE_VERSION,
    DEFAULT_INSTALOCK_DELAY_SECONDS,
    MAX_INSTALOCK_DELAY_SECONDS,
    discover_map_asset_uuids,
    get_external_path,
    load_app_state,
    save_app_state,
)
from core.co_play_history import apply_live_match_co_play_history
from core.deep_insight import Lookups, read_match
from core.demo_data import build_demo_friends, build_demo_inventory, build_demo_reports, load_demo_match, save_demo_snapshot
from core.dodge_button import dodge
from core.http_session import SharedSession
from core.instalock_agent import instalock_agent
from core.local_api import LockfileHandler
from core.map_instalock_agent import map_instalock_agent
from core.owned_agents import OwnedAgents
from core.owned_skins import OwnedSkins
from core.party_tracker import PartyTracker
from core.paths import data_root
from core.player_icons import PLAYER_ICON_TIMEOUT_SECONDS, PLAYER_ICONS_URL, normalize_player_icon_rules
from core.player_loadout import PlayerLoadout
from core.presence_mode import PRESENCE_MODE_OFFLINE, PRESENCE_MODE_ONLINE, normalize_presence_mode
from core.queue_snipe import QueueSnipeService
from core.startup_coordinator import AppStartupCoordinator
from core.valorant_uuid import UUIDHandler
from core.weapons import WEAPON_IDS

APP_VERSION = "2.0"        # keep the same as CURRENT_VERSION in frontend/QApplication.py, which names the exe's version
UPDATE_CHECK_URL = "https://ValScanner.com/version.json"
WEBSITE_URL = "https://ValScanner.com/"
DEEP_WAIT_SECONDS = 65     # loading the lobby uses most of the requests Riot allows; they are back by then

ROLE_TOKENS = ["Duelist", "Initiator", "Controller", "Sentinel"]

# Which maps appear under which heading on the map-specific screen.
MAP_SECTION_MAPS = {
    "Competitive": [
        "b529448b-4d60-346e-e89e-00a4c527a405", "2fe4ed3a-450a-948b-6d6b-e89a78e680a9",
        "2bee0dc9-4ffe-519b-1cbd-7fbe763a6047", "2c9d57ec-4431-9c5e-2939-8f9ef6dd5cba",
        "2fb9a4fd-47b8-4e7d-a969-74b4046ebd53", "d960549e-485c-e861-8d71-aa9d1aed12a2",
        "fd267378-4d1d-484f-ff52-77821ed10dc2",
    ],
    "Standard": [
        "224b0a95-48b9-f703-1bd8-67aca101a61f", "7eaecc1b-4337-bbf6-6ab9-04b8f06b3319",
        "92584fbe-486a-b1b2-9faa-39b0f486b498", "1c18ab1f-420d-0d8b-71d0-77ad3c439115",
        "e2ad5c54-4114-a870-9641-8ea21279579a",
    ],
    "Team Deathmatch": [
        "2c09d728-42d5-30d8-43dc-96a05cc7ee9d", "690b3ed2-4dff-945b-8223-6da834e30d24",
        "12452a9d-48c3-0b02-e7eb-0381c3520404", "d6336a5a-428f-c591-98db-c8a291159134",
        "de28aa9b-4cbe-1003-320e-6cb3ec309557",
    ],
}
MAP_SECTION_ORDER = ["Competitive", "Standard", "Team Deathmatch"]
MAP_DISPLAY_NAMES = {
    "12452a9d-48c3-0b02-e7eb-0381c3520404": "Kasbah", "1c18ab1f-420d-0d8b-71d0-77ad3c439115": "Corrode",
    "224b0a95-48b9-f703-1bd8-67aca101a61f": "Abyss", "2bee0dc9-4ffe-519b-1cbd-7fbe763a6047": "Haven",
    "2c09d728-42d5-30d8-43dc-96a05cc7ee9d": "Drift", "2c9d57ec-4431-9c5e-2939-8f9ef6dd5cba": "Bind",
    "2fb9a4fd-47b8-4e7d-a969-74b4046ebd53": "Breeze", "2fe4ed3a-450a-948b-6d6b-e89a78e680a9": "Lotus",
    "690b3ed2-4dff-945b-8223-6da834e30d24": "District", "7eaecc1b-4337-bbf6-6ab9-04b8f06b3319": "Ascent",
    "92584fbe-486a-b1b2-9faa-39b0f486b498": "Sunset", "b529448b-4d60-346e-e89e-00a4c527a405": "Fracture",
    "d6336a5a-428f-c591-98db-c8a291159134": "Piazza", "d960549e-485c-e861-8d71-aa9d1aed12a2": "Split",
    "de28aa9b-4cbe-1003-320e-6cb3ec309557": "Glitch", "e2ad5c54-4114-a870-9641-8ea21279579a": "Icebox",
    "fd267378-4d1d-484f-ff52-77821ed10dc2": "Pearl",
}


def get_map_sections(map_uuids):
    sections, assigned, available = [], set(), set(map_uuids)
    for name in MAP_SECTION_ORDER:
        configured = [uuid for uuid in MAP_SECTION_MAPS.get(name, []) if uuid in available]
        assigned.update(configured)
        sections.append([name, configured])
    leftovers = [uuid for uuid in map_uuids if uuid not in assigned]
    for section in sections:
        if section[0] == "Standard":
            section[1] = section[1] + leftovers
            leftovers = []
            break
    if leftovers:
        sections.append(["Unassigned", leftovers])
    return sections


def is_newer(latest, current):
    """True when version ``latest`` is above ``current`` ("2.0" and "2.0.0" are the same)."""
    def parts(version):
        numbers = [int(part) for part in str(version).split(".")]
        while numbers and numbers[-1] == 0:
            numbers.pop()
        return numbers
    return parts(latest) > parts(current)


def _prop(type_name, attr, signal):
    return Property(type_name, lambda self: getattr(self, attr), notify=signal)


class AppController(QObject):
    # --- change notifications (one per property) -----------------------------
    statusChanged = Signal()
    loadingChanged = Signal()
    playersChanged = Signal()
    lobbyLoaded = Signal()                     # a new lobby is on screen: play the scan once
    rankHistoryLoaded = Signal(str)            # puuid
    deepChanged = Signal(str)                  # puuid: Deep Insight started, moved on or finished
    deepWaitChanged = Signal()
    matchInfoChanged = Signal()
    busyChanged = Signal()
    agentStateChanged = Signal()
    rosterChanged = Signal()
    mapSectionsChanged = Signal()
    socialChanged = Signal()
    friendsChanged = Signal()
    loadoutChanged = Signal()
    showLoadoutsChanged = Signal()
    connectionChanged = Signal()

    # --- events for QML ------------------------------------------------------
    restartPromptRequested = Signal(str)       # running processes
    updateAvailable = Signal(str)              # latest version
    notice = Signal(str, str)                  # title, message
    backgroundHoldStarted = Signal(str)        # running processes; QML hides once acknowledged
    hideWindowRequested = Signal()
    showWindowRequested = Signal()

    def __init__(self, demo=False, capture=False, parent=None):
        super().__init__(parent)
        self._demo = bool(demo)
        self._capture = bool(capture)
        self._tasks = set()
        self._loop = asyncio.get_event_loop()

        self.valo_rank = ValoRank()
        self.dodge_game = dodge()
        self.uuid_handler = UUIDHandler()
        self.uuid_handler.agent_uuid_function()
        self.uuid_handler.skin_uuid_function()
        self.uuid_handler.season_uuid_function()
        self._history_loading = set()
        self._deep = {}                     # puuid -> Deep Insight progress and match summaries
        self._deep_wait = 0                 # seconds until Deep Insight opens. -1: not until a game starts
        self._deep_match_id = None          # the game that count belongs to
        self._deep_wait_task = None
        self.owned_agent_handler = OwnedAgents()

        self.map_asset_uuids = discover_map_asset_uuids()
        state = load_app_state(map_uuids=self.map_asset_uuids)
        self._theme_name = state.get("selected_theme")
        self._presence_mode = normalize_presence_mode(state.get("presence_mode"))
        self._selected_agent = str(state.get("selected_standard_agent", "Random") or "Random")
        self._custom_random_enabled = bool(state.get("custom_random_enabled", False))
        self._custom_random_selections = normalize_random_selections(state.get("custom_random_selections"))
        if self._custom_random_enabled:
            self._selected_agent = "Random"
        self._auto_lock = bool(state.get("auto_lock_enabled", False))
        self._lock_delay = float(state.get("instalock_delay_seconds", DEFAULT_INSTALOCK_DELAY_SECONDS))
        self._map_specific = bool(state.get("map_lock_enabled", False)) and self._auto_lock
        self.valo_rank.instalock_delay_seconds = self._lock_delay
        self._map_agent_selection = dict(state.get("map_agent_selection", {}))
        self._show_loadouts = bool(state.get("show_loadouts", False))
        self._flagged_players = dict(state.get("flagged_players", {}))
        self._co_play_history = dict(state.get("co_play_history", {"by_user": {}}))
        self._queue_friend = QueueSnipeService.normalize_friend(state.get("queue_snipe_selected_friend"))
        self._queue_snipe = False  # never auto-enabled on launch, same as the old UI

        self._status = "Starting..."
        self._loading = True
        self._loading_progress = 0.0
        self._ally_players, self._enemy_players = [], []
        self._ally_title, self._enemy_title = "Your team", "Enemy team"
        self._ally_side, self._enemy_side = "", ""
        self._game_mode, self._server = "", ""
        self._map_name, self._map_image = "", ""
        self._scanned_match_id = None       # the lobby the scan last played for
        self._refreshing = False
        self._loading_more = False
        self._locking = False
        self._dodging = False
        self._party_detection = True
        self._riot_connected = False
        self._friends = []
        self._friends_loading = False
        self._roster = []
        self._map_sections = []
        self.puuid = None
        self._player_icon_rules = {}
        self._player_icons_requested = False

        self._loadout_skins, self._loadout_buddies, self._owned_items = {}, {}, None
        self._loadout_tiles = []
        self._presets = [loadouts.CURRENT_LOADOUT]
        self._current_preset = loadouts.CURRENT_LOADOUT
        self._loadout_state = "idle"        # idle | loading | ready | error
        self._loadout_message = ""
        self._loadout_dirty = False
        presets_dir = os.path.join("dev", "demo_loadouts") if self._demo else "loadouts"
        self.preset_store = loadouts.PresetStore(get_external_path(presets_dir))

        self.startup_coordinator = AppStartupCoordinator(self._set_status)
        self.startup_coordinator.mitm_service.set_presence_mode(self._presence_mode)
        self.party_tracker = PartyTracker.get()
        self.party_tracker.subscribe(self._on_party_data_updated)
        self.queue_snipe_service = QueueSnipeService(self.party_tracker)
        self._queue_presence_callback = self.queue_snipe_service.handle_presence_update
        self.party_tracker.subscribe(self._queue_presence_callback)
        self._party_refresh_scheduled = False

        self.ws_task = None
        self.seen_prematch_ids, self.seen_match_ids = set(), set()
        self._restart_answer = None
        self._start_task = None
        self._lock_task = None
        self._close_task = None
        self._background_helper_task = None
        self.on_final_shutdown = None       # set by main_quick: frees the single-instance name
        self._final_shutdown_started = False

        self._rebuild_roster()
        self._rebuild_map_sections()

    # ======================================================================
    # Helpers
    # ======================================================================
    def _spawn(self, coro):
        task = asyncio.ensure_future(coro)
        self._tasks.add(task)

        def done(finished):
            self._tasks.discard(finished)
            if not finished.cancelled() and finished.exception() is not None:
                exc = finished.exception()
                print("Background task failed:", "".join(traceback.format_exception(exc)))
        task.add_done_callback(done)
        return task

    def _set(self, attr, value, signal):
        if getattr(self, attr) != value:
            setattr(self, attr, value)
            signal.emit()

    def _set_status(self, message):
        self._set("_status", str(message), self.statusChanged)

    def _persist(self):
        if self._demo:
            return
        payload = {
            "version": APP_STATE_VERSION,
            "selected_theme": self._theme_name,
            "presence_mode": self._presence_mode,
            "selected_standard_agent": self._selected_agent or "Random",
            "custom_random_enabled": self._custom_random_enabled,
            "custom_random_selections": list(self._custom_random_selections),
            "auto_lock_enabled": self._auto_lock,
            "instalock_delay_seconds": self._lock_delay,
            "map_lock_enabled": self._map_specific,
            "show_loadouts": self._show_loadouts,
            "queue_snipe_enabled": self._queue_snipe and self._queue_friend is not None,
            "queue_snipe_selected_friend": dict(self._queue_friend) if self._queue_friend else None,
            "flagged_players": {str(k): dict(v) if isinstance(v, dict) else v for k, v in self._flagged_players.items()},
            "co_play_history": dict(self._co_play_history or {"by_user": {}}),
            "map_agent_selection": dict(self._map_agent_selection or {}),
        }
        try:
            save_app_state(payload, map_uuids=self.map_asset_uuids)
        except OSError as exc:
            print(f"Could not save settings: {exc}")

    # ======================================================================
    # Properties
    # ======================================================================
    demoMode = Property(bool, lambda self: self._demo, constant=True)
    appVersion = Property(str, lambda self: APP_VERSION, constant=True)
    status = _prop(str, "_status", statusChanged)
    loading = _prop(bool, "_loading", loadingChanged)
    loadingProgress = _prop(float, "_loading_progress", loadingChanged)

    allyPlayers = _prop("QVariantList", "_ally_players", playersChanged)
    enemyPlayers = _prop("QVariantList", "_enemy_players", playersChanged)
    allyTitle = _prop(str, "_ally_title", playersChanged)
    enemyTitle = _prop(str, "_enemy_title", playersChanged)
    allySide = _prop(str, "_ally_side", playersChanged)
    enemySide = _prop(str, "_enemy_side", playersChanged)
    gameMode = _prop(str, "_game_mode", matchInfoChanged)
    server = _prop(str, "_server", matchInfoChanged)
    mapName = _prop(str, "_map_name", matchInfoChanged)
    mapImage = _prop(str, "_map_image", matchInfoChanged)
    deepWait = _prop(int, "_deep_wait", deepWaitChanged)

    refreshing = _prop(bool, "_refreshing", busyChanged)
    loadingMore = _prop(bool, "_loading_more", busyChanged)
    locking = _prop(bool, "_locking", busyChanged)
    dodging = _prop(bool, "_dodging", busyChanged)

    selectedAgent = _prop(str, "_selected_agent", agentStateChanged)
    autoLock = _prop(bool, "_auto_lock", agentStateChanged)
    lockDelay = _prop(float, "_lock_delay", agentStateChanged)
    maxLockDelay = Property(float, lambda self: MAX_INSTALOCK_DELAY_SECONDS, constant=True)
    mapSpecific = _prop(bool, "_map_specific", agentStateChanged)
    customRandomEnabled = _prop(bool, "_custom_random_enabled", agentStateChanged)
    customRandomPool = _prop("QVariantList", "_custom_random_selections", agentStateChanged)
    agentRoster = _prop("QVariantList", "_roster", rosterChanged)
    mapSections = _prop("QVariantList", "_map_sections", mapSectionsChanged)

    @Property(str, notify=agentStateChanged)
    def lockLabel(self):
        return "Map Specific" if self._map_specific else (self._selected_agent or "Random")

    appearOffline = Property(bool, lambda self: self._presence_mode == PRESENCE_MODE_OFFLINE, notify=socialChanged)
    partyDetection = _prop(bool, "_party_detection", socialChanged)
    queueSnipe = _prop(bool, "_queue_snipe", socialChanged)

    @Property(str, notify=socialChanged)
    def queueFriendName(self):
        return (self._queue_friend or {}).get("display_name", "")

    @Property(str, notify=socialChanged)
    def queueFriendPuuid(self):
        return (self._queue_friend or {}).get("puuid", "")

    friends = _prop("QVariantList", "_friends", friendsChanged)
    friendsLoading = _prop(bool, "_friends_loading", friendsChanged)
    riotConnected = _prop(bool, "_riot_connected", connectionChanged)

    showLoadouts = _prop(bool, "_show_loadouts", showLoadoutsChanged)
    loadoutTiles = _prop("QVariantList", "_loadout_tiles", loadoutChanged)
    presets = _prop("QVariantList", "_presets", loadoutChanged)
    currentPreset = _prop(str, "_current_preset", loadoutChanged)
    loadoutState = _prop(str, "_loadout_state", loadoutChanged)
    loadoutMessage = _prop(str, "_loadout_message", loadoutChanged)
    loadoutDirty = _prop(bool, "_loadout_dirty", loadoutChanged)

    # ======================================================================
    # Startup
    # ======================================================================
    def start(self):
        self._start_task = self._spawn(self._start())

    async def _start(self):
        if self._demo:
            await self._load_assets()
            self._set_status("Demo mode: showing mock match data.")
            self._load_demo_match()
            self._riot_connected = True
            self.connectionChanged.emit()
            return

        # Same order as the old UI: get Riot Client going first, images meanwhile.
        self._spawn(self._check_for_updates())
        self._spawn(self._load_assets())
        await self.startup_coordinator.ensure_riot_with_mitm()
        started = await self.startup_coordinator.initialize()
        if not started and self.startup_coordinator.restart_required:
            await self._ask_restart()
        await self._connect()

    async def _connect(self):
        """Last part of startup. Also run when reopened from the background."""
        self._set_party_detection(self.startup_coordinator.party_detection_enabled)
        self._start_websocket_listener()
        self.queue_snipe_service.set_selected_friend(self._queue_friend)
        self._sync_social_tools()
        self._spawn(self._init_agents())
        await self._refresh()

    async def _load_assets(self):
        from core.asset_loader import (
            download_and_cache_agent_icons,
            download_and_cache_map_icons,
            download_and_cache_rank_icons,
        )
        jobs = [download_and_cache_agent_icons(), download_and_cache_rank_icons(), download_and_cache_map_icons(), self._load_map_metadata()]
        done = 0
        for job in asyncio.as_completed(jobs):
            try:
                await job
            except Exception as exc:  # assets are cosmetic; never block startup on them
                print(f"Asset download failed: {exc}")
            done += 1
            self._loading_progress = done / len(jobs)
            self.loadingChanged.emit()
        assets.clear_caches()
        self.map_asset_uuids = discover_map_asset_uuids()
        self._rebuild_roster()
        self._rebuild_map_sections()
        self._rebuild_players()
        self._set("_loading", False, self.loadingChanged)

    async def _load_map_metadata(self):
        try:
            await UUIDHandler().map_uuid_function()
        except Exception as exc:
            print(f"Map metadata unavailable: {exc}")

    async def _check_for_updates(self):
        try:
            response = await asyncio.to_thread(requests.get, UPDATE_CHECK_URL, timeout=5)
            if response.status_code == 200:
                latest = str(response.json().get("tag_name", APP_VERSION)).replace("v", "")
                if is_newer(latest, APP_VERSION):
                    self.updateAvailable.emit(latest)
        except Exception:
            pass

    async def _ask_restart(self):
        running = ", ".join(self.startup_coordinator.running_processes) or "Riot Client / Valorant"
        self._restart_answer = asyncio.get_running_loop().create_future()
        self.restartPromptRequested.emit(running)
        accepted = await self._restart_answer
        self._restart_answer = None
        if accepted:
            if not await self.startup_coordinator.restart_riot_client():
                self.notice.emit("Couldn't restart Riot Client", self._status)
        else:
            await self.startup_coordinator.disable_party_detection()
            self._set_status("Party detection is disabled for this session.")

    @Slot(bool)
    def answerRestartPrompt(self, accepted):
        if self._restart_answer is not None and not self._restart_answer.done():
            self._restart_answer.set_result(bool(accepted))

    @Slot()
    def openWebsite(self):
        QDesktopServices.openUrl(QUrl(WEBSITE_URL))

    @Slot()
    def openSettingsFolder(self):
        folder = data_root()
        os.makedirs(folder, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    # ======================================================================
    # Live match
    # ======================================================================
    def _start_websocket_listener(self):
        if self.ws_task is None or self.ws_task.done():
            self.ws_task = self._spawn(self._websocket_listener())

    async def _websocket_listener(self):
        prematch_id = None
        while True:
            try:
                handler = LockfileHandler()
                ready = await handler.lockfile_data_function(retries=1)
                if not ready or not handler.port or not handler.password:
                    self._set("_riot_connected", False, self.connectionChanged)
                    await self.startup_coordinator.ensure_riot_with_mitm()
                    if getattr(self.startup_coordinator, "party_detection_forced_disabled", False):
                        self._set_status("Party detection disabled for this session.")
                    else:
                        self._set_status("Waiting for Riot Client and Valorant...")
                    await asyncio.sleep(5)
                    continue

                self.puuid = handler.puuid
                self.queue_snipe_service.set_local_self_puuid(self.puuid)
                auth = base64.b64encode(f"riot:{handler.password}".encode()).decode()
                ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                ssl_context.check_hostname = False
                ssl_context.verify_mode = ssl.CERT_NONE

                async with websockets.connect(
                    f"wss://127.0.0.1:{handler.port}",
                    additional_headers={"Authorization": f"Basic {auth}"},
                    ssl=ssl_context,
                ) as ws:
                    self._set("_riot_connected", True, self.connectionChanged)
                    self._set_status("Connected to Riot Client. Waiting for match data...")
                    self.queue_snipe_service.set_selected_friend(self._queue_friend)
                    self._sync_social_tools()
                    await ws.send(json.dumps([5, "OnJsonApiEvent"]))

                    while True:
                        message = await ws.recv()
                        if not message:
                            continue
                        data = json.loads(message)
                        if not (isinstance(data, list) and len(data) == 3 and data[0] == 8):
                            continue
                        event_data = data[2]
                        uri = event_data.get("uri", "")
                        self.queue_snipe_service.handle_local_json_api_event(event_data, self.puuid)

                        if "/pregame/v1/matches" in uri:
                            prematch_id = uri[-36:]
                            if prematch_id in self.seen_prematch_ids:
                                continue
                            self.seen_prematch_ids.add(prematch_id)
                            self._close_deep(prematch_id)
                            if self._auto_lock and self._map_specific:
                                self._spawn(self._refresh(prematch_id=prematch_id, map_instalock=True))
                            elif self._auto_lock:
                                self._spawn(self._refresh(prematch_id=prematch_id))
                                self._lock_task = self._spawn(self._delayed_lock(self._lock_delay))
                            else:
                                self._spawn(self._refresh(prematch_id=prematch_id))

                        elif "/core-game/v1/matches" in uri:
                            match_id = uri[-36:]
                            if match_id != prematch_id or match_id in self.seen_match_ids:
                                continue
                            self.seen_match_ids.add(match_id)
                            self._count_down_deep(match_id)
                            self._spawn(self._refresh(match_id=match_id))

            except asyncio.CancelledError:
                raise
            except Exception as exc:
                print(f"WebSocket error: {exc}")
                self._set("_riot_connected", False, self.connectionChanged)
                self._set_status("Waiting for Riot Client and Valorant...")
                await asyncio.sleep(5)

    async def _delayed_lock(self, delay):
        await asyncio.sleep(max(0.0, float(delay)))
        await self._lock_agent()

    @Slot()
    def refresh(self):
        self._spawn(self._refresh())

    async def _refresh(self, prematch_id=None, match_id=None, party_id=None, map_instalock=None):
        if self._refreshing:
            return
        if self._demo:
            self._load_demo_match()
            return
        self._set("_refreshing", True, self.busyChanged)
        try:
            handler = LockfileHandler()
            if not await handler.lockfile_data_function(retries=1):
                await self.startup_coordinator.ensure_riot_with_mitm()
                self.valo_rank.frontend_data = {}
                self._rebuild_players()
                return
            if prematch_id or match_id or map_instalock:
                await self.valo_rank.valo_stats(prematch_id=prematch_id, match_id=match_id, map_instalock=map_instalock)
                if self._update_co_play_history():
                    self._persist()
            elif party_id:
                await self.valo_rank.lobby_load(party_id=party_id)
            else:
                await self.valo_rank.valo_stats()
                if self._update_co_play_history():
                    self._persist()
            if self._capture and len(self.valo_rank.frontend_data or {}) >= 2:
                path = save_demo_snapshot(self.valo_rank.frontend_data, self.valo_rank.gs, self.puuid)
                print(f"Saved demo snapshot to {path}")
            self._check_deep_gate()
            await self._update_map_from_pregame()
            self._rebuild_players()
            self._announce_new_lobby()
            self._load_player_icons()
        except Exception as exc:
            print(f"Refresh failed: {exc}")
            self.notice.emit("Refresh failed", f"Couldn't refresh player data.\n\n{exc}")
        finally:
            self._set("_refreshing", False, self.busyChanged)

    def _announce_new_lobby(self):
        """Once per match. Agent select and the match itself share one ID, so later
        refreshes of the same lobby don't play the scan again."""
        match_id = getattr(self.valo_rank, "last_match_id", None)
        if match_id and self.valo_rank.frontend_data and match_id != self._scanned_match_id:
            self._scanned_match_id = match_id
            self.lobbyLoaded.emit()

    def _update_co_play_history(self):
        handler = getattr(self.valo_rank, "handler", None)
        player_info = getattr(handler, "player_info", None)
        if not player_info:
            return False
        return apply_live_match_co_play_history(
            getattr(self.valo_rank, "frontend_data", None) or {},
            self._co_play_history,
            self.puuid,
            getattr(handler, "in_match", None) or getattr(handler, "match_id", None),
            player_info,
        )

    async def _update_map_from_pregame(self):
        pip = getattr(self.valo_rank, "pip", None)
        map_id = pip.get("MapID") if isinstance(pip, dict) else None
        info = assets.map_info(map_id)
        self._map_name = info["name"] or MAP_DISPLAY_NAMES.get(info["uuid"], "")
        self._map_image = info["splash"] if info["name"] else ""
        self.matchInfoChanged.emit()

    def _load_demo_match(self):
        frontend_data, gs, self_puuid = load_demo_match()
        self.valo_rank.frontend_data = frontend_data
        self.valo_rank.gs = gs
        self.puuid = self_puuid
        # Show a player icon next to your name so its layout can be checked.
        logo = assets._file_url(get_external_path(os.path.join("assets", "logoone.png")))
        self._player_icon_rules = {str(self_puuid).lower(): {"icon": logo, "tooltip": "ValScanner"}} if logo else {}
        demo_map = random.choice(list(MAP_SECTION_MAPS["Competitive"]))
        info = assets.map_info(demo_map)
        self._map_name = info["name"] or MAP_DISPLAY_NAMES.get(demo_map, "")
        self._map_image = info["splash"]
        self._rebuild_players()
        self.lobbyLoaded.emit()     # every demo refresh replays the scan

    def _rebuild_players(self):
        data = getattr(self.valo_rank, "frontend_data", None) or {}
        gs = getattr(self.valo_rank, "gs", None) or []
        self._game_mode = str(gs[0]) if len(gs) > 0 and gs[0] else ""
        self._server = str(gs[1]) if len(gs) > 1 and gs[1] else ""
        ally, enemy, ally_title, enemy_title = split_teams(data, self.puuid, self._game_mode)
        row = lambda p: build_row(p, self.puuid, self._flagged_players, self._player_icon_rules)
        self._ally_players = [row(p) for p in ally]
        self._enemy_players = [row(p) for p in enemy]
        self._ally_title, self._enemy_title = ally_title, enemy_title
        for puuid in [p for p in self._deep if p not in data]:      # they were in an earlier lobby
            entry = self._deep.pop(puuid)
            if self._active(entry["task"]):
                entry["task"].cancel()
        self._ally_side = starting_side(ally, self._game_mode)
        self._enemy_side = starting_side(enemy, self._game_mode)
        self.matchInfoChanged.emit()
        self.playersChanged.emit()

    @Slot(str, result="QVariantList")
    def playerSkins(self, puuid):
        player = (getattr(self.valo_rank, "frontend_data", None) or {}).get(puuid)
        return player_skins(player) if isinstance(player, dict) else []

    @Slot(str, result="QVariantMap")
    def playerRankHistory(self, puuid):
        return rank_graph.build((getattr(self.valo_rank, "frontend_data", None) or {}).get(puuid))

    @Slot(str, result=bool)
    def loadRankHistory(self, puuid):
        """Fetch a player's older ranked games. Returns True while rankHistoryLoaded is still to come."""
        if puuid in self._history_loading:
            return True
        if self._demo:
            history = (self.valo_rank.frontend_data.get(puuid) or {}).get("rank_history") or {}
            if not history.get("older"):
                return False
        elif not self.valo_rank.can_load_rank_history(puuid):
            return False
        self._history_loading.add(puuid)
        self._spawn(self._load_rank_history(puuid))
        return True

    async def _load_rank_history(self, puuid):
        try:
            if self._demo:
                await asyncio.sleep(0.6)
                history = self.valo_rank.frontend_data[puuid]["rank_history"]
                history["recent"] = history.pop("older") + history["recent"]
            else:
                await self.valo_rank.load_rank_history(puuid)
        finally:
            self._history_loading.discard(puuid)
            self.rankHistoryLoaded.emit(puuid)

    # --- Deep Insight ---------------------------------------------------------
    def _check_deep_gate(self):
        """For lobbies found by a refresh, such as when the app is opened in the middle of a game."""
        handler = getattr(self.valo_rank, "handler", None)
        match_id = getattr(handler, "in_match", None)
        if match_id and getattr(handler, "player_info", None):
            self._count_down_deep(match_id)
        elif match_id and getattr(handler, "player_info_pre", None):
            self._close_deep(match_id)

    def _close_deep(self, match_id):
        """Agent select: closed until the game itself starts."""
        if match_id == self._deep_match_id:
            return      # that game has already started
        if self._active(self._deep_wait_task):
            self._deep_wait_task.cancel()
        self._set("_deep_wait", -1, self.deepWaitChanged)

    def _count_down_deep(self, match_id):
        if match_id == self._deep_match_id:
            return
        self._deep_match_id = match_id
        if self._active(self._deep_wait_task):
            self._deep_wait_task.cancel()
        self._set("_deep_wait", DEEP_WAIT_SECONDS, self.deepWaitChanged)
        self._deep_wait_task = self._spawn(self._open_deep(time.monotonic() + DEEP_WAIT_SECONDS))

    async def _open_deep(self, opens_at):
        while (left := opens_at - time.monotonic()) > 0:
            self._set("_deep_wait", math.ceil(left), self.deepWaitChanged)
            await asyncio.sleep(min(1, left))
        self._set("_deep_wait", 0, self.deepWaitChanged)
        # Start whoever was picked last while it was closed. One only, to stay under Riot's limit.
        waiting = [puuid for puuid, entry in self._deep.items() if entry["state"] == "waiting"]
        for puuid in waiting:
            del self._deep[puuid]
            self.deepChanged.emit(puuid)
        if waiting:
            self.startDeep(waiting[-1])

    @Slot(str)
    def startDeep(self, puuid):
        """Read a player's last 50 ranked matches. Does nothing while that is already happening."""
        if puuid not in (getattr(self.valo_rank, "frontend_data", None) or {}):
            return
        entry = self._deep.get(puuid)
        if entry and entry["state"] == "loading":
            return
        if self._deep_wait:     # closed: remember them, and start when it opens
            self._deep.pop(puuid, None)
            self._deep[puuid] = {"state": "waiting", "done": 0, "total": 0, "message": "", "matches": [], "task": None}
            self.deepChanged.emit(puuid)
            return
        entry = {"state": "loading", "done": 0, "total": 0, "message": "Finding their ranked games...", "matches": [], "task": None}
        self._deep[puuid] = entry
        entry["task"] = self._spawn(self._load_deep(puuid, entry))
        self.deepChanged.emit(puuid)

    async def _load_deep(self, puuid, entry):
        def progress(done, total):
            entry["done"], entry["total"] = done, total
            entry["message"] = f"Read {done} of {total} games"
            self.deepChanged.emit(puuid)

        lookups = Lookups(assets.metadata("agent_uuids"), assets.metadata("map_uuids"),
                          {uuid: name for name, uuid in WEAPON_IDS.items()})
        waiting = self._spawn(self._watch_deep_limit(puuid, entry))
        try:
            if self._demo:
                matches, found = await self._demo_deep(puuid, lookups, progress)
            else:
                matches, found = await self.valo_rank.deep_matches(puuid, lookups, on_progress=progress)
            entry["matches"] = matches
            if matches:
                await self._deep_rank_history(puuid)
                entry["state"] = "ready"
            elif found:
                entry.update(state="error", message="None of their games could be downloaded. Try again in a minute.")
            else:
                entry.update(state="empty", message="They have no recent ranked games to read.")
        except (RuntimeError, aiohttp.ClientError, asyncio.TimeoutError) as exc:
            print(f"Deep Insight failed for {puuid}: {exc}")
            entry.update(state="error", message="Couldn't get their games from Riot. Try again in a minute.")
        except Exception:
            entry.update(state="error", message="Something went wrong while reading their games.")
            raise
        finally:
            waiting.cancel()
            self.deepChanged.emit(puuid)

    async def _deep_rank_history(self, puuid):
        """Older RR changes, for the smurf check. The report still works without them."""
        try:
            if puuid not in self._history_loading and (self._demo or self.valo_rank.can_load_rank_history(puuid)):
                history = (self.valo_rank.frontend_data.get(puuid) or {}).get("rank_history") or {}
                if not self._demo or history.get("older"):
                    self._history_loading.add(puuid)
                    await self._load_rank_history(puuid)
        except Exception as exc:
            print(f"Rank history unavailable for {puuid}: {exc!r}")

    async def _watch_deep_limit(self, puuid, entry):
        """Say so while Riot is making us wait, instead of looking stuck."""
        while True:
            await asyncio.sleep(1)
            left = round(self.valo_rank.rate_limited_until - time.monotonic())
            if left > 0:
                entry["message"] = f"Riot's request limit was reached. Carrying on in {left}s."
                self.deepChanged.emit(puuid)

    async def _demo_deep(self, puuid, lookups, progress):
        reports = await asyncio.to_thread(build_demo_reports, self.valo_rank.frontend_data[puuid])
        matches = []
        for index, report in enumerate(reports, 1):
            matches.append(read_match(report, "me", lookups))
            progress(index, len(reports))
            await asyncio.sleep(0.02)
        return matches, len(reports)

    @Slot(str, result="QVariantMap")
    def deepStatus(self, puuid):
        entry = self._deep.get(puuid)
        return {key: entry[key] for key in ("state", "done", "total", "message")} if entry else \
            {"state": "", "done": 0, "total": 0, "message": ""}

    @Slot(str, result="QVariantMap")
    def deepReport(self, puuid):
        """Built when asked for, because the map and agent can change after the games were read."""
        entry = self._deep.get(puuid)
        if not entry or entry["state"] != "ready":
            return {}
        return deep_view.build(entry["matches"], self.valo_rank.frontend_data.get(puuid), self._map_name)

    @Slot()
    def loadMoreGames(self):
        if not self._loading_more:
            self._spawn(self._load_more())

    async def _load_more(self):
        if self._demo:
            self._set_status("Demo mode: Load More Games is disabled.")
            return
        self._set("_loading_more", True, self.busyChanged)
        try:
            await self.valo_rank.load_more_matches()
            self._rebuild_players()
        finally:
            self._set("_loading_more", False, self.busyChanged)

    @Slot()
    def dodge(self):
        if not self._dodging:
            self._spawn(self._dodge())

    async def _dodge(self):
        if self._demo:
            self._set_status("Demo mode: would dodge the match.")
            return
        self._set("_dodging", True, self.busyChanged)
        try:
            await self.dodge_game.dodge_func(self.valo_rank.handler)
        finally:
            self._set("_dodging", False, self.busyChanged)

    # --- party detection ------------------------------------------------------
    def _set_party_detection(self, enabled):
        self._party_detection = bool(enabled)
        self.valo_rank.set_party_detection_enabled(self._party_detection)
        if not self._party_detection and self.valo_rank.frontend_data:
            if self.party_tracker.clear_party_metadata(self.valo_rank.frontend_data):
                self._rebuild_players()
        self._sync_social_tools()
        self.socialChanged.emit()

    def _on_party_data_updated(self):
        if not self._party_detection or self._party_refresh_scheduled:
            return
        self._party_refresh_scheduled = True
        # Party updates can arrive from the XMPP proxy thread.
        self._loop.call_soon_threadsafe(self._apply_party_updates)

    def _apply_party_updates(self):
        self._party_refresh_scheduled = False
        if self._party_detection and getattr(self.valo_rank, "frontend_data", None):
            if self.valo_rank.apply_party_metadata():
                self._rebuild_players()

    # --- remote player icons ----------------------------------------------------
    def _load_player_icons(self):
        if self._player_icons_requested:
            return
        self._player_icons_requested = True
        self._spawn(self._fetch_player_icons())

    async def _fetch_player_icons(self):
        try:
            session = SharedSession.get()
            timeout = aiohttp.ClientTimeout(total=PLAYER_ICON_TIMEOUT_SECONDS)
            async with session.get(PLAYER_ICONS_URL, timeout=timeout) as response:
                if response.status != 200:
                    return
                payload = await response.json(content_type=None)
            self._player_icon_rules = normalize_player_icon_rules(payload)
            if self._player_icon_rules:
                self._rebuild_players()
        except Exception as exc:
            print(f"Player icons unavailable: {exc}")

    # --- flags -------------------------------------------------------------------
    @Slot(str, str)
    def flagPlayer(self, puuid, reason):
        puuid = str(puuid or "").strip()
        if not puuid:
            return
        entry = self._flagged_players.get(puuid)
        entry = dict(entry) if isinstance(entry, dict) else {}
        entry["reason"] = str(reason or "").strip()
        self._flagged_players[puuid] = entry
        self._persist()
        self._rebuild_players()

    @Slot(str)
    def unflagPlayer(self, puuid):
        if self._flagged_players.pop(str(puuid or "").strip(), None) is not None:
            self._persist()
            self._rebuild_players()

    # --- small utilities for QML ---------------------------------------------------
    @Slot(str)
    def copyText(self, text):
        QGuiApplication.clipboard().setText(str(text))
        self._set_status(f"Copied {text}")

    @Slot(str)
    def openUrl(self, url):
        QDesktopServices.openUrl(QUrl(str(url)))

    # ======================================================================
    # Agent select
    # ======================================================================
    async def _init_agents(self):
        if self._demo:
            self.owned_agent_handler.all_agents = list(AGENT_NAMES)
            self.owned_agent_handler.refresh_pools()
        else:
            try:
                await self.owned_agent_handler.owned_agents_func()
            except Exception as exc:
                print(f"Owned agents unavailable: {exc}")
        self._rebuild_roster()

    @Slot()
    def refreshOwnedAgents(self):
        self._spawn(self._init_agents())

    def _rebuild_roster(self):
        owned = set(self.owned_agent_handler.all_agents if not self._demo else AGENT_NAMES)
        roster = []
        for role in ROLE_TOKENS:
            for name in sorted(ROLE_AGENTS[role]):
                roster.append({
                    "name": name,
                    "role": role,
                    "icon": assets.agent_icon(name),
                    "portrait": assets.agent_portrait(name),
                    "owned": name in owned,
                    "token": False,
                })
        self._roster = roster
        self.rosterChanged.emit()

    @Slot(str, result=str)
    def agentPortrait(self, name):
        return assets.agent_portrait(name)

    @Slot(str, result=str)
    def agentIcon(self, name):
        return assets.agent_icon(name)

    @Slot(str, result=str)
    def roleIcon(self, role):
        sample = (ROLE_AGENTS.get(role) or [""])[0]
        return assets.agent_role_icon(sample)

    @Slot(str, result=str)
    def agentRole(self, name):
        for role, names in ROLE_AGENTS.items():
            if name in names:
                return role
        return ""

    @Slot(str)
    def selectAgent(self, name):
        name = str(name or "Random")
        if name not in AGENT_NAMES and name not in SELECTION_TOKENS:
            return
        self._selected_agent = name
        self.agentStateChanged.emit()
        self._persist()

    @Slot(bool)
    def setAutoLock(self, enabled):
        self._auto_lock = bool(enabled)
        if not self._auto_lock:
            self._map_specific = False
        self.agentStateChanged.emit()
        self._persist()

    @Slot(float)
    def setLockDelay(self, seconds):
        seconds = max(0.0, min(MAX_INSTALOCK_DELAY_SECONDS, float(seconds)))
        self._lock_delay = round(seconds, 2)
        self.valo_rank.instalock_delay_seconds = self._lock_delay
        self.agentStateChanged.emit()
        self._persist()

    @Slot(bool)
    def setMapSpecific(self, enabled):
        self._map_specific = bool(enabled) and self._auto_lock
        self.agentStateChanged.emit()
        self._persist()

    @Slot(bool)
    def setCustomRandom(self, enabled):
        self._custom_random_enabled = bool(enabled)
        if enabled:
            self._selected_agent = "Random"
        self.agentStateChanged.emit()
        self._persist()

    @Slot(str)
    def toggleCustomRandomEntry(self, value):
        pool = list(self._custom_random_selections)
        if value in pool:
            pool.remove(value)
        else:
            pool.append(value)
        self._custom_random_selections = normalize_random_selections(pool)
        self.agentStateChanged.emit()
        self._persist()

    @Slot()
    def lockAgent(self):
        if not self._locking:
            self._spawn(self._lock_agent())

    async def _lock_agent(self):
        if self._demo:
            self._set_status(f"Demo mode: would lock {self.lockLabel}.")
            return
        self._set("_locking", True, self.busyChanged)
        try:
            await self._init_agents()
            if self._map_specific:
                pip = getattr(self.valo_rank, "pip", None)
                current_map = pip.get("MapID") if isinstance(pip, dict) else None
                if current_map:
                    await map_instalock_agent(current_map, self.valo_rank.handler, delay_seconds=0)
                return
            choice = self._selected_agent or "Random"
            if choice in SELECTION_TOKENS:
                selections = self._custom_random_selections if choice == "Random" and self._custom_random_enabled else [choice]
                pool = random_agent_pool(selections, self.owned_agent_handler.all_agents)
                if not pool:
                    self._set_status("No owned agents in the random pool. Choose agents or roles on Agent Select.")
                    return
                choice = random.choice(pool)
            agent_uuid = self.uuid_handler.agent_converter_reversed(choice)
            if not agent_uuid:
                self._set_status("The selected agent could not be resolved.")
                return
            await instalock_agent(agent_uuid, self.valo_rank.handler)
        finally:
            self._set("_locking", False, self.busyChanged)

    def _rebuild_map_sections(self):
        sections = []
        for name, uuids in get_map_sections(self.map_asset_uuids or list(MAP_DISPLAY_NAMES)):
            maps = []
            for uuid in uuids:
                info = assets.map_info(uuid)
                stored = str(self._map_agent_selection.get(uuid, "") or "")
                # Agents are saved as agent UUIDs (same as the old UI); roles/Random as words.
                selection = stored if stored in SELECTION_TOKENS else (self.uuid_handler.agent_converter(stored) or "") if stored else ""
                selection = selection if isinstance(selection, str) else ""
                maps.append({
                    "uuid": uuid,
                    "name": MAP_DISPLAY_NAMES.get(uuid) or info["name"] or uuid[:8],
                    "image": info["image"] or info["splash"],
                    "selection": selection,
                    "selectionIcon": (self.roleIcon(selection) if selection in ROLE_TOKENS else assets.agent_icon(selection)) if selection else "",
                })
            if maps:
                sections.append({"name": name, "maps": maps})
        self._map_sections = sections
        self.mapSectionsChanged.emit()

    @Slot(str, str)
    def setMapSelection(self, map_uuid, value):
        value = str(value or "")
        if value and value not in SELECTION_TOKENS:
            value = self.uuid_handler.agent_converter_reversed(value) or ""
        self._map_agent_selection[str(map_uuid)] = value if isinstance(value, str) else ""
        self._persist()
        self._rebuild_map_sections()

    # ======================================================================
    # Social (Settings page)
    # ======================================================================
    def _sync_social_tools(self):
        enabled = self._party_detection and self._queue_snipe and self._queue_friend is not None
        self.queue_snipe_service.set_enabled(enabled)

    @Slot(bool)
    def setAppearOffline(self, offline):
        self._presence_mode = PRESENCE_MODE_OFFLINE if offline else PRESENCE_MODE_ONLINE
        self.startup_coordinator.mitm_service.set_presence_mode(self._presence_mode)
        self.socialChanged.emit()
        self._persist()

    @Slot()
    def loadFriends(self):
        if not self._friends_loading:
            self._spawn(self._load_friends())

    async def _load_friends(self):
        self._set("_friends_loading", True, self.friendsChanged)
        try:
            raw = build_demo_friends() if self._demo else await self.queue_snipe_service.fetch_friends()
            friends = [QueueSnipeService.normalize_friend(f) for f in raw or []]
            self._friends = [{"name": f["display_name"], "puuid": f["puuid"], "raw": f} for f in friends if f]
        except Exception as exc:
            self._friends = []
            self.notice.emit("Couldn't load friends", str(exc))
        finally:
            self._friends_loading = False
            self.friendsChanged.emit()

    @Slot(str)
    def selectQueueFriend(self, puuid):
        match = next((f["raw"] for f in self._friends if f["puuid"] == puuid), None)
        self._queue_friend = QueueSnipeService.normalize_friend(match)
        if self._queue_friend is None:
            self._queue_snipe = False
        self.queue_snipe_service.set_selected_friend(self._queue_friend)
        self._sync_social_tools()
        self.socialChanged.emit()
        self._persist()

    @Slot(bool)
    def setQueueSnipe(self, enabled):
        self._queue_snipe = bool(enabled) and self._queue_friend is not None
        self._sync_social_tools()
        self.socialChanged.emit()
        self._persist()

    # ======================================================================
    # Loadouts
    # ======================================================================
    @Slot(bool)
    def setShowLoadouts(self, enabled):
        """Show or hide the Loadouts tab in the sidebar."""
        self._set("_show_loadouts", bool(enabled), self.showLoadoutsChanged)
        self._persist()

    @Slot()
    def loadLoadouts(self):
        if self._loadout_state != "loading":
            self._spawn(self._load_loadouts())

    async def _load_loadouts(self):
        self._loadout_state, self._loadout_message = "loading", ""
        self.loadoutChanged.emit()
        try:
            if self._demo:
                current, owned = build_demo_inventory(seed=3)
            else:
                handler = OwnedSkins()
                current = await handler.sort_current_loadout()
                owned = await handler.sort_owned_items()
            self._owned_items = owned
            self._loadout_buddies = dict(current.get("Buddies", {}) or {})
            base = dict(current.get("Skins", {}) or {})
            self.preset_store.write(loadouts.CURRENT_LOADOUT, loadouts.skins_to_preset_list(base))
            self._base_skins = base
            self._select_preset(loadouts.CURRENT_LOADOUT)
            self._loadout_state = "ready"
        except Exception as exc:
            print(f"Loadouts unavailable: {exc}")
            self._loadout_state = "error"
            self._loadout_message = "Couldn't load your loadout. Make sure Riot Client and Valorant are running."
        self._presets = self.preset_store.names()
        self.loadoutChanged.emit()

    def _select_preset(self, name):
        data = self.preset_store.read(name)
        if data is None:
            return
        self._loadout_skins = loadouts.preset_list_to_skins(data, self.uuid_handler, getattr(self, "_base_skins", {}))
        self._current_preset = name
        self._loadout_dirty = False
        self._loadout_tiles = loadouts.weapon_tiles(self._loadout_skins, self._loadout_buddies)

    @Slot(str)
    def selectPreset(self, name):
        self._select_preset(name)
        self.loadoutChanged.emit()

    @Slot(str, result="QVariantList")
    def ownedSkins(self, weapon):
        if not self._owned_items:
            return []
        return loadouts.owned_skin_options(weapon, self._owned_items, self.uuid_handler)

    @Slot(str, result="QVariantList")
    def skinVariants(self, skin_id):
        if not self._owned_items:
            return []
        return loadouts.variant_options(skin_id, self._owned_items, self.uuid_handler)

    @Slot(str, str)
    def equipSkin(self, weapon, skin_id):
        self._loadout_skins[weapon] = skin_id
        self._loadout_dirty = True
        self._loadout_tiles = loadouts.weapon_tiles(self._loadout_skins, self._loadout_buddies)
        self.loadoutChanged.emit()

    @Slot()
    def discardLoadoutChanges(self):
        self.selectPreset(self._current_preset)

    @Slot()
    def savePreset(self):
        if self._current_preset == loadouts.CURRENT_LOADOUT:
            return
        self.preset_store.write(self._current_preset, loadouts.skins_to_preset_list(self._loadout_skins))
        self._loadout_dirty = False
        self.loadoutChanged.emit()
        self._set_status(f"Saved preset {self._current_preset}.")

    @Slot(str, result=bool)
    def createPreset(self, name):
        name = loadouts.sanitize_preset_name(name)
        if not name:
            return False
        self.preset_store.write(name, loadouts.skins_to_preset_list(self._loadout_skins))
        self._presets = self.preset_store.names()
        self._select_preset(name)
        self.loadoutChanged.emit()
        return True

    @Slot(str)
    def deletePreset(self, name):
        if self.preset_store.delete(name):
            self._presets = self.preset_store.names()
            if self._current_preset == name:
                self._select_preset(loadouts.CURRENT_LOADOUT)
            self.loadoutChanged.emit()

    @Slot()
    def applyLoadout(self):
        """Send what is on screen to the game."""
        self._spawn(self._apply_loadout())

    async def _apply_loadout(self):
        if self._demo:
            self._set_status("Demo mode: would apply this loadout in Valorant.")
            return
        selected = loadouts.skins_to_preset_list(self._loadout_skins)
        self.preset_store.write(loadouts.CURRENT_LOADOUT, selected)
        try:
            await PlayerLoadout().modify_loadout(selected, self._owned_items, self.uuid_handler)
            self._base_skins = dict(self._loadout_skins)
            if self._current_preset == loadouts.CURRENT_LOADOUT:
                self._loadout_dirty = False
            self.loadoutChanged.emit()
            self._set_status("Loadout applied in Valorant.")
        except Exception as exc:
            self.notice.emit("Couldn't apply loadout", str(exc))

    # ======================================================================
    # Closing
    # ======================================================================
    @staticmethod
    def _active(task):
        return task is not None and not task.done()

    @Slot()
    def requestClose(self):
        if self._final_shutdown_started or self._active(self._close_task):
            return
        if self._active(self._background_helper_task):
            self.hideWindowRequested.emit()
            return
        self._close_task = self._spawn(self._request_close())

    async def _request_close(self):
        if self._demo:
            await self._finalize_shutdown()
            return
        try:
            result = await self.startup_coordinator.shutdown_for_app_exit(allow_background=True)
        except Exception as exc:
            print(f"Shutdown error: {exc!r}")
            result = {}
        if result.get("background_helper"):
            # Only the chat proxy keeps running. Nothing may lock agents or reconnect.
            for task in (self._start_task, self.ws_task, self._lock_task):
                if self._active(task):
                    task.cancel()
            self.ws_task = None
            self.queue_snipe_service.shutdown()
            self._background_helper_task = self._spawn(self._wait_for_background_shutdown())
            self.backgroundHoldStarted.emit(", ".join(result.get("running_processes", [])) or "Riot Client / Valorant")
            return
        await self._finalize_shutdown()

    async def _wait_for_background_shutdown(self):
        try:
            await SharedSession.close()
            await self.startup_coordinator.wait_for_riot_processes_to_exit()
        except Exception as exc:  # never leave a hidden app running forever
            print(f"Background wait failed: {exc!r}")
        await self._finalize_shutdown()

    def restore_from_activation(self):
        """Another launch asked us to show ourselves."""
        if self._final_shutdown_started:
            return
        for task in (self._close_task, self._background_helper_task):
            if self._active(task):
                task.cancel()
        self._close_task = self._background_helper_task = None
        self.showWindowRequested.emit()
        # No listener means we were in the background: finish startup again.
        if not self._demo and self.ws_task is None and (
                not self._active(self._start_task) or self._start_task.cancelling()):
            self._start_task = self._spawn(self._connect())

    def quit_from_background(self):
        """Tray menu: stop waiting for Riot Client and exit now."""
        self._spawn(self._finalize_shutdown())

    async def _finalize_shutdown(self):
        if self._final_shutdown_started:
            return
        self._final_shutdown_started = True
        try:
            if self.on_final_shutdown is not None:
                self.on_final_shutdown()
            current = asyncio.current_task()
            for task in list(self._tasks):
                if task is not current and not task.done():
                    task.cancel()
            self.party_tracker.unsubscribe(self._on_party_data_updated)
            self.party_tracker.unsubscribe(self._queue_presence_callback)
            self.queue_snipe_service.shutdown()
            await asyncio.wait_for(SharedSession.close(), 3)
            if not self._demo:
                await asyncio.wait_for(self.startup_coordinator.shutdown(), 8)
            print("Shut down cleanly.", flush=True)
        except Exception as exc:
            print(f"Shutdown error: {exc!r}", flush=True)
        finally:
            # Cleanup is done. Exit now: waiting for Qt/asyncio teardown can hang
            # with the window still on screen.
            os._exit(0)
