"""Player row building for the Qt Quick UI; no Qt, Riot or network needed."""

import unittest
from unittest.mock import patch

from backend import assets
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


class SkinPictureTests(unittest.TestCase):
    def tearDown(self):
        assets.clear_caches()

    def test_skins_without_their_own_icon_still_get_a_picture(self):
        def skin(name, icon, chroma_icon, render):
            return {"uuid": name, "displayName": name, "displayIcon": icon, "levels": [{"uuid": name + "-level"}],
                    "chromas": [{"uuid": name + "-chroma", "displayIcon": chroma_icon, "fullRender": render}]}
        data = {"data": [skin("Standard Bulldog", "x.png", "x.png", "gun.png"), skin("Nitro Odin", None, None, "odin.png"),
                         skin("VCT26 x FNC Classic", "team.png", "wrong.png", "team.png")]}
        assets.clear_caches()
        with patch("backend.assets._load_json", return_value=data):
            for name, picture in (("Standard Bulldog", "gun.png"), ("Nitro Odin", "odin.png"), ("VCT26 x FNC Classic", "team.png")):
                for part in ("-level", "-chroma"):
                    self.assertEqual(assets.skin_icon(name + part), picture)

    def test_a_saved_x_picture_is_not_used(self):
        data = {"data": [{"uuid": "v", "displayName": "Standard Vandal", "chromas": [{"uuid": "c", "fullRender": "gun.png"}]}]}
        assets.clear_caches()
        with patch("backend.assets._load_json", return_value=data), patch("backend.assets._file_url", return_value="file:///x.png"):
            with patch("backend.assets.wrong_picture", return_value=True):
                self.assertEqual(assets.skin_icon("v"), "gun.png")
            with patch("backend.assets.wrong_picture", return_value=False):
                self.assertEqual(assets.skin_icon("v"), "file:///x.png")


class RareBuddyTests(unittest.TestCase):
    def buddies(self, **skins):
        def buddy(uuid, name):
            return {"uuid": uuid, "displayName": name, "displayIcon": uuid + ".png", "levels": [{"uuid": uuid + "-level"}]}
        data = {"data": [buddy("riot", "Fist Bump Buddy"), buddy("rad", "V26A6: Radiant Buddy"), buddy("imm", "V26A6: Immortal Buddy")]}
        assets.clear_caches()
        with patch("backend.assets._load_json", return_value=data), patch("backend.assets._file_url", return_value=""):
            row = build_row({"puuid": "x", "skins": {gun: ["skin", buddy_id] for gun, buddy_id in skins.items()}})
        assets.clear_caches()
        return [(buddy["name"], buddy["image"]) for buddy in row["rareBuddies"]]

    def test_riot_and_radiant_buddies_show_once_with_riot_first(self):
        self.assertEqual(self.buddies(Vandal="rad-level", Phantom="riot-level", Ghost="rad-level"),
                         [("Riot gun buddy", "riot.png"), ("V26A6: Radiant Buddy", "rad.png")])

    def test_other_buddies_and_none_show_nothing(self):
        self.assertEqual(self.buddies(Vandal="imm-level", Phantom=None), [])


class PlayerCardTests(unittest.TestCase):
    def test_banner_and_title(self):
        titles = {"data": [{"uuid": "T1", "titleText": "Foxy"}]}
        card = "30b64514-440d-1261-f863-6bbb180263f9"
        assets.clear_caches()
        with patch("backend.assets._load_json", return_value=titles):
            row = build_row({"puuid": "x", "card": card, "title_id": "t1"})
        assets.clear_caches()
        self.assertTrue(row["card"].endswith(f"/playercards/{card}/largeart.png"))
        self.assertEqual(row["title"], "Foxy")
        self.assertEqual((build_row({"puuid": "x"})["card"], build_row({"puuid": "x"})["title"]), ("", ""))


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
