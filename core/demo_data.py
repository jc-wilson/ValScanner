"""Mock match data for demo mode.

Demo mode (``--demo``) never touches Riot Client or Valorant. It fills the
Live Match view with a fake 5v5 lobby built from the local metadata JSONs,
so agent, rank and skin images are real.

If ``dev/demo_match.json`` exists (written by running the app with
``--capture`` during a real match), that snapshot is used instead.
"""
import json
import os
import random

from core.app_state import get_external_path
from core.rank_history import IMMORTAL_1, IMMORTAL_POINTS, IRON_1, RANK_NAMES, points
from core.weapons import WEAPON_ORDER

DEMO_SNAPSHOT_RELATIVE_PATH = os.path.join("dev", "demo_match.json")
DEMO_SELF_PUUID = "demo-0000-self"

_FALLBACK_AGENTS = [
    "Jett", "Raze", "Reyna", "Omen", "Sova", "Killjoy", "Cypher",
    "Sage", "Fade", "Breach", "Viper", "Clove", "Chamber", "Skye",
]
_RANKS = [
    "Iron 3", "Bronze 2", "Silver 1", "Silver 3", "Gold 1", "Gold 3",
    "Platinum 2", "Diamond 1", "Diamond 3", "Ascendant 1", "Ascendant 3",
    "Immortal 1", "Immortal 2", "Immortal 3", "Radiant",
]
_PEAK_ACTS = ["E9A3", "E9A1", "E8A3", "V25A6", "V26A1", "V26A2"]
_ACTS = ["E8A3", "E9A1", "E9A2", "E9A3"] + [f"V{year}A{act}" for year in (25, 26) for act in range(1, 7)]
_NAMES = [
    ("Wilson", "EUW"), ("Moss", "0001"), ("echo", "fps"), ("Vex", "kj"),
    ("lune", "7777"), ("nova", "raze"), ("Sixteen Char Nam", "12345"), ("frost", "ice"),
    ("rain", "2003"), ("Kairo", "bang"),
]
_MODES = ["Competitive", "Unrated", "Swiftplay"]
_SERVERS = ["London", "Frankfurt", "Paris", "Stockholm"]


# Weapon -> level UUID of its default skin, for the ones worth showing in a demo.
_DEFAULT_SKINS = {
    "Vandal": "1ab72e66-4da3-33a0-164f-908113e075a4", "Phantom": "871e73ed-452d-eb5a-3d6b-1d87060f35ce",
    "Bucky": "2f5078c7-4381-492d-cc00-9f96966ba1ec", "Judge": "6942d8d1-4370-a144-2140-22a6d2be2697",
    "Ares": "0f5f60f4-4c94-e4b2-ceab-e2b4e8b41784", "Odin": "d91fb318-4e40-b4c9-8c0b-bb9da28bac55",
    "Stinger": "471fc2a5-47a7-5b12-2895-0899117d2f57", "Ghost": "0a7e786c-444e-6a80-8bda-e2b714d68332",
    "Marshal": "f0389390-49eb-a43e-27fa-fc9f9f8aa9de", "Knife": "854938f3-4532-b300-d9a2-379d987d7469",
}
# Player number -> gun buddies to show off: Riot's, and two of the Radiant ones.
_RARE_BUDDIES = {
    1: ["a57aa3d0-4ad0-b06a-6c54-338cb3ea6b41"],
    3: ["bbabcd6f-4baf-62d2-2bec-8a88a3857199"],
    7: ["a57aa3d0-4ad0-b06a-6c54-338cb3ea6b41", "02e5e8dc-43d9-b9e2-42e3-cbba78b2f16b"],
}
_CARDS = [
    "30b64514-440d-1261-f863-6bbb180263f9", "cb8ccea5-4f40-625f-e237-d3b1415e99d7", "d3018fbe-45cd-786a-dd6c-bcaf429f7096",
    "a0ba816f-40d1-2108-b865-44b3b319a46c", "9fb348bc-41a0-91ad-8a3e-818035c4e561", "bb6ae873-43ec-efb4-3ea6-93ac00a82d4e",
    "eb45caa2-4360-6976-21c5-87826edd4cbf", "aca81da3-437e-d9a0-7b6d-b89c0f936daf", "6bfb3fca-49dc-e129-d85e-10a162dd4d3f",
    "165ddc6e-4a04-b7f9-5c73-04a0ad9d9974",
]
_TITLES = ["Foxy", "Demo Title", "", "Demo Title", "Foxy", "", "Demo Title", "Foxy", "", "Demo Title"]


