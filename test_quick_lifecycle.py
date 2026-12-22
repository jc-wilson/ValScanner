"""Start-up, close, background and reopen flow of the Qt Quick UI. Riot is never touched."""

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.controller import AppController
from core.riot_accounts import SwitchError
from core.startup_coordinator import AppStartupCoordinator


class Flow:
    """The real AppController flow without its window, settings files or network."""

    def __init__(self):
        self._demo = False
        self._tasks = set()
        self._start_task = self._lock_task = self._close_task = None
        self._background_helper_task = self._restart_answer = self.ws_task = None
        self._final_shutdown_started = self._switching_account = False
        self._assets_task = None
        self._account_state = "saved"
        self._account_store = MagicMock()
        self.accountsChanged = self.refreshAccounts = self._forget_account_data = MagicMock()
        self._queue_friend = self._queue_presence_callback = None
        self._status = ""
        self.on_final_shutdown = MagicMock()
        self.startup_coordinator = AppStartupCoordinator(self._set_status, retry_interval=0.01)
        service = self.startup_coordinator.mitm_service
        service.riot_client_path = MagicMock()
        service.start = AsyncMock(side_effect=lambda: setattr(service, "_started", True))
        service.stop = AsyncMock(side_effect=lambda: setattr(service, "_started", False))
        service.kill_game_processes = AsyncMock()
        for name in ("restartPromptRequested", "notice", "backgroundHoldStarted", "hideWindowRequested",
                     "showWindowRequested", "queue_snipe_service", "party_tracker", "_sync_social_tools",
                     "_on_party_data_updated"):
            setattr(self, name, MagicMock())
        for name in ("_check_for_updates", "_load_assets", "_init_agents", "_refresh"):
            setattr(self, name, AsyncMock())
        self.detection = None

    def _set_status(self, message):
        self._status = message

    def _set(self, attr, value, signal):
        setattr(self, attr, value)

    def _set_party_detection(self, enabled):
        self.detection = enabled

    async def _websocket_listener(self):
        await asyncio.Event().wait()


for name in ("_spawn", "start", "_start", "_connect", "_ask_restart", "answerRestartPrompt",
             "_start_websocket_listener", "_active", "requestClose", "_request_close",
             "_wait_for_background_shutdown", "quit_from_background", "restore_from_activation", "_finalize_shutdown",
             "_change_account", "_stop_account_work"):
    setattr(Flow, name, AppController.__dict__[name])


async def until(condition):
    async with asyncio.timeout(3):
        while not condition():
            await asyncio.sleep(0.005)


class QuickLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.running = []           # Riot processes "on the PC"
        self.launches = 0

        async def processes():
            return list(self.running)

        async def running():
            return bool(self.running)

        async def launch(*_, **__):
            self.launches += 1
            self.running[:] = ["RiotClientServices.exe", "VALORANT.exe"]

        self.exit = MagicMock()
        for target, new in (
            ("core.startup_coordinator.get_running_game_processes", processes),
            ("core.startup_coordinator.is_riot_or_valorant_running", running),
            ("core.startup_coordinator.LockfileHandler.lockfile_data_function", AsyncMock(return_value=False)),
            ("core.mitm.is_riot_client_running", running),
            ("core.mitm.start_riot_client", launch),
            ("backend.controller.SharedSession.close", AsyncMock()),
            ("backend.controller.os._exit", self.exit),
            ("backend.controller.ValoRank", MagicMock()),
        ):
            patcher = patch(target, new)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.flow = Flow()
        self.service = self.flow.startup_coordinator.mitm_service
        self.service.kill_game_processes.side_effect = lambda: self.running.clear()

    async def asyncTearDown(self):
        for task in list(self.flow._tasks):
            task.cancel()

    async def started(self):
        self.flow.start()
        await until(lambda: self.flow._start_task.done())

    async def in_background(self):
        await self.started()
        self.flow.requestClose()
        await until(lambda: self.flow.backgroundHoldStarted.emit.called)

    async def test_riot_closed_starts_proxy_then_launches_riot_once(self):
        await self.started()
        self.service.start.assert_awaited()
        self.assertEqual(self.launches, 1)
        self.assertTrue(self.flow.detection)
        self.assertIsNotNone(self.flow.ws_task)
        self.flow.restartPromptRequested.emit.assert_not_called()

    async def test_riot_open_answer_yes_restarts_through_proxy(self):
        self.running[:] = ["VALORANT.exe"]
        self.flow.start()
        await until(lambda: self.flow.restartPromptRequested.emit.called)
        self.service.start.assert_not_awaited()
        with patch("core.mitm.asyncio.sleep", AsyncMock()):
            self.flow.answerRestartPrompt(True)
            await self.flow._start_task
        self.service.kill_game_processes.assert_awaited_once()
        self.assertEqual(self.launches, 1)
        self.assertTrue(self.flow.detection)

    async def test_riot_open_answer_no_leaves_game_alone(self):
        self.running[:] = ["VALORANT.exe"]
        self.flow.start()
        await until(lambda: self.flow.restartPromptRequested.emit.called)
        self.flow.answerRestartPrompt(False)
        await self.flow._start_task
        self.service.kill_game_processes.assert_not_awaited()
        self.assertFalse(self.flow.detection)
        self.assertIsNotNone(self.flow.ws_task)
        self.flow.requestClose()
        await until(lambda: self.exit.called)   # nothing depends on us: close fully

    async def test_missing_riot_client_reports_and_still_finishes_startup(self):
        self.running[:] = ["VALORANT.exe"]
        self.service.riot_client_path.exists.return_value = False
        self.flow.start()
        await until(lambda: self.flow.restartPromptRequested.emit.called)
        self.flow.answerRestartPrompt(True)
        await self.flow._start_task
        self.service.kill_game_processes.assert_not_awaited()
        self.flow.notice.emit.assert_called_once()
        self.assertFalse(self.flow.detection)
        self.assertIsNotNone(self.flow.ws_task)

    async def test_close_while_restart_prompt_is_open(self):
        self.running[:] = ["VALORANT.exe"]
        self.flow.start()
        await until(lambda: self.flow.restartPromptRequested.emit.called)
        self.flow.requestClose()
        await until(lambda: self.exit.called)
        self.service.kill_game_processes.assert_not_awaited()

    async def test_close_with_riot_open_keeps_proxy_until_riot_exits(self):
        await self.in_background()
        await asyncio.sleep(0.05)
        self.service.stop.assert_not_awaited()
        self.exit.assert_not_called()
        self.running.clear()
        await until(lambda: self.exit.called)
        self.service.stop.assert_awaited()
        self.flow.on_final_shutdown.assert_called_once()
        self.assertEqual(self.launches, 1)

    async def test_background_stops_pending_auto_lock_and_startup(self):
        await self.started()
        hang = asyncio.Event().wait
        self.flow._start_task = start = self.flow._spawn(hang())
        self.flow._lock_task = lock = self.flow._spawn(hang())
        listener = self.flow.ws_task
        self.flow.requestClose()
        await until(lambda: self.flow.backgroundHoldStarted.emit.called)
        await asyncio.sleep(0)
        self.assertTrue(start.cancelled() and lock.cancelled() and listener.cancelled())

    async def test_reopen_from_background_reconnects_and_can_close_again(self):
        await self.in_background()
        helper = self.flow._background_helper_task
        self.flow._refresh.reset_mock()
        self.flow.restore_from_activation()
        await self.flow._start_task
        self.assertTrue(helper.cancelled())
        self.flow.showWindowRequested.emit.assert_called_once()
        self.flow._refresh.assert_awaited_once()
        self.assertFalse(self.flow.ws_task.done())
        self.service.stop.assert_not_awaited()
        self.assertEqual(self.launches, 1)
        self.running.clear()
        self.flow.requestClose()
        await until(lambda: self.exit.called)

    async def test_quit_from_tray_exits_while_riot_is_still_open(self):
        await self.in_background()
        self.flow.quit_from_background()
        await until(lambda: self.exit.called)
        self.assertTrue(self.running)
        self.service.stop.assert_awaited()
        self.flow.on_final_shutdown.assert_called_once()

    async def test_closing_twice_only_closes_once(self):
        await self.started()
        self.flow.requestClose()
        self.flow.requestClose()
        await until(lambda: self.flow.backgroundHoldStarted.emit.called)
        self.flow.requestClose()
        await asyncio.sleep(0.02)
        self.flow.backgroundHoldStarted.emit.assert_called_once()
        self.flow.hideWindowRequested.emit.assert_called_once()


