"""Deep Insight: reading matches, finding habits and loading them from Riot. No Qt window or network."""

import asyncio
import json
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from backend import deep_view
from core import deep_insight
from core.api_client import ValoRank
from core.demo_data import build_demo_match, build_demo_reports
from core.weapons import WEAPON_IDS

MAP = {
    "uuid": "map-1", "mapUrl": "/Game/Test", "displayName": "Testville",
    "xMultiplier": 0.0001, "xScalarToAdd": 0.5, "yMultiplier": -0.0001, "yScalarToAdd": 0.5,
    "tacticalDescription": "A/B Sites",
    "callouts": [
        {"superRegionName": "Defender Side", "regionName": "Spawn", "location": {"x": 0, "y": 0}},
        {"superRegionName": "Attacker Side", "regionName": "Spawn", "location": {"x": 10000, "y": 0}},
        {"superRegionName": "A", "regionName": "Site", "location": {"x": 2000, "y": 3000}},
        {"superRegionName": "B", "regionName": "Site", "location": {"x": 2000, "y": -3000}},
    ],
}
LOOKUPS = deep_insight.Lookups(
    [{"uuid": "agent-1", "displayName": "Jett"}], [MAP], {uuid: name for name, uuid in WEAPON_IDS.items()})
TEAMS = {"me": "Blue", "mate": "Blue", "foe": "Red", "foe2": "Red"}
SPOTS = {"me": (2000, 3000), "mate": (2000, 2000), "foe": (6000, 3000), "foe2": (9000, 0)}


def spot(place):
    return {"x": place[0], "y": place[1]}


def kill(seconds, killer, victim, spots=None, gun="Vandal"):
    spots = {**SPOTS, **(spots or {})}
    return {"roundTime": seconds * 1000, "killer": killer, "victim": victim, "victimLocation": spot(spots[victim]), "assistants": [],
            "finishingDamage": {"damageItem": WEAPON_IDS[gun].upper()},
            "playerLocations": [{"subject": p, "location": spot(at)} for p, at in spots.items() if p != victim]}


def game_round(winner, role, kills, gun="Vandal"):
    return {"winningTeam": winner, "winningTeamRole": role, "playerStats": [
        {"subject": p, "kills": [k for k in kills if k["killer"] == p], "economy": {"weapon": WEAPON_IDS[gun]},
         "damage": [{"damage": 150, "headshots": 1, "bodyshots": 1, "legshots": 0}] if p == "me" else []} for p in TEAMS]}


def match(rounds, number=0, **info):
    return {
        "matchInfo": {"matchId": f"m{number}", "mapId": "/Game/Test", "gameStartMillis": 1797800000000 - number * 86400000,
                      "gamePodId": "aresriot.aws-euc1-prod.eu-gp-frankfurt-1", **info},
        "players": [{"subject": p, "teamId": t, "partyId": p, "characterId": "agent-1",
                     "stats": {"kills": 2, "deaths": 1, "assists": 0, "score": 400}} for p, t in TEAMS.items()],
        "teams": [{"teamId": "Blue", "won": True, "roundsWon": 13}, {"teamId": "Red", "won": False, "roundsWon": 5}],
        "roundResults": rounds,
    }


def read(rounds, **info):
    return deep_insight.read_match(match(rounds, **info), "me", LOOKUPS)


