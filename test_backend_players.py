"""Player row building for the Qt Quick UI; no Qt, Riot or network needed."""

import unittest

from backend.players import build_row, split_teams, stat_band, player_skins, clipboard_name, starting_side
from core.demo_data import build_demo_match


class StatBandTests(unittest.TestCase):
    def test_matches_old_ui_thresholds(self):
        self.assertEqual(stat_band("kd", "0.85"), "bad")
        self.assertEqual(stat_band("kd", "1.0"), "ok")
        self.assertEqual(stat_band("kd", "1.2"), "good")
        self.assertEqual(stat_band("kd", "1.3"), "great")
        self.assertEqual(stat_band("wl", "60%"), "great")
        self.assertEqual(stat_band("hs", "N/A"), "")


class RowTests(unittest.TestCase):
    def setUp(self):
        self.players, self.gs, self.me = build_demo_match(seed=7)

    def test_rows_have_display_fields(self):
        for player in self.players.values():
            row = build_row(player, self.me)
            for key in ("name", "agent", "rank", "rrChanges", "kdBand", "trackerUrl"):
                self.assertIn(key, row)
        self.assertTrue(build_row(self.players[self.me], self.me)["isSelf"])

    def test_flag_reason(self):
        player = self.players[self.me]
        row = build_row(player, self.me, flagged_players={self.me: {"reason": "smurf"}})
        self.assertTrue(row["flagged"])
        self.assertEqual(row["flagReason"], "smurf")

    def test_missing_values_are_safe(self):
        row = build_row({"puuid": "x"})
        self.assertEqual(row["kd"], "N/A")
        self.assertEqual(row["games"], 0)
        self.assertEqual(row["partyIndex"], -1)
        self.assertEqual(clipboard_name({"name": "Jett"}), "Jett")

    def test_skins_cover_every_weapon(self):
        skins = player_skins(self.players[self.me])
        self.assertEqual(len(skins), 21)


class SplitTests(unittest.TestCase):
    def test_your_team_first(self):
        players, gs, me = build_demo_match(seed=7)
        players[me]["team"] = "Blue"
        ally, enemy, ally_title, _ = split_teams(players, me)
        self.assertEqual(ally_title, "Your team")
        self.assertIn(me, [p["puuid"] for p in ally])
        self.assertEqual(len(ally) + len(enemy), 10)

    def test_red_attacks_first_and_blue_defends_first(self):
        players, _, me = build_demo_match(seed=7)
        ally, enemy, _, _ = split_teams(players, me)
        self.assertEqual(starting_side(ally), "Attack")   # demo puts you on Red
        self.assertEqual(starting_side(enemy), "Defense")
        self.assertEqual(starting_side(ally, "Deathmatch"), "")

    def test_deathmatch_alternates(self):
        players, _, me = build_demo_match(seed=7)
        ally, enemy, _, _ = split_teams(players, me, "Deathmatch")
        self.assertEqual((len(ally), len(enemy)), (5, 5))


if __name__ == "__main__":
    unittest.main()
