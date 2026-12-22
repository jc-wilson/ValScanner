from core import deep_insight, rank_history
from core.detection import MatchDetectionHandler
from core.local_api import LockfileHandler
from core.valorant_uuid import UUIDHandler
from core.skins import SkinHandler
from concurrent.futures import ThreadPoolExecutor
from core.http_session import SharedSession
from core.party_tracker import PartyTracker
from core.map_instalock_agent import map_instalock_agent
import requests
import sys
import os
import re
import math
import time
import asyncio
import json
import aiohttp


class ValoRank:
    def __init__(self):
        self.used_puuids = []
        self.last_match_id = None
        self.frontend_data = {}  # Dictionary of stats for each player
        self.cmp = []  # Current Match PUUIDs
        self.ca = {}  # Current Agent
        self.player_teams = {}
        self.zero_check = {}  # Total amount of competitive matches a player has that can be loaded
        self.mmr = {}
        self.rating_changes = {}
        self.rank_history = {}
        self.rr_updates = {}  # Riot's own RR entries, newest first, and whether that is all of them
        self.identities = {}  # Player card and title
        self._match_downloads = {}  # Match ID -> download shared by everyone who played in it
        self.match_stats = {}
        self.pip = {}  # Duplicate of player_info_pre so that it doesn't get lost when you load into a match
        self.handler = MatchDetectionHandler()
        self.start = 5
        self.end = 10
        self.gs = []  # Gamemode and Server
        self.skins = {}
        self.done = 0
        self.rate_limited_until = 0.0  # when Riot last asked us to wait until (time.monotonic)
        self.uuid_handler = UUIDHandler()
        self.uuid_handler.agent_uuid_function()
        self.uuid_handler.season_uuid_function()
        self.skin_handler = SkinHandler()
        self.party_tracker = PartyTracker.get()
        self.party_detection_enabled = True
        self.version_data = self.get_version_from_log()
        self.current_act = self.uuid_handler.current_season()
        self.e1_to_e4 = [
            "3f61c772-4560-cd3f-5d3f-a7ab5abda6b3",
            "0530b9c4-4980-f2ee-df5d-09864cd00542",
            "46ea6166-4573-1128-9cea-60a15640059b",
            "97b6e739-44cc-ffa7-49ad-398ba502ceb0",
            "ab57ef51-4e59-da91-cc8d-51a5a2b9b8ff",
            "52e9749a-429b-7060-99fe-4595426a0cf7",
            "2a27e5d2-4d30-c9e2-b15a-93b8909a442c",
            "4cb622e1-4244-6da3-7276-8daaf1c01be2",
            "a16955a5-4ad0-f761-5e9e-389df1c892fb",
            "573f53ac-41a5-3a7d-d9ce-d6a6298e5704",
            "d929bc38-4ab6-7da4-94f0-ee84f8ac141e",
            "3e47230a-463c-a301-eb7d-67bb60357d4f"
        ]
        self.gamemode_list = {
            "Swiftplay": "Swiftplay",
            "Deathmatch": "Deathmatch",
            "HURM": "Team Deathmatch",
            "Quickbomb": "Spike Rush",
            "Bomb": "Competitive",
        }
        self.ttr = {
            0: "Unranked",
            3: "Iron 1",
            4: "Iron 2",
            5: "Iron 3",
            6: "Bronze 1",
            7: "Bronze 2",
            8: "Bronze 3",
            9: "Silver 1",
            10: "Silver 2",
            11: "Silver 3",
            12: "Gold 1",
            13: "Gold 2",
            14: "Gold 3",
            15: "Platinum 1",
            16: "Platinum 2",
            17: "Platinum 3",
            18: "Diamond 1",
            19: "Diamond 2",
            20: "Diamond 3",
            21: "Ascendant 1",
            22: "Ascendant 2",
            23: "Ascendant 3",
            24: "Immortal 1",
            25: "Immortal 2",
            26: "Immortal 3",
            27: "Radiant"
        }

    # Refreshes frontend
    async def updater_func(self, on_update):
        if on_update:
            on_update(self.frontend_data)
        await asyncio.sleep(0.05)

    def _format_response_preview(self, body, limit=180):
        preview = " ".join(str(body or "").split())
        if len(preview) > limit:
            return f"{preview[:limit]}..."
        return preview or "<empty>"

    def _get_retry_after_seconds(self, resp, default_seconds=2):
        retry_after = resp.headers.get("Retry-After")
        if retry_after is None:
            return default_seconds

        try:
            return max(1, math.ceil(float(retry_after)))
        except (TypeError, ValueError):
            return default_seconds

    async def _read_json_response(self, resp, context):
        body = await resp.text()

        if resp.status >= 400:
            preview = self._format_response_preview(body)
            raise RuntimeError(f"{context} failed with HTTP {resp.status}: {preview}")

        if not body.strip():
            raise RuntimeError(f"{context} returned an empty response.")

        try:
            return json.loads(body)
        except json.JSONDecodeError:
            preview = self._format_response_preview(body)
            raise RuntimeError(f"{context} returned invalid JSON: {preview}")

    async def request_json(self, session, method, url, context, headers=None, json_body=None, retries=5):
        for attempt in range(retries):
            async with session.request(method, url, headers=headers, json=json_body) as resp:
                if resp.status == 429:
                    retry_after = self._get_retry_after_seconds(resp)
                    print(
                        f"Rate limited for {context}. Waiting {retry_after}s before retry "
                        f"({attempt + 1}/{retries})."
                    )
                    self.rate_limited_until = time.monotonic() + retry_after
                    if attempt == retries - 1:
                        preview = self._format_response_preview(await resp.text())
                        raise RuntimeError(
                            f"{context} is still rate limited after {retries} attempts: {preview}"
                        )
                    await asyncio.sleep(retry_after)
                    continue

                return await self._read_json_response(resp, context)

    def get_version_from_log(self):
        log_path = os.path.expandvars(r"%LOCALAPPDATA%\VALORANT\Saved\Logs\ShooterGame.log")

        if os.path.exists(log_path):
            with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    match = re.search(r"(release-\d+\.\d+)(?:-shipping)?-(\d+-\d+)", line)
                    if match:
                        print("found version data")
                        return f"{match.group(1)}-shipping-{match.group(2)}"

        print("didnt find version data")
        return None

    async def lobby_load(self, party_id=None):
        self.frontend_data = {}
        self.handler = MatchDetectionHandler()
        if not await self.handler.detect_match_handler():
            return False
        if not self.handler.match_id_header or not self.handler.region or not self.handler.shard:
            return False

        session = SharedSession.get()
        party_info = await self.request_json(
            session,
            "GET",
            f"https://glz-{self.handler.region}-1.{self.handler.shard}.a.pvp.net/parties/v1/parties/{party_id}",
            "Party info request",
            headers=self.handler.match_id_header,
        )

        pmi = []
        for player in party_info.get("Members", []):
            pmi.append({
                "puuid": player.get("Subject"),
                "rank_up": self.ttr.get(player.get("CompetitiveTier", 0), "Unranked"),
                "level": player.get("PlayerIdentity", {}).get("AccountLevel", 0),
                "name": None,
                "tag": None
            })

        for player in pmi:
            self.frontend_data[player["puuid"]] = {
                **self._name_fields_for_puuid(player["puuid"], "N/A"),
                "agent": "N/A",
                "level": player.get("level"),
                "matches": "N/A",
                "wl": "N/A",
                "acs": "N/A",
                "kd": "N/A",
                "hs": "N/A",
                "rank": player.get("rank_up"),
                "rr": "N/A",
                "peak_rank": "Unranked",
                "peak_act": "N/A",
                "team": "Red",
                "puuid": player["puuid"]
            }
        self.apply_party_metadata()
        return True

    # Gamemode and server detection function
    def gs_func(self):
        self.gs = []
        if self.handler.player_info_pre:
            self.gs.append(self.handler.player_info_pre["Mode"])
            self.gs.append(self.handler.player_info_pre["GamePodID"])
        elif self.handler.player_info:
            self.gs.append(self.handler.player_info["ModeID"])
            self.gs.append(self.handler.player_info["GamePodID"])

        if self.gs:
            try:
                word = [word in self.gs[0] for word in self.gamemode_list]
                for i, x in enumerate(word):
                    if x == True:
                        pos = i
                for i, x in enumerate(self.gamemode_list):
                    if i == pos:
                        self.gs[0] = self.gamemode_list[x]
            except:
                self.gs[0] = "Unknown"

            self.gs[1] = self.gs[1][29:-2].capitalize()

            if self.gs[0] == "Competitive":
                if self.handler.player_info_pre:
                    if self.handler.player_info_pre["IsRanked"] == 0:
                        self.gs[0] = "Unrated"


    def set_party_detection_enabled(self, enabled):
        self.party_detection_enabled = bool(enabled)
        if not self.party_detection_enabled:
            self.party_tracker.clear_party_metadata(self.frontend_data)

    def apply_party_metadata(self):
        if not self.party_detection_enabled:
            return self.party_tracker.clear_party_metadata(self.frontend_data)
        return self.party_tracker.enrich_frontend_data(self.frontend_data)

    def _agent_name_for_puuid(self, puuid):
        character_id = self.ca.get(puuid)
        if not character_id:
            return "N/A"
        return self.uuid_handler.agent_converter(character_id) or "N/A"

    def _placeholder_name_fields(self, agent_name):
        placeholder = str(agent_name or "N/A")
        return {
            "name": placeholder,
            "game_name": placeholder,
            "tag": "",
            "name_source": "agent_placeholder",
            "xmpp_name_resolved": False,
        }

    def _name_fields_for_puuid(self, puuid, agent_name):
        existing = self.frontend_data.get(puuid) if isinstance(self.frontend_data, dict) else None
        if isinstance(existing, dict) and (
            existing.get("xmpp_name_resolved")
            or existing.get("name_source") == "name_service"
            or (agent_name == "N/A" and existing.get("name_source") == "agent_placeholder")
        ):
            return {
                "name": existing.get("name") or existing.get("display_name") or str(agent_name or "N/A"),
                "game_name": existing.get("game_name") or existing.get("name") or str(agent_name or "N/A"),
                "tag": existing.get("tag", ""),
                "name_source": existing.get("name_source") or "xmpp",
                "xmpp_name_resolved": bool(existing.get("xmpp_name_resolved")),
            }
        return self._placeholder_name_fields(agent_name)

    def _team_for_puuid(self, puuid):
        return self.player_teams.get(puuid, "Red")

    def _save_identity(self, puuid, card, title, current):
        """What they have equipped now always wins over what they wore in a past match."""
        if card and (current or puuid not in self.identities):
            self.identities[puuid] = {"card": str(card), "title_id": str(title or "")}

    def _seed_roster_player(self, puuid, team, player, slot_index):
        identity = player.get("PlayerIdentity") or {}
        self._save_identity(puuid, identity.get("PlayerCardID"), identity.get("PlayerTitleID"), current=True)
        agent_name = self._agent_name_for_puuid(puuid)
        label = agent_name
        if agent_name == "N/A":
            ally_team = (self.pip.get("AllyTeam") or {}).get("TeamID")
            label = f"{'Ally' if team == ally_team else 'Enemy'} {slot_index}"
        existing = self.frontend_data.get(puuid, {})
        self.frontend_data[puuid] = {
            **self._placeholder_name_fields(label),
            "level": (player.get("PlayerIdentity") or {}).get("AccountLevel", "N/A"),
            "matches": "N/A",
            "wl": "N/A",
            "acs": "N/A",
            "kd": "N/A",
            "hs": "N/A",
            "rank": "N/A",
            "rr": "N/A",
            "peak_rank": "Unranked",
            "peak_act": "N/A",
            "rating_change": [0, 0, 0],
            **existing,
            **self.identities.get(puuid, {}),
            "agent": agent_name,
            "team": team,
            "puuid": puuid,
        }

    async def _load_pregame_roster(self, session):
        # Discover opponents from loadout subjects, not AllyTeam.
        try:
            loadouts = await self.request_json(
                session,
                "GET",
                f"https://glz-{self.handler.region}-1.{self.handler.shard}.a.pvp.net/pregame/v1/matches/{self.handler.in_match}/loadouts",
                "Pregame loadouts request",
                headers=self.modified_header,
            )
            if not isinstance(loadouts, dict) or not isinstance(loadouts.get("Loadouts"), list):
                raise RuntimeError("Pregame loadouts response did not include a Loadouts list.")
        except (RuntimeError, aiohttp.ClientError, asyncio.TimeoutError) as exc:
            print(f"Pregame opponent lookup unavailable: {exc}")
            loadouts = {"Loadouts": []}

        self.skin_handler.skins = None
        self.skin_handler.skins_pre = loadouts
        ally_team = self.pip.get("AllyTeam") or {}
        ally_team_id = ally_team.get("TeamID") or "Blue"
        enemy_team_id = "Blue" if ally_team_id == "Red" else "Red"
        roster = {}

        def add_player(player, team):
            if not isinstance(player, dict):
                return
            puuid = str(player.get("Subject") or "").strip()
            if not puuid:
                return
            if puuid not in roster:
                roster[puuid] = dict(player)
                self.player_teams[puuid] = team
            elif player.get("CharacterID") and not roster[puuid].get("CharacterID"):
                roster[puuid]["CharacterID"] = player["CharacterID"]

        for player in ally_team.get("Players") or []:
            add_player(player, ally_team_id)
        enemy_team = self.pip.get("EnemyTeam") or {}
        for player in enemy_team.get("Players") or []:
            add_player(player, enemy_team.get("TeamID") or enemy_team_id)
        for player in loadouts["Loadouts"]:
            add_player(player, enemy_team_id)

        self.cmp = list(roster)
        self.ca = {puuid: player.get("CharacterID") for puuid, player in roster.items()}
        slots = {}
        for puuid, player in roster.items():
            team = self.player_teams[puuid]
            slots[team] = slots.get(team, 0) + 1
            self._seed_roster_player(puuid, team, player, slots[team])

        await self._resolve_roster_names(session)

    async def _resolve_roster_names(self, session):
        puuids = [puuid for puuid in self.cmp if not (
            self.frontend_data[puuid].get("xmpp_name_resolved")
            or self.frontend_data[puuid].get("name_source") == "name_service"
        )]
        if not puuids:
            return
        try:
            names = await self.request_json(
                session,
                "PUT",
                f"https://pd.{self.handler.shard}.a.pvp.net/name-service/v2/players",
                "Name service request",
                headers=self.modified_header,
                json_body=puuids,
                retries=1,
            )
        except (RuntimeError, aiohttp.ClientError, asyncio.TimeoutError) as exc:
            print(f"Pregame names unavailable: {exc}")
            return
        if not isinstance(names, list):
            return
        for name_data in names:
            if not isinstance(name_data, dict):
                continue
            puuid = str(name_data.get("Subject") or name_data.get("subject") or "").strip()
            player = self.frontend_data.get(puuid)
            if player is None or player.get("xmpp_name_resolved"):
                continue
            game_name = str(name_data.get("GameName") or name_data.get("gameName") or "").strip()
            tag = str(name_data.get("TagLine") or name_data.get("tagLine") or "").strip()
            if game_name:
                player.update({
                    "name": f"{game_name}#{tag}" if tag else game_name,
                    "game_name": game_name,
                    "tag": tag,
                    "name_source": "name_service",
                    "xmpp_name_resolved": False,
                })

    async def valo_stats(self, prematch_id=None, match_id=None, map_instalock=None):
        if prematch_id:
            self.handler = MatchDetectionHandler(prematch_id=prematch_id)
        elif match_id:
            self.handler = MatchDetectionHandler(match_id=match_id)
        else:
            self.handler = MatchDetectionHandler()

        if not await self.handler.player_info_retrieval():
            return False

        current_match_id = self.handler.in_match
        if not current_match_id or not self.handler.match_id_header:
            return False

        if self.last_match_id != current_match_id:
            self.used_puuids = []
            self.last_match_id = current_match_id
            self.frontend_data = {}
            self.cmp = []
            self.ca = {}
            self.player_teams = {}
            self.zero_check = {}
            self.mmr = {}
            self.rating_changes = {}
            self.rank_history = {}
            self.rr_updates = {}
            self.identities = {}
            self._match_downloads = {}
            self.match_stats = {}
            self.pip = {}
            self.start = 5
            self.end = 10
            self.gs = []
            self.gs_func()
            self.done = 0
            self.skin_handler.skins = None
            self.skin_handler.skins_pre = None

        if self.handler.player_info_pre:
            self.pip = self.handler.player_info_pre

            if map_instalock and prematch_id and self.pip.get("MapID"):
                asyncio.create_task(map_instalock_agent(self.pip["MapID"], self.handler, delay_seconds=getattr(self, "instalock_delay_seconds", 6.5)))

        self.modified_header = dict(self.handler.match_id_header or {})
        if not self.modified_header:
            return False
        if self.version_data:
            self.modified_header["X-Riot-ClientVersion"] = self.version_data

        session = SharedSession.get()
        if self.handler.player_info:
            # The match ID can stay the same when pregame becomes core-game.
            if self.skin_handler.skins_pre is not None:
                self.skin_handler.skins = None
                self.skin_handler.skins_pre = None
            roster = {
                player["Subject"]: player
                for player in self.handler.player_info.get("Players", [])
                if isinstance(player, dict) and player.get("Subject")
            }
            self.cmp = list(roster)
            self.ca = {puuid: player.get("CharacterID") for puuid, player in roster.items()}
            self.player_teams = {puuid: player.get("TeamID") for puuid, player in roster.items()}
            for index, (puuid, player) in enumerate(roster.items(), 1):
                self._seed_roster_player(puuid, self.player_teams[puuid], player, index)
        elif self.handler.player_info_pre:
            await self._load_pregame_roster(session)

        self.frontend_data = {puuid: self.frontend_data[puuid] for puuid in self.cmp}
        self.used_puuids = [puuid for puuid in self.used_puuids if puuid in self.frontend_data]

        async def stat_collector(puuid, session):
            if puuid in self.used_puuids:
                return
            else:
                valorant_mmr = None

                valorant_mmr = await self.request_json(
                    session,
                    "GET",
                    f"https://pd.{self.handler.shard}.a.pvp.net/mmr/v1/players/{puuid}",
                    f"MMR request for {puuid}",
                    headers=self.modified_header,
                )

                self._save_career(puuid, valorant_mmr)

                if valorant_mmr["LatestCompetitiveUpdate"]:
                    peak_rank = 0
                    peak_act = None
                    for season in valorant_mmr["QueueSkills"]["competitive"]["SeasonalInfoBySeasonID"]:
                        try:
                            if season in self.e1_to_e4:
                                for tier in valorant_mmr["QueueSkills"]["competitive"]["SeasonalInfoBySeasonID"][season][
                                    "WinsByTier"]:
                                    if int(tier) > 20:
                                        tier = int(tier) + 3
                                    if int(tier) >= peak_rank:
                                        peak_rank = int(tier)
                                        peak_act = season
                            else:
                                for tier in valorant_mmr["QueueSkills"]["competitive"]["SeasonalInfoBySeasonID"][season][
                                    "WinsByTier"]:
                                    if int(tier) >= peak_rank:
                                        peak_rank = int(tier)
                                        peak_act = season
                        except TypeError:
                            continue

                    peak_act_final = self.uuid_handler.season_converter(peak_act)
                    if len(peak_act_final) > 6:
                        peak_act_final == "N/A"

                    if valorant_mmr["LatestCompetitiveUpdate"]["SeasonID"] == self.current_act:
                        self.mmr[puuid] = {
                            "current_data": {
                                "currenttierpatched": self.ttr[
                                    valorant_mmr["LatestCompetitiveUpdate"]["TierAfterUpdate"]],
                                "ranking_in_tier": valorant_mmr["LatestCompetitiveUpdate"]["RankedRatingAfterUpdate"]
                            },
                            "highest_rank": {
                                "patched_tier": self.ttr[peak_rank],
                                "peak_act": peak_act_final,
                                "season": peak_act_final
                            }
                        }
                    else:
                        self.mmr[puuid] = {
                            "current_data": {
                                "currenttierpatched": "Unranked",
                                "ranking_in_tier": 50
                            },
                            "highest_rank": {
                                "patched_tier": self.ttr[peak_rank],
                                "peak_act": peak_act_final,
                                "season": peak_act_final
                            }
                        }
                else:
                    self.mmr[puuid] = {
                        "current_data": {
                            "currenttierpatched": "Unranked",
                            "ranking_in_tier": 0
                        },
                        "highest_rank": {
                            "patched_tier": "Unranked",
                            "peak_act": "N/A",
                            "season": "N/A"
                        }
                    }

                self.mmr[puuid]["highest_rank"]["season"] = self.mmr[puuid]["highest_rank"]["season"].replace("e10",
                                                                                                              "v25")
                self.mmr[puuid]["highest_rank"]["season"] = self.mmr[puuid]["highest_rank"]["season"].replace("e11",
                                                                                                              "v26")
                self.mmr[puuid]["highest_rank"]["season"] = self.mmr[puuid]["highest_rank"]["season"].replace("e12",
                                                                                                              "v27")

                self.mmr[puuid]["highest_rank"]["patched_tier"] = self.mmr[puuid]["highest_rank"][
                    "patched_tier"].replace("Unset", "Unranked")
                self.mmr[puuid]["highest_rank"]["patched_tier"] = self.mmr[puuid]["highest_rank"][
                    "patched_tier"].replace("Unrated", "Unranked")

                self.mmr[puuid]["current_data"]["currenttierpatched"] = self.mmr[puuid]["current_data"][
                    "currenttierpatched"].replace("Unset", "Unranked")
                self.mmr[puuid]["current_data"]["currenttierpatched"] = self.mmr[puuid]["current_data"][
                    "currenttierpatched"].replace("Unrated", "Unranked")

                # Show the rank even if the games below can't be loaded.
                self.frontend_data[puuid].update({
                    "rank": self.mmr[puuid]["current_data"]["currenttierpatched"],
                    "rr": self.mmr[puuid]["current_data"]["ranking_in_tier"],
                    "peak_rank": self.mmr[puuid]["highest_rank"]["patched_tier"],
                    "peak_act": self.mmr[puuid]["highest_rank"]["season"].upper(),
                })

                riot_matches = await self.request_json(
                    session,
                    "GET",
                    f"https://pd.{self.handler.shard}.a.pvp.net/match-history/v1/history/{puuid}?startIndex={0}&endIndex={5}&queue=competitive",
                    f"Competitive match history request for {puuid}",
                    headers=self.handler.match_id_header,
                )

                self.zero_check[puuid] = (riot_matches["Total"])

                if riot_matches["Total"] == 0:
                    riot_name = await self.request_json(
                        session,
                        "GET",
                        f"https://pd.{self.handler.shard}.a.pvp.net/match-history/v1/history/{puuid}?startIndex={0}&endIndex={1}",
                        f"Fallback match history request for {puuid}",
                        headers=self.handler.match_id_header,
                    )

                    if riot_name["Total"] == 0:
                        agent_name = self._agent_name_for_puuid(puuid)
                        print(f"{puuid} ({agent_name}) has not played a game in the last 30 days")

                        bor = self._team_for_puuid(puuid)

                        self.frontend_data[puuid] = {
                            **self._name_fields_for_puuid(puuid, agent_name),
                            "agent": agent_name,
                            "level": "N/A",
                            "matches": 0,
                            "wl": "N/A",
                            "acs": "N/A",
                            "kd": "N/A",
                            "hs": "N/A",
                            "rank": self.mmr[puuid]["current_data"]["currenttierpatched"],
                            "rr": self.mmr[puuid]["current_data"]["ranking_in_tier"],
                            "peak_rank": self.mmr[puuid]["highest_rank"]["patched_tier"],
                            "peak_act": self.mmr[puuid]["highest_rank"]["season"].upper(),
                            "team": bor,
                            "rating_change": [0, 0, 0],
                            "puuid": puuid
                        }
                        self.used_puuids.append(puuid)
                        return

                    match_id_name = riot_name["History"][0]["MatchID"]

                    print(f"session: {session}")
                    match_stats_name = await self._match_details(session, match_id_name, retries=5)
                    if match_stats_name is None:
                        raise RuntimeError(f"Fallback match details unavailable for {puuid}")

                    ntl = []  # Name Tag Level
                    for player in match_stats_name["players"]:
                        if player["subject"] == puuid:
                            self._save_identity(puuid, player.get("playerCard"), player.get("playerTitle"), current=False)
                            ntl.append({
                                "level": player.get("accountLevel"),
                            })

                    agent_name = self._agent_name_for_puuid(puuid)
                    print(f"{puuid} ({agent_name}) has not played competitive in the last 30 days/100 matches")

                    bor = self._team_for_puuid(puuid)

                    self.frontend_data[puuid] = {
                        **self._name_fields_for_puuid(puuid, agent_name),
                        "agent": agent_name,
                        "level": ntl[0]["level"],
                        "matches": 0,
                        "wl": "N/A",
                        "acs": "N/A",
                        "kd": "N/A",
                        "hs": "N/A",
                        "rank": self.mmr[puuid]["current_data"]["currenttierpatched"],
                        "rr": self.mmr[puuid]["current_data"]["ranking_in_tier"],
                        "peak_rank": self.mmr[puuid]["highest_rank"]["patched_tier"],
                        "peak_act": self.mmr[puuid]["highest_rank"]["season"].upper(),
                        "team": bor,
                        "rating_change": [0, 0, 0],
                        "puuid": puuid
                    }
                    self.used_puuids.append(puuid)
                    return
                else:
                    rating_change = await self._competitive_updates(session, puuid)
                    self.rank_history.setdefault(puuid, {})["recent"] = rank_history.recent(rating_change)
                    self.rr_updates[puuid] = {"matches": list(rating_change["Matches"]), "complete": False}
                    self.rating_changes[puuid] = [
                        match["RankedRatingEarned"] for match in rating_change["Matches"][:5]
                    ]

                riot_match_ids = []
                for match in riot_matches["History"]:
                    riot_match_ids.append(match["MatchID"])

                async def gather_matches():
                    tasks = [self._match_details(session, match_id) for match_id in riot_match_ids]
                    # A match that failed to download is None. Use the ones that worked.
                    self.match_stats[puuid] = [match for match in await asyncio.gather(*tasks) if match]

                await gather_matches()
                if not self.match_stats[puuid]:
                    raise RuntimeError("none of their recent matches could be downloaded")
                await self.calc_stats(puuid, session)
                self.used_puuids.append(puuid)

        if not self.cmp:
            return False

        session = SharedSession.get()
        tasks = [asyncio.create_task(stat_collector(puuid, session)) for puuid in self.cmp]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for puuid, result in zip(self.cmp, results):
            if isinstance(result, Exception):
                print(f"Stats unavailable for {puuid}: {result}")

        for index, puuid in enumerate(self.cmp):
            if puuid in self.frontend_data:
                self.frontend_data[puuid].update(self.identities.get(puuid, {}))
                if puuid in self.rank_history:
                    self.frontend_data[puuid]["rank_history"] = self.rank_history[puuid]
                agent_name = self._agent_name_for_puuid(puuid)
                self.frontend_data[puuid]["agent"] = agent_name
                self.frontend_data[puuid].update(self._name_fields_for_puuid(puuid, agent_name))

        await self.assign_skins()
        self.apply_party_metadata()
        return True

    def _save_career(self, puuid, mmr):
        """Rank per act. It only feeds the graphs, so bad data must not cost the player's stats."""
        try:
            acts = {
                season["uuid"]: (season["startTime"], self.uuid_handler.season_converter(season["uuid"]).upper())
                for season in self.uuid_handler.season_uuids.get("data", [])
                if season.get("type") == "EAresSeasonType::Act"
            }
            self.rank_history.setdefault(puuid, {})["career"] = rank_history.career(mmr, acts, self.e1_to_e4)
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            print(f"Rank history unavailable for {puuid}: {exc!r}")

    async def _competitive_updates(self, session, puuid):
        """Recent RR changes. Asks for enough to draw a graph, else the three we always used."""
        total = self.zero_check[puuid]
        counts = [min(rank_history.RECENT_GAMES, total)]
        if counts[0] > 3:
            counts.append(3)
        for count in counts:
            try:
                return await self.request_json(
                    session,
                    "GET",
                    f"https://pd.{self.handler.shard}.a.pvp.net/mmr/v1/players/{puuid}/competitiveupdates?startIndex=0&endIndex={count}&queue=competitive",
                    f"Competitive updates request for {puuid}",
                    headers=self.handler.match_id_header,
                )
            except RuntimeError as exc:
                if count == counts[-1]:
                    raise
                print(f"{exc}. Trying a shorter RR history.")

    def can_load_rank_history(self, puuid):
        """False while the lobby is loading, for players with no ranked games, and once it's all here."""
        updates = self.rr_updates.get(puuid) or {}
        return bool(
            puuid in self.used_puuids
            and (self.rank_history.get(puuid) or {}).get("career")
            and not updates.get("complete")
            and time.monotonic() >= updates.get("retry_at", 0)
        )

    async def load_rank_history(self, puuid):
        """Fetch older RR changes for one player, up to FULL_HISTORY games. Returns True if any were added."""
        # Kept locally, because a new match replaces all of these while we wait.
        history = self.rank_history.setdefault(puuid, {})
        updates = self.rr_updates.setdefault(puuid, {"matches": [], "complete": False})
        matches, session = updates["matches"], SharedSession.get()
        added = False
        while len(matches) < rank_history.FULL_HISTORY:
            start = len(matches)
            end = min(start + rank_history.RECENT_GAMES, rank_history.FULL_HISTORY)
            try:
                page = (await self.request_json(
                    session,
                    "GET",
                    f"https://pd.{self.handler.shard}.a.pvp.net/mmr/v1/players/{puuid}/competitiveupdates?startIndex={start}&endIndex={end}&queue=competitive",
                    f"Older competitive updates request for {puuid}",
                    headers=self.modified_header,
                    retries=2,
                )).get("Matches") or []
            except (RuntimeError, aiohttp.ClientError, asyncio.TimeoutError) as exc:
                print(f"Older RR history unavailable: {exc}")
                updates["retry_at"] = time.monotonic() + 30
                return added
            seen = {match.get("MatchID") for match in matches}
            new = [match for match in page if match.get("MatchID") not in seen]
            matches.extend(new)
            if new:
                added = True
                history["recent"] = rank_history.recent({"Matches": matches})
            if len(new) < end - start:  # Riot has no more
                break
        updates["complete"] = True
        return added

    async def calc_stats(self, puuid, session):
        stats_list = []
        wl_list = []  # tracks wins and losses
        hs_list = []
        for match in self.match_stats[puuid]:
            for player in match["players"]:
                if player["subject"] == puuid:
                    stats_list.append({
                        "stats": player.get("stats"),
                        "team": player.get("teamId")
                    })

        for i, match in enumerate(self.match_stats[puuid]):
            for team in match["teams"]:
                if team["teamId"] == stats_list[i]["team"]:
                    wl_list.append(team.get("won"))

        for match in self.match_stats[puuid]:
            for round in match["roundResults"]:
                for player in round["playerStats"]:
                    if player["subject"] == puuid:
                        for round2 in player["damage"]:
                            hs_list.append({
                                "legshots": round2.get("legshots"),
                                "bodyshots": round2.get("bodyshots"),
                                "headshots": round2.get("headshots")
                            })

        team = []
        wins = []
        match_count_wl = 0
        for match in wl_list:
            match_count_wl += 1
        wl = f"{math.floor(sum(wl_list) / len(wl_list) * 100)}%"

        score = 0
        rounds_played = 0
        for match in stats_list:
            score += match["stats"]["score"]
            rounds_played += match["stats"]["roundsPlayed"]
        acs = score / rounds_played

        kills = 0
        deaths = 0
        match_count_kd = 0
        for match in stats_list:
            match_count_kd += 1
            kills += match["stats"]["kills"]
            deaths += match["stats"]["deaths"]
            if deaths == 0:
                deaths += 1
        kd = kills / deaths

        legshots = 0
        bodyshots = 0
        headshots = 0
        for round in hs_list:
            legshots += round["legshots"]
            bodyshots += round["bodyshots"]
            headshots += round["headshots"]
        try:
            hs = (headshots / (legshots + bodyshots + headshots)) * 100
        except ZeroDivisionError:
            hs = 0

        bor = self._team_for_puuid(puuid)

        if len(self.rating_changes[puuid]) < 5:
            for i in range(5 - len(self.rating_changes[puuid])):
                self.rating_changes[puuid].append(0)

        if self.mmr[puuid]["current_data"]["currenttierpatched"] == "Unrated":
            self.mmr[puuid]["current_data"]["currenttierpatched"] = "Unranked"

        # Level and card come from the newest ranked game, which is already here. The live
        # match can't be used for the level because players can hide it there.
        newest = self.match_stats[puuid][0]
        ntl = None
        for player in newest.get("players", []):
            if player["subject"] == puuid:
                self._save_identity(puuid, player.get("playerCard"), player.get("playerTitle"), current=False)
                ntl = {
                    "level": player.get("accountLevel"),
                }
                break

        if ntl is None:
            raise RuntimeError("Match details response did not include the requested player.")

        agent_name = self._agent_name_for_puuid(puuid)
        self.frontend_data[puuid] = {
            **self._name_fields_for_puuid(puuid, agent_name),
            "agent": agent_name,
            "level": ntl['level'],
            "matches": match_count_kd,
            "wl": str(wl),
            "acs": str(acs)[:5],
            "kd": str(kd)[:4],
            "hs": str(hs)[:4],
            "rank": self.mmr[puuid]["current_data"]["currenttierpatched"],
            "rr": self.mmr[puuid]["current_data"]["ranking_in_tier"],
            "peak_rank": self.mmr[puuid]["highest_rank"]["patched_tier"],
            "peak_act": self.mmr[puuid]["highest_rank"]["season"].upper(),
            "team": bor,
            "rating_change": self.rating_changes[puuid],
            "rank_history": self.rank_history.get(puuid, {}),
            **self.identities.get(puuid, {}),
            "puuid": puuid
        }

        print(
            f"{puuid} ({agent_name}) level is {ntl['level']} | W/L % in last {match_count_kd} matches: {wl} | ACS in the last {match_count_kd} matches: {str(acs)[:5]} | KD in last {match_count_kd} matches: {str(kd)[0:4]} | HS in last {match_count_kd} matches: hs is: {str(hs)[:4]}% | current rank is: {self.mmr[puuid]['current_data']['currenttierpatched']} | current rr is: {self.mmr[puuid]['current_data']['ranking_in_tier']} | rr changes in last 5 matches: {self.rating_changes[puuid][0]}, {self.rating_changes[puuid][1]}, {self.rating_changes[puuid][2]}, {self.rating_changes[puuid][3]}, {self.rating_changes[puuid][4]} | highest rank was: {self.mmr[puuid]['highest_rank']['patched_tier']} | peak act was: {self.mmr[puuid]['highest_rank']['season']}")

    async def load_more_matches(self):
        if not self.cmp or not getattr(self, "modified_header", None) or not self.handler.shard:
            return False

        session = SharedSession.get()
        for puuid in self.cmp:
            if puuid not in self.used_puuids or self.zero_check.get(puuid, 0) <= self.start:
                continue


            url = f"https://pd.{self.handler.shard}.a.pvp.net/match-history/v1/history/{puuid}?startIndex={self.start}&endIndex={self.end}&queue=competitive"
            try:
                self.riot_matches_new = await self.request_json(
                    session,
                    "GET",
                    url,
                    f"Load more match history request for {puuid}",
                    headers=self.modified_header,
                )
            except (RuntimeError, aiohttp.ClientError, asyncio.TimeoutError) as exc:
                print(exc)
                continue

            riot_match_ids_new = [match["MatchID"] for match in self.riot_matches_new["History"]]
            tasks = [self._match_details(session, match_id) for match_id in riot_match_ids_new]
            new_matches = [match for match in await asyncio.gather(*tasks) if match]
            if not new_matches:
                continue

            self.match_stats[puuid].extend(new_matches)

            await self.calc_stats(puuid, session)

            await self.assign_skins()
            self.apply_party_metadata()

            print("load more matches finished")

        self.start += 5
        self.end += 5

    async def deep_matches(self, puuid, lookups, limit=deep_insight.MATCH_LIMIT, on_progress=None):
        """Summaries of a player's newest ranked matches, for Deep Insight.

        Everything is asked for at once. If that goes over Riot's limit, request_json
        waits as long as Riot says and carries on. Reports are summarised as they arrive
        and not kept, because 50 of them would take hundreds of MB of memory.
        """
        shard, headers = self.handler.shard, dict(getattr(self, "modified_header", None) or {})
        if not shard or not headers:
            raise RuntimeError("Load into a match first.")
        session = SharedSession.get()
        match_ids = []
        while len(match_ids) < limit:
            start, end = len(match_ids), min(len(match_ids) + deep_insight.HISTORY_PAGE, limit)
            page = await self.request_json(
                session,
                "GET",
                f"https://pd.{shard}.a.pvp.net/match-history/v1/history/{puuid}?startIndex={start}&endIndex={end}&queue=competitive",
                f"Deep Insight match history for {puuid}",
                headers=headers,
            )
            new = [m["MatchID"] for m in page.get("History") or [] if m.get("MatchID") and m["MatchID"] not in match_ids]
            match_ids.extend(new)
            if not new or len(match_ids) >= (page.get("Total") or 0):
                break

        done = 0

        async def read(match_id):
            nonlocal done
            try:
                saved = self._match_downloads.get(match_id)     # the lobby already has the newest few
                match = await asyncio.shield(saved) if saved is not None else None
                if match is None:
                    match = await self.fetch(
                        session, f"https://pd.{shard}.a.pvp.net/match-details/v1/matches/{match_id}", headers=headers)
                return await asyncio.to_thread(deep_insight.read_match, match, puuid, lookups) if match else None
            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                print(f"Skipped match {match_id}: {exc!r}")     # one odd report must not cost the others
                return None
            finally:
                done += 1
                if on_progress:
                    on_progress(done, len(match_ids))

        if on_progress:
            on_progress(0, len(match_ids))
        summaries = await asyncio.gather(*(read(match_id) for match_id in match_ids))
        return [summary for summary in summaries if summary], len(match_ids)

    async def assign_skins(self, on_update=None):
        if not self.handler.in_match or not self.handler.match_id_header or not self.handler.region or not self.handler.shard:
            return False

        puuids = [puuid for puuid in self.cmp if puuid in self.frontend_data]
        if puuids:
            session = SharedSession.get()
            tasks = [
                self.skin_handler.assign_skins(
                    puuid,
                    self.handler.in_match,
                    self.handler.match_id_header,
                    self.handler.region,
                    self.handler.shard,
                    session
                )
                for puuid in puuids
            ]

            skin_results = await asyncio.gather(*tasks, return_exceptions=True)

            for puuid, skins in zip(puuids, skin_results):
                if isinstance(skins, Exception):
                    print(f"Loadout unavailable for {puuid}: {skins}")
                else:
                    self.frontend_data[puuid]["skins"] = skins

    async def _match_details(self, session, match_id, retries=3):
        """One download per match, however many players in the lobby were in it."""
        download = self._match_downloads.get(match_id)
        if download is None:
            url = f"https://pd.{self.handler.shard}.a.pvp.net/match-details/v1/matches/{match_id}"
            download = asyncio.ensure_future(self.fetch(session, url, headers=self.modified_header, retries=retries))
            self._match_downloads[match_id] = download
        match = None
        try:
            match = await asyncio.shield(download)
        finally:
            # Forget a failed download, so a refresh can try again.
            if match is None and download.done() and self._match_downloads.get(match_id) is download:
                del self._match_downloads[match_id]
        return match

    async def fetch(self, session, url, headers=None, retries=3):
        try:
            return await self.request_json(
                session,
                "GET",
                url,
                f"Match detail fetch for {url}",
                headers=headers,
                retries=retries,
            )
        except (RuntimeError, aiohttp.ClientError, asyncio.TimeoutError) as exc:
            print(exc)
            return None