def _load_json(relative_path):
    try:
        with open(get_external_path(relative_path), "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def _playable_agents():
    payload = _load_json(os.path.join("core", "agent_uuids.json")) or {}
    names = [
        agent.get("displayName")
        for agent in payload.get("data", [])
        if agent.get("isPlayableCharacter") and agent.get("displayName")
    ]
    return sorted(set(names)) or list(_FALLBACK_AGENTS)


def _skins_by_weapon():
    """Map weapon name -> list of skin level UUIDs, from the local skin dump."""
    payload = _load_json(os.path.join("core", "skin_uuids.json")) or {}
    by_weapon = {name: [] for name in WEAPON_ORDER}
    for skin in payload.get("data", []):
        display_name = str(skin.get("displayName") or "")
        levels = skin.get("levels") or []
        if not levels or not levels[0].get("uuid"):
            continue
        if "/Melee/" in str(skin.get("assetPath") or "") and skin.get("displayIcon"):
            by_weapon["Knife"].append(levels[0]["uuid"])
            continue
        for weapon in WEAPON_ORDER:
            if weapon != "Knife" and display_name.endswith(f" {weapon}"):
                by_weapon[weapon].append(levels[0]["uuid"])
                break
    return by_weapon


def _random_loadout(rng, skins_by_weapon):
    loadout = {}
    for weapon in WEAPON_ORDER:
        options = skins_by_weapon.get(weapon) or []
        loadout[weapon] = [rng.choice(options) if options else None, None]
    # Plenty of people run default skins. Its own generator, so a seeded lobby stays the same.
    defaults = random.Random(repr(loadout))
    for weapon, level in _DEFAULT_SKINS.items():
        if defaults.random() < 0.3:
            loadout[weapon][0] = level
    return loadout


def _random_stats(rng):
    games = rng.choice([0, 3, 5, 5, 5])
    if games == 0:
        return {"matches": 0, "wl": "N/A", "acs": "N/A", "kd": "N/A", "hs": "N/A"}
    return {
        "matches": games,
        "wl": f"{rng.choice([20, 40, 50, 60, 80, 100])}%",
        "acs": f"{rng.uniform(150, 290):.1f}",
        "kd": f"{rng.uniform(0.7, 1.6):.2f}",
        "hs": f"{rng.uniform(14, 42):.1f}",
    }


def _random_rank_history(rng, player):
    """A believable climb that ends on the player's current rank."""
    if player["matches"] == 0:
        return {}
    tier = RANK_NAMES.index(player["rank"]) + IRON_1
    now = points(tier, player["rr"])
    maps = [m["mapUrl"] for m in (_load_json(os.path.join("core", "map_uuids.json")) or {}).get("data", [])
            if m.get("mapUrl") and m.get("listViewIcon")] or [""]
    changes = player["rating_change"] + [rng.choice([-1, 1, 1]) * rng.randint(9, 26) for _ in range(15)]
    recent, value, day = [], now, 24 * 60 * 60 * 1000
    for index, earned in enumerate(changes):
        shown = max(0, value)
        above = shown >= IMMORTAL_POINTS
        recent.append({
            "tier": max(tier, IMMORTAL_1) if above else shown // 100 + IRON_1,
            "rr": shown - IMMORTAL_POINTS if above else shown % 100,
            "earned": earned,
            "map": rng.choice(maps),
            "time": 1797800000000 - index * day // 2,
        })
        value -= earned
    # Games that only load once the player's page is opened, like the real thing.
    more, older = random.Random(repr(recent)), []
    for index in range(len(recent), more.choice([20, 34, 60, 60])):
        earned = more.choice([-1, 1, 1, -1, 1]) * more.randint(9, 26)
        shown = max(0, value)
        above = shown >= IMMORTAL_POINTS
        older.append({"tier": IMMORTAL_1 if above else shown // 100 + IRON_1,
                      "rr": shown - IMMORTAL_POINTS if above else shown % 100, "earned": earned,
                      "map": more.choice(maps), "time": 1797800000000 - index * day // 2})
        value -= earned
    career, act_tier = [], tier
    peak = RANK_NAMES.index(player["peak_rank"]) + IRON_1
    for index in range(rng.randint(5, 14)):
        games = rng.randint(12, 160)
        career.append({"act": _ACTS[-1 - index], "tier": act_tier, "rr": rng.randint(0, 99),
                       "games": games, "wins": round(games * rng.uniform(0.44, 0.58))})
        act_tier = max(IRON_1, min(peak, act_tier + rng.choice([-3, -2, -1, -1, 0, 1, 1])))
    career[0]["rr"] = min(99, player["rr"])
    return {"career": career[::-1], "recent": recent[::-1], "older": older[::-1]}


def build_demo_match(seed=None):
    """Return ``(frontend_data, gs, self_puuid)`` for a fake live match."""
    rng = random.Random(seed)
    agents = rng.sample(_playable_agents(), 10)
    skins_by_weapon = _skins_by_weapon()

    # Two parties: you + one teammate, and a three-stack on the enemy side.
    parties = {0: (0, "Party 1"), 1: (0, "Party 1"), 5: (1, "Party 2"), 6: (1, "Party 2"), 8: (1, "Party 2")}

    frontend_data = {}
    for index in range(10):
        puuid = DEMO_SELF_PUUID if index == 0 else f"demo-{index:04d}-player"
        game_name, tag = _NAMES[index]
        rank = rng.choice(_RANKS)
        player = {
            "name": game_name,
            "game_name": game_name,
            "tag": tag,
            "name_source": "name_service",
            "xmpp_name_resolved": True,
            "agent": agents[index],
            "level": rng.randint(20, 480),
            "card": _CARDS[index],
            "title_text": _TITLES[index],
            **_random_stats(rng),
            "rank": rank,
            "rr": rng.randint(0, 99) if rank != "Radiant" else rng.randint(450, 900),
            "peak_rank": rng.choice(_RANKS[_RANKS.index(rank):]),
            "peak_act": rng.choice(_PEAK_ACTS),
            "team": "Red" if index < 5 else "Blue",
            "rating_change": [rng.choice([-1, 1]) * rng.randint(8, 26) for _ in range(5)],
            "skins": _random_loadout(rng, skins_by_weapon),
            "puuid": puuid,
            "co_play_count": rng.choice([0, 0, 0, 2]),
        }
        for weapon, buddy in zip(("Vandal", "Phantom"), _RARE_BUDDIES.get(index, [])):
            player["skins"][weapon][1] = buddy
        if index in parties:
            group_index, label = parties[index]
            player.update({
                "party_id": f"demo-party-{group_index}",
                "party_group_index": group_index,
                "party_group_label": label,
                "is_partied": True,
            })
        frontend_data[puuid] = player

        player["rank_history"] = _random_rank_history(random.Random(f"{seed}-{index}"), player)

    gs = [rng.choice(_MODES), rng.choice(_SERVERS)]
    return frontend_data, gs, DEMO_SELF_PUUID


def load_demo_match(seed=None):
    """Use a captured snapshot if one exists, otherwise generate a match."""
    snapshot = _load_json(DEMO_SNAPSHOT_RELATIVE_PATH)
    if isinstance(snapshot, dict) and isinstance(snapshot.get("frontend_data"), dict):
        return (
            snapshot["frontend_data"],
            list(snapshot.get("gs") or ["Unknown", "Unknown"]),
            snapshot.get("self_puuid"),
        )
    return build_demo_match(seed)


def save_demo_snapshot(frontend_data, gs, self_puuid):
    """Write the current live match to dev/demo_match.json for later demos."""
    if not frontend_data:
        return None
    path = get_external_path(DEMO_SNAPSHOT_RELATIVE_PATH)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(
            {"frontend_data": frontend_data, "gs": list(gs or []), "self_puuid": self_puuid},
            handle,
            indent=2,
            default=str,
        )
    return path


def build_demo_inventory(seed=None):
    """Return ``(current_loadout, owned_items)`` shaped like OwnedSkins results."""
    rng = random.Random(seed)
    payload = _load_json(os.path.join("core", "skin_uuids.json")) or {}
    by_weapon = {name: [] for name in WEAPON_ORDER}
    for skin in payload.get("data", []):
        display_name = str(skin.get("displayName") or "")
        if not skin.get("levels") or not skin.get("chromas"):
            continue
        for weapon in WEAPON_ORDER:
            if weapon != "Knife" and display_name.endswith(f" {weapon}"):
                by_weapon[weapon].append(skin)
                break

    owned = {"Skins": {name: [] for name in WEAPON_ORDER}, "Variants": {name: [] for name in WEAPON_ORDER}, "Buddies": []}
    current = {"Skins": {name: None for name in WEAPON_ORDER}, "Buddies": {name: None for name in WEAPON_ORDER}}
    for weapon, skins in by_weapon.items():
        picks = rng.sample(skins, min(6, len(skins))) if skins else []
        for skin in picks:
            owned["Skins"][weapon].append(skin["levels"][0]["uuid"])
            owned["Variants"][weapon].extend(chroma["uuid"] for chroma in skin["chromas"][1:])
        if picks:
            current["Skins"][weapon] = picks[0]["chromas"][0]["uuid"]
    return current, owned


def build_demo_friends():
    names = ["Moss#0001", "echo#fps", "lune#7777", "Vex#kj", "nova#raze", "frost#ice"]
    return [
        {"display_name": name, "game_name": name.split("#")[0], "game_tag": name.split("#")[1], "puuid": f"demo-friend-{i}", "pid": ""}
        for i, name in enumerate(names)
    ]