class VersionTests(unittest.TestCase):
    async def switched(self, change):
        with patch("core.mitm.asyncio.sleep", AsyncMock()), patch("core.mitm.asyncio.create_subprocess_shell", AsyncMock()), \
                patch("core.mitm.get_running_game_processes", AsyncMock(side_effect=lambda: list(self.running))):
            await self.flow._change_account(change, "Switching")

    async def test_switching_swaps_the_login_while_riot_is_closed_then_reconnects(self):
        await self.started()
        self.running[:] = ["RiotClientServices.exe"]
        old_listener, seen = self.flow.ws_task, []
        await self.switched(lambda: seen.append((list(self.running), self.flow.ws_task)))
        self.assertEqual(seen, [([], None)])        # nothing left that could reopen Riot
        self.assertTrue(old_listener.cancelled())
        self.assertEqual(self.launches, 2)
        self.flow._forget_account_data.assert_called()
        await until(lambda: self.flow._start_task.done())
        self.assertIsNotNone(self.flow.ws_task)
        self.assertTrue(self.flow.detection)
        self.assertFalse(self.flow._switching_account)

    async def test_switching_never_closes_an_open_game_or_loses_an_unsaved_login(self):
        await self.started()                        # leaves VALORANT.exe running
        change = MagicMock()
        await self.switched(change)
        self.running[:] = ["RiotClientServices.exe"]
        self.flow._account_state = "unsaved"
        await self.switched(change)
        change.assert_not_called()
        self.service.kill_game_processes.assert_not_awaited()
        self.assertEqual(self.flow.notice.emit.call_count, 2)
        self.assertFalse(self.flow.ws_task.done())

    async def test_a_failed_switch_reopens_riot_and_says_why(self):
        await self.started()
        self.running[:] = ["RiotClientServices.exe"]
        await self.switched(MagicMock(side_effect=SwitchError("damaged")))
        self.flow.notice.emit.assert_called_once_with("Couldn't switch account", "damaged")
        self.assertEqual(self.launches, 2)

    async def test_nothing_is_closed_when_the_app_cannot_start_fresh(self):
        await self.started()
        self.running[:] = ["RiotClientServices.exe"]
        with patch("backend.controller.ValoRank", side_effect=OSError("offline")):
            await self.switched(MagicMock())
        self.service.kill_game_processes.assert_not_awaited()
        self.assertFalse(self.flow._switching_account)
        self.assertFalse(self.flow.ws_task.done())

    async def test_switching_with_party_detection_off_opens_riot_normally(self):
        await self.started()
        self.running[:] = ["RiotClientServices.exe"]
        await self.flow.startup_coordinator.disable_party_detection()
        with patch("core.mitm.start_riot_client", AsyncMock()) as launch:
            await self.switched(MagicMock())
        self.assertEqual(launch.await_args.args[1:], (None, None))
        await until(lambda: self.flow._start_task.done())
        self.assertFalse(self.flow.detection)

    def test_only_newer_versions_are_offered(self):
        from backend.controller import is_newer
        self.assertTrue(is_newer("2.0.1", "2.0"))
        self.assertTrue(is_newer("2.10", "2.9"))
        for older in ("1.12.3", "2.0", "2.0.0"):
            self.assertFalse(is_newer(older, "2.0"))

    def test_exe_and_app_versions_match(self):
        import re
        from pathlib import Path
        from backend.controller import APP_VERSION
        source = (Path(__file__).parent / "frontend" / "QApplication.py").read_text(encoding="utf-8-sig")
        self.assertEqual(re.search(r'^CURRENT_VERSION = "([\d.]+)"', source, re.MULTILINE).group(1), APP_VERSION)


if __name__ == "__main__":
    unittest.main()