class ReadMatchTests(unittest.TestCase):
    def test_basics(self):
        result = read([game_round("Blue", "Defender", [kill(10, "me", "foe")])])
        self.assertEqual((result["map"], result["agent"], result["server"], result["result"], result["score"], result["party"]),
                         ("Testville", "Jett", "Frankfurt", "win", (13, 5), 1))
        mine = result["mine"]
        self.assertEqual((mine["rounds"], mine["rounds_def"], mine["rounds_def_won"], mine["rounds_atk"]), (1, 1, 1, 0))
        self.assertEqual((mine["first_kills"], mine["first_deaths"], mine["kills_with_Vandal"], mine["survived"]), (1, 0, 1, 1))
        self.assertEqual((mine["damage"], mine["heads"], mine["hits"]), (150, 1, 2))
        self.assertEqual(mine["fights_Long_won"], 1)                    # 40 metres
        self.assertEqual(result["events"][0]["place"], "Site")
        self.assertEqual(result["events"][0]["at"], (0.8, 0.3))         # minimap swaps x and y

    def test_sides_come_from_who_won(self):
        lost_defending = read([game_round("Red", "Attacker", [kill(10, "foe", "me")])])["mine"]
        self.assertEqual((lost_defending["rounds_def"], lost_defending["rounds_def_won"]), (1, 0))
        attacking = read([game_round("Blue", "Attacker", [kill(10, "me", "foe")])])["mine"]
        self.assertEqual((attacking["rounds_atk"], attacking["pushes"]), (1, 0))

    def test_a_push_is_early_and_forward_on_defence(self):
        forward = {"me": (6000, 0)}
        for seconds, place, expected in ((10, forward, 1), (40, forward, 0), (10, None, 0)):
            mine = read([game_round("Blue", "Defender", [kill(seconds, "me", "foe", place)])])["mine"]
            self.assertEqual(mine["pushes"], expected, (seconds, place))

    def test_trades_kast_and_clutches(self):
        rounds = [game_round("Blue", "Defender", [kill(30, "foe", "me"), kill(33, "mate", "foe"), kill(40, "mate", "foe2")])]
        mine = read(rounds)["mine"]
        self.assertEqual((mine["deaths_traded"], mine["kast"], mine["survived"]), (1, 1, 0))
        slow = read([game_round("Blue", "Defender", [kill(30, "foe", "me"), kill(39, "mate", "foe")])])["mine"]
        self.assertEqual((slow["deaths_traded"], slow["kast"]), (0, 0))
        clutch = read([game_round("Blue", "Defender", [kill(30, "foe", "mate"), kill(40, "me", "foe"), kill(50, "me", "foe2")])])["mine"]
        self.assertEqual((clutch["clutches"], clutch["clutches_won"]), (1, 1))

    def test_team_kills_and_deaths_without_a_killer_are_not_fights(self):
        mine = read([game_round("Blue", "Defender", [kill(10, "me", "mate"), kill(20, "nobody", "foe", {"nobody": (0, 0)})])])["mine"]
        self.assertEqual((mine["first_fights"], mine["kills_seen"]), (0, 0))

    def test_unusable_matches(self):
        self.assertIsNone(deep_insight.read_match({}, "me", LOOKUPS))
        self.assertIsNone(deep_insight.read_match(match([]), "me", LOOKUPS))
        self.assertIsNone(deep_insight.read_match(match([game_round("Blue", "Defender", [])]), "stranger", LOOKUPS))

    def test_new_maps_and_agents_do_not_break_it(self):
        result = deep_insight.read_match(match([game_round("Blue", "Defender", [kill(10, "me", "foe")])]), "me", deep_insight.Lookups())
        self.assertEqual((result["map"], result["agent"], result["mine"]["first_kills"]), ("", "", 1))
        self.assertTrue(deep_view.build([result])["cards"])


class InsightTests(unittest.TestCase):
    def games(self, count, eager):
        first = [kill(10, "me", "foe"), kill(30, "mate", "foe2")] if eager else [kill(10, "mate", "foe"), kill(30, "mate", "foe2")]
        return [read([game_round("Blue", "Attacker", first)] * 10, number=n) for n in range(count)]

    def test_a_clear_habit_is_found_and_described(self):
        found = {item["key"]: item for item in deep_view.find_insights(self.games(10, True))}
        self.assertTrue({"entry", "early_atk"} & set(found))
        for item in found.values():
            self.assertNotIn("{", item["evidence"])
            self.assertTrue(item["title"] and item["advice"])

    def test_too_few_games_says_so(self):
        report = deep_view.build(self.games(3, True))
        self.assertEqual(report["insights"], [])
        self.assertIn("Only 3 ranked games", report["insightNote"])

    def test_playing_like_everyone_else_gives_no_habits(self):
        same = {"mine": {"rounds": 1000, "first_deaths": 100, "survived": 270}, "others": {"rounds": 9000, "first_deaths": 900, "survived": 2430}}
        matches = [dict(same, map="X") if n == 0 else {"mine": {}, "others": {}, "map": "X"} for n in range(10)]
        self.assertEqual(deep_view.find_insights(matches), [])

    def test_site_only_counts_the_map_being_played(self):
        rounds = [game_round("Blue", "Defender", [kill(10, "me", "foe")])] * 10
        matches = [read(rounds, number=n) for n in range(2)]
        self.assertEqual(deep_view.site_insight(matches, "Testville")["title"], "Usually defends A on Testville")
        self.assertIsNone(deep_view.site_insight(matches, "Bind"))
        self.assertIsNone(deep_view.site_insight(matches[:1], "Testville"))     # only 10 rounds


class DemoTests(unittest.TestCase):
    def test_every_demo_player_gets_a_full_page(self):
        lookups = deep_insight.Lookups([{"uuid": "agent-1", "displayName": "Jett"}], [MAP] * 3, LOOKUPS.weapons)
        many_callouts = dict(MAP, callouts=MAP["callouts"] * 3)
        files = {"agent_uuids.json": {"data": [{"uuid": "agent-1", "displayName": "Jett", "isPlayableCharacter": True}] },
                 "map_uuids.json": {"data": [many_callouts] * 3}}
        players = list(build_demo_match(1)[0].values())[:3]
        with patch("core.demo_data._load_json", lambda path: files[path.replace("\\", "/").split("/")[-1]]), \
                patch("core.demo_data.random.Random.sample", lambda self, items, count: (list(items) * count)[:count]):
            for player in players:
                reports = build_demo_reports(player, seed=1, games=12)
                matches = [deep_insight.read_match(report, "me", lookups) for report in reports]
                report = deep_view.build(matches, player, "Testville")
                self.assertEqual(report["games"], 12)
                json.dumps(report)      # plain data only, or QML can't read it
                keys = [card["key"] for card in report["cards"]]
                self.assertEqual(keys, ["rank", "performance", "agents", "maps", "style", "guns", "positioning", "activity"])
                for card in report["cards"]:
                    for block in card["blocks"]:
                        for row in block.get("rows", []):
                            for bar in ("bar", "ownBar", "normalBar"):
                                self.assertTrue(0 <= row.get(bar, 0) <= 1, row)


