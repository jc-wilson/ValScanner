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
_NAMES = [
    ("Wilson", "EUW"), ("Moss", "0001"), ("echo", "fps"), ("Vex", "kj"),
    ("lune", "7777"), ("nova", "raze"), ("Sixteen Char Nam", "12345"), ("frost", "ice"),
    ("rain", "2003"), ("Kairo", "bang"),
]
_MODES = ["Competitive", "Unrated", "Swiftplay"]
_SERVERS = ["London", "Frankfurt", "Paris", "Stockholm"]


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
        if index in parties:
            group_index, label = parties[index]
            player.update({
                "party_id": f"demo-party-{group_index}",
                "party_group_index": group_index,
                "party_group_label": label,
                "is_partied": True,
            })
        frontend_data[puuid] = player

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
