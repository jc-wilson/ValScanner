import asyncio

from core.local_api import LockfileHandler
from core.app_identity import APP_NAME
from core.mitm import (
    RiotMitmService,
    get_running_game_processes,
    is_riot_or_valorant_running,
)


class AppStartupCoordinator:
    def __init__(self, status_callback=None, retry_interval=5):
        self.status_callback = status_callback
        self.retry_interval = retry_interval
        self.mitm_service = RiotMitmService()
        self.restart_required = False
        self.party_detection_enabled = True
        self.party_detection_forced_disabled = False
        self.last_status = "Initializing..."
        self.running_processes = []

    def set_status(self, status):
        self.last_status = status
        if self.status_callback:
            self.status_callback(status)

    async def refresh_running_processes(self):
        self.running_processes = await get_running_game_processes()
        return self.running_processes

    async def _keep_party_detection_disabled(self):
        self.restart_required = False
        self.party_detection_enabled = False
        self.running_processes = []
        await self.mitm_service.stop()
        self.set_status("Party detection disabled for this session.")
        return False

    async def disable_party_detection_for_session(self):
        self.party_detection_forced_disabled = True
        return await self._keep_party_detection_disabled()

    async def _start_party_detection(self):
        try:
            await self.mitm_service.start()
        except (OSError, RuntimeError) as exc:
            await self.disable_party_detection_for_session()
            self.set_status(f"Party detection unavailable: {exc}. Other features remain available.")
            return False
        return True

    async def initialize(self):
        if self.party_detection_forced_disabled:
            return await self._keep_party_detection_disabled()

        lockfile_handler = LockfileHandler()
        riot_ready = await lockfile_handler.lockfile_data_function(retries=1)
        already_running = await is_riot_or_valorant_running() or riot_ready

        if self.mitm_service.can_reuse_active_session():
            self.restart_required = False
            self.party_detection_enabled = True
            self.set_status("Waiting for Riot Client and Valorant...")
            return True

        if self.mitm_service._started:
            self.restart_required = False
            self.party_detection_enabled = True
            self.set_status("Waiting for Riot Client and Valorant...")
            return True

        if already_running:
            await self.refresh_running_processes()
            self.restart_required = True
            self.party_detection_enabled = False
            self.set_status("Party detection requires a Riot Client restart.")
            return False

        self.restart_required = False
        self.party_detection_enabled = True
        self.set_status("Starting party detection...")
        if not await self._start_party_detection():
            return False
        await self.ensure_riot_started()
        return True

    async def ensure_riot_with_mitm(self):
        if self.party_detection_forced_disabled:
            return await self._keep_party_detection_disabled()

        if self.mitm_service.can_reuse_active_session():
            self.party_detection_enabled = True
            self.restart_required = False
            self.set_status("Waiting for Riot Client and Valorant...")
            return True

        lockfile_handler = LockfileHandler()
        riot_ready = await lockfile_handler.lockfile_data_function(retries=1)
        already_running = await is_riot_or_valorant_running() or riot_ready

        if already_running:
            return False

        self.party_detection_enabled = True
        self.restart_required = False
        self.set_status("Starting Riot Client with party detection...")
        if not await self._start_party_detection():
            return False
        await self.ensure_riot_started()
        return True

    async def ensure_riot_started(self):
        try:
            started = await self.mitm_service.ensure_riot_started()
        except FileNotFoundError as exc:
            self.set_status(str(exc))
            return False

        if started:
            self.set_status("Waiting for Riot Client and Valorant...")
        else:
            self.set_status("Waiting for Valorant session...")
        return True

    async def restart_riot_client(self):
        if self.party_detection_forced_disabled:
            return await self._keep_party_detection_disabled()

        # Check before closing anything, so a missing client never costs a running game.
        riot_client_path = self.mitm_service.riot_client_path
        if not riot_client_path.exists():
            await self.disable_party_detection_for_session()
            self.set_status(f"Party detection unavailable: Riot Client not found at {riot_client_path}.")
            return False

        self.set_status("Restarting Riot Client and Valorant for party detection...")
        if not await self._start_party_detection():
            return False
        await self.mitm_service.restart_riot_client()
        self.restart_required = False
        self.party_detection_enabled = True
        self.running_processes = []
        self.set_status("Waiting for Riot Client and Valorant...")
        return True

    async def reopen_riot_client(self):
        """Open Riot Client after close_riot_client, with party detection if it was on."""
        if not self.party_detection_forced_disabled and await self._start_party_detection():
            self.party_detection_enabled = True
            self.restart_required = False
            self.running_processes = []
            return await self.ensure_riot_started()
        await self.mitm_service.start_riot_without_proxy()
        return True

    async def disable_party_detection(self):
        return await self.disable_party_detection_for_session()

    async def wait_before_retry(self):
        await asyncio.sleep(self.retry_interval)

    async def wait_for_riot_processes_to_exit(self):
        while True:
            running_processes = await self.refresh_running_processes()
            if not running_processes:
                self.running_processes = []
                self.mitm_service.mark_background_hold(False)
                return
            await self.wait_before_retry()

    async def shutdown_for_app_exit(self, allow_background=True):
        running_processes = await self.refresh_running_processes()
        should_background = (
            allow_background
            and bool(running_processes)
            and self.mitm_service.can_reuse_active_session()
        )

        if should_background:
            self.mitm_service.mark_background_hold(True)
            self.set_status(f"{APP_NAME} will finish closing after Riot Client exits.")
            return {
                "background_helper": True,
                "running_processes": list(running_processes),
            }

        await self.shutdown()
        return {
            "background_helper": False,
            "running_processes": list(running_processes),
        }

    async def shutdown(self):
        self.mitm_service.mark_background_hold(False)
        await self.mitm_service.stop()
