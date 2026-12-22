"""The scan animation plays once per lobby, and on every refresh in demo mode."""

import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from backend.controller import AppController


class Lobby:
    """The real refresh code without a window or Riot."""
    _refresh = AppController._refresh
    _announce_new_lobby = AppController._announce_new_lobby
    _load_demo_match = AppController._load_demo_match

    def __init__(self, demo=False):
        self._demo, self._capture, self._refreshing = demo, False, False
        self._scanned_match_id = None
        self.puuid = "me"
        self.valo_rank = SimpleNamespace(last_match_id=None, frontend_data={}, gs=[], valo_stats=AsyncMock())
        self.order = []
        self._rebuild_players = lambda: self.order.append("players")
        self.lobbyLoaded = SimpleNamespace(emit=lambda: self.order.append("scan"))
        self._update_map_from_pregame = AsyncMock()
        for name in ("_set", "_check_deep_gate", "_load_player_icons", "_persist", "_update_co_play_history", "busyChanged", "notice"):
            setattr(self, name, MagicMock())

    def match(self, match_id):
        self.valo_rank.last_match_id = match_id
        self.valo_rank.frontend_data = {"me": {}}


class LobbyScanTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        patcher = patch("backend.controller.LockfileHandler.lockfile_data_function", AsyncMock(return_value=True))
        patcher.start()
        self.addCleanup(patcher.stop)

    async def test_plays_after_the_players_are_ready_and_only_once_per_match(self):
        lobby = Lobby()
        lobby.match("one")
        await lobby._refresh(prematch_id="one")
        self.assertEqual(lobby.order, ["players", "scan"])
        await lobby._refresh(match_id="one")    # agent select turns into the match
        await lobby._refresh()                  # the Refresh button
        self.assertEqual(lobby.order.count("scan"), 1)
        lobby.match("two")
        await lobby._refresh(prematch_id="two")
        self.assertEqual(lobby.order.count("scan"), 2)

    async def test_no_scan_without_a_match(self):
        lobby = Lobby()
        await lobby._refresh()
        self.assertNotIn("scan", lobby.order)

    async def test_failed_load_does_not_use_up_the_scan(self):
        lobby = Lobby()
        lobby.match("one")
        lobby.valo_rank.valo_stats.side_effect = RuntimeError("offline")
        await lobby._refresh(prematch_id="one")
        self.assertNotIn("scan", lobby.order)
        lobby.valo_rank.valo_stats.side_effect = None
        await lobby._refresh()
        self.assertEqual(lobby.order.count("scan"), 1)

    async def test_demo_refresh_replays_it(self):
        lobby = Lobby(demo=True)
        await lobby._refresh()
        await lobby._refresh()
        self.assertEqual(lobby.order, ["players", "scan"] * 2)


if __name__ == "__main__":
    unittest.main()
