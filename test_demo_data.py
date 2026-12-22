"""Demo mode data; never launch Riot or contact upstream services."""

import unittest

from core.demo_data import DEMO_SELF_PUUID, build_demo_match

REQUIRED_KEYS = {
    "name", "tag", "agent", "level", "matches", "wl", "acs", "kd", "hs",
    "rank", "rr", "peak_rank", "peak_act", "team", "rating_change", "skins", "puuid",
}


class DemoDataTests(unittest.TestCase):
    def test_builds_full_five_v_five_lobby(self):
        players, gs, self_puuid = build_demo_match(seed=1)

        self.assertEqual(len(players), 10)
        teams = [player["team"] for player in players.values()]
        self.assertEqual(teams.count("Red"), 5)
        self.assertEqual(teams.count("Blue"), 5)
        self.assertEqual(self_puuid, DEMO_SELF_PUUID)
        self.assertIn(self_puuid, players)
        self.assertEqual(len(gs), 2)

    def test_players_have_every_field_the_ui_reads(self):
        players, _gs, _self_puuid = build_demo_match(seed=2)
        for player in players.values():
            self.assertTrue(REQUIRED_KEYS.issubset(player), REQUIRED_KEYS - set(player))
            self.assertEqual(len(player["rating_change"]), 5)

    def test_same_seed_gives_same_lobby(self):
        first, _, _ = build_demo_match(seed=3)
        second, _, _ = build_demo_match(seed=3)
        self.assertEqual(first, second)

    def test_includes_party_groups(self):
        players, _gs, _self_puuid = build_demo_match(seed=4)
        groups = {player.get("party_group_index") for player in players.values()}
        self.assertTrue({0, 1}.issubset(groups))


if __name__ == "__main__":
    unittest.main()