class LoadingTests(unittest.IsolatedAsyncioTestCase):
    def rank(self, total, broken=()):
        rank = ValoRank.__new__(ValoRank)
        rank.handler = SimpleNamespace(shard="eu")
        rank.modified_header = {"a": "b"}
        rank._match_downloads = {}
        self.pages, self.fetched = [], []

        async def request_json(session, method, url, context, headers=None, **_):
            start, end = (int(part.split("=")[1]) for part in url.split("?")[1].split("&")[:2])
            self.pages.append((start, end))
            return {"Total": total, "History": [{"MatchID": str(n)} for n in range(start, min(end, total))]}

        async def fetch(session, url, headers=None, retries=3):
            match_id = url.rsplit("/", 1)[1]
            self.fetched.append(match_id)
            return None if match_id in broken else match([game_round("Blue", "Defender", [kill(10, "me", "foe")])], int(match_id))
        rank.request_json, rank.fetch = request_json, fetch
        return rank

    async def load(self, rank):
        self.progress = []
        with patch("core.api_client.SharedSession.get", return_value=None):
            return await rank.deep_matches("me", LOOKUPS, on_progress=lambda *step: self.progress.append(step))

    async def test_stops_at_fifty(self):
        matches, found = await self.load(self.rank(300))
        self.assertEqual((len(matches), found), (50, 50))
        self.assertEqual(self.pages, [(0, 20), (20, 40), (40, 50)])
        self.assertEqual(self.progress[-1], (50, 50))

    async def test_uses_what_there_is_and_survives_failures(self):
        matches, found = await self.load(self.rank(23, broken=("3", "7")))
        self.assertEqual((len(matches), found), (21, 23))
        self.assertEqual(self.progress[-1], (23, 23))

    async def test_no_ranked_games(self):
        self.assertEqual(await self.load(self.rank(0)), ([], 0))
        self.assertEqual(len(self.pages), 1)

    async def test_games_the_lobby_has_are_not_downloaded_again(self):
        rank = self.rank(10)
        saved = asyncio.get_running_loop().create_future()
        saved.set_result(match([game_round("Blue", "Defender", [])], 0))
        rank._match_downloads["0"] = saved
        matches, _ = await self.load(rank)
        self.assertEqual(len(matches), 10)
        self.assertNotIn("0", self.fetched)
        self.assertEqual(list(rank._match_downloads), ["0"])        # the new ones aren't kept in memory

    async def test_needs_a_match(self):
        rank = self.rank(5)
        rank.handler.shard = None
        with self.assertRaises(RuntimeError):
            await self.load(rank)


class ControllerTests(unittest.IsolatedAsyncioTestCase):
    def controller(self, loader):
        from backend.controller import AppController

        class Page:
            startDeep, _load_deep, _watch_deep_limit = AppController.startDeep, AppController._load_deep, AppController._watch_deep_limit
            deepStatus, deepReport, _spawn = AppController.deepStatus, AppController.deepReport, AppController._spawn

        page = Page()
        page._demo, page._deep, page._tasks, page._map_name = False, {}, set(), "Testville"
        page.valo_rank = SimpleNamespace(frontend_data={"me": {"puuid": "me"}}, deep_matches=loader, rate_limited_until=0.0)
        page.deepChanged = MagicMock()
        return page

    async def finish(self, page):
        page.startDeep("me")
        self.assertEqual(page.deepStatus("me")["state"], "loading")
        page.startDeep("me")        # a second click changes nothing
        await page._deep["me"]["task"]
        return page.deepStatus("me")["state"]

    async def test_ready_empty_and_error(self):
        games = [read([game_round("Blue", "Defender", [kill(10, "me", "foe")])])]
        for result, state in (((games, 1), "ready"), (([], 0), "empty"), (([], 4), "error")):
            loader = AsyncMock(return_value=result)
            page = self.controller(loader)
            self.assertEqual(await self.finish(page), state)
            loader.assert_awaited_once()
            self.assertEqual(bool(page.deepReport("me")), state == "ready")
        self.assertEqual(await self.finish(self.controller(AsyncMock(side_effect=RuntimeError("no")))), "error")

    async def test_unknown_players_are_ignored(self):
        page = self.controller(AsyncMock())
        page.startDeep("stranger")
        self.assertEqual(page._deep, {})
        self.assertEqual(page.deepStatus("stranger")["state"], "")

    async def test_waiting_for_riot_is_shown(self):
        async def slow(*_, **__):
            page.valo_rank.rate_limited_until = time.monotonic() + 30
            await asyncio.sleep(1.2)
            self.seen = page.deepStatus("me")["message"]
            return [], 0
        page = self.controller(slow)
        await self.finish(page)
        self.assertIn("Riot's request limit", self.seen)


if __name__ == "__main__":
    unittest.main()
