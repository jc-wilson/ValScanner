"""Rank history and graph data; no Qt, Riot or network needed."""

import unittest
from unittest.mock import AsyncMock, patch

from backend import rank_graph
from core import rank_history
from core.demo_data import build_demo_match

ACTS = {"old": ("2021-01-01", "E2A1"), "mid": ("2025-01-01", "V25A1"), "new": ("2026-01-01", "V26A1")}


def season(tier, rr, games, wins):
    return {"CompetitiveTier": tier, "RankedRating": rr, "NumberOfGames": games, "NumberOfWinsWithPlacements": wins}


class CareerTests(unittest.TestCase):
    def test_acts_are_in_order_and_old_immortal_is_converted(self):
        mmr = {"QueueSkills": {"competitive": {"SeasonalInfoBySeasonID": {
            "new": season(22, 40, 50, 30), "old": season(21, 5, 10, 5),
            "mid": season(0, 0, 0, 0), "episode": season(20, 1, 99, 9)}}}}
        acts = rank_history.career(mmr, ACTS, ["old"])
        self.assertEqual([act["act"] for act in acts], ["E2A1", "V26A1"])
        self.assertEqual(rank_history.tier_name(acts[0]["tier"]), "Immortal 1")
        built = rank_graph.build({"rank_history": {"career": acts}})
        self.assertEqual(built["allTime"], {"games": 60, "winRate": "58%"})
        self.assertEqual(built["lastAct"], {"games": 50, "winRate": "60%", "act": "V26A1"})

    def test_missing_data_is_safe(self):
        for mmr in (None, {}, {"QueueSkills": None}, {"QueueSkills": {"competitive": {"SeasonalInfoBySeasonID": None}}}):
            self.assertEqual(rank_history.career(mmr, ACTS), [])
        self.assertEqual(rank_history.recent(None), [])
        for player in (None, {}, {"rank_history": {}}):
            built = rank_graph.build(player)
            self.assertEqual(built["recent"]["points"], [])
            self.assertEqual(built["allTime"]["winRate"], "N/A")


class GraphTests(unittest.TestCase):
    def test_recent_is_oldest_first_and_skips_placements(self):
        def match(tier, rr, earned):
            return {"TierAfterUpdate": tier, "RankedRatingAfterUpdate": rr, "RankedRatingEarned": earned, "MapID": "", "MatchStartTime": 0}
        games = rank_history.recent({"Matches": [match(22, 10, 20), match(21, 90, -15), match(0, 0, 0)]})
        graph = rank_graph.recent_graph(games)
        self.assertEqual([p["value"] for p in graph["points"]], [1890, 1910])
        self.assertEqual(graph["summary"], "+5 RR in 2 games")
        self.assertIn("Ascendant 2", [line["label"] for line in graph["lines"]])

    def test_rr_keeps_counting_above_immortal(self):
        self.assertEqual(rank_history.points(27, 550) - rank_history.points(24, 0), 550)

    def test_every_demo_graph_fits_its_axis(self):
        for seed in range(40):
            for player in build_demo_match(seed)[0].values():
                built = rank_graph.build(player)
                for name in ("recent", "career"):
                    graph = built[name]
                    for point in graph["points"]:
                        self.assertTrue(graph["low"] <= point["value"] <= graph["high"])
                    if graph["points"]:
                        self.assertTrue(1 <= len(graph["lines"]) <= 9, graph["lines"])
                if built["recent"]["points"]:
                    last = built["recent"]["points"][-1]
                    self.assertEqual(last["detail"], f"{player['rank']}, {player['rr']} RR")


class PlayerCardTests(unittest.TestCase):
    def test_equipped_card_beats_one_from_an_old_match(self):
        from core.api_client import ValoRank
        rank = ValoRank.__new__(ValoRank)
        rank.identities = {}
        rank._save_identity("p", "old", "t", current=False)
        self.assertEqual(rank.identities["p"]["card"], "old")
        rank._save_identity("p", "new", None, current=True)
        rank._save_identity("p", "older", "t", current=False)
        rank._save_identity("p", "", "t", current=True)
        self.assertEqual(rank.identities["p"], {"card": "new", "title_id": ""})


class RequestTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from core.api_client import ValoRank
        self.rank = ValoRank.__new__(ValoRank)
        self.rank.zero_check = {"p": 60}
        self.rank.handler = type("Handler", (), {"shard": "eu", "match_id_header": {}})()

    async def test_asks_for_twenty_games(self):
        self.rank.request_json = AsyncMock(return_value={"Matches": []})
        await self.rank._competitive_updates(None, "p")
        self.assertIn("endIndex=20", self.rank.request_json.await_args.args[2])

    async def test_falls_back_if_riot_refuses_twenty(self):
        self.rank.request_json = AsyncMock(side_effect=[RuntimeError("HTTP 400"), {"Matches": [1]}])
        with patch("builtins.print"):
            self.assertEqual(await self.rank._competitive_updates(None, "p"), {"Matches": [1]})
        self.assertIn("endIndex=3", self.rank.request_json.await_args.args[2])


class OlderGamesTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from core.api_client import ValoRank
        self.rank = ValoRank.__new__(ValoRank)
        self.rank.handler = type("Handler", (), {"shard": "eu"})()
        self.rank.modified_header = {}
        self.rank.used_puuids = ["p"]
        self.rank.rank_history = {"p": {"career": [{}], "recent": []}}
        self.games = [{"MatchID": str(n), "TierAfterUpdate": 13, "MatchStartTime": n} for n in range(100)]
        self.rank.rr_updates = {"p": {"matches": self.games[:20], "complete": False}}
        self.available, self.asked = 100, []
        self.rank.request_json = self.request
        patcher = patch("core.api_client.SharedSession.get", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    async def request(self, session, method, url, *args, **kwargs):
        start, end = (int(part.split("=")[1]) for part in url.split("?")[1].split("&")[:2])
        self.asked.append((start, end))
        return {"Matches": self.games[:self.available][start:end]}

    async def test_loads_sixty_in_two_requests_and_only_once(self):
        self.assertTrue(self.rank.can_load_rank_history("p"))
        self.assertTrue(await self.rank.load_rank_history("p"))
        self.assertEqual(self.asked, [(20, 40), (40, 60)])
        recent = self.rank.rank_history["p"]["recent"]
        self.assertEqual([game["time"] for game in recent], list(range(59, -1, -1)))
        self.assertFalse(self.rank.can_load_rank_history("p"))

    async def test_stops_when_riot_runs_out(self):
        self.available = 27
        await self.rank.load_rank_history("p")
        self.assertEqual(self.asked, [(20, 40)])
        self.assertEqual(len(self.rank.rank_history["p"]["recent"]), 27)

    async def test_repeated_games_are_not_added_twice(self):
        self.rank.request_json = AsyncMock(return_value={"Matches": self.games[:20]})
        self.assertFalse(await self.rank.load_rank_history("p"))
        self.assertEqual(self.rank.request_json.await_count, 1)

    async def test_failure_keeps_what_we_have_and_waits_before_retrying(self):
        self.rank.request_json = AsyncMock(side_effect=RuntimeError("rate limited"))
        with patch("builtins.print"):
            self.assertFalse(await self.rank.load_rank_history("p"))
        self.assertEqual(len(self.rank.rr_updates["p"]["matches"]), 20)
        self.assertFalse(self.rank.can_load_rank_history("p"))

    async def test_nothing_is_asked_while_the_lobby_is_still_loading(self):
        self.rank.used_puuids = []
        self.assertFalse(self.rank.can_load_rank_history("p"))


if __name__ == "__main__":
    unittest.main()
