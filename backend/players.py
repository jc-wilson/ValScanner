"""Turn raw player data (``ValoRank.frontend_data``) into rows for the UI.

Plain Python only, so it can be tested without Qt.
"""
from urllib.parse import quote

from backend import assets
from core.weapons import WEAPON_ORDER

RIOT_BUDDY = "Fist Bump Buddy"  # only given out by Riot staff
PARTY_COLOURS = ["#f7a15d", "#5dc2ff", "#7de38d", "#d58bff", "#ffe06b"]
_MISSING = ("", "N/A", "[]", "None")


def _text(value, default="N/A"):
    text = str(value if value is not None else "").strip()
    return default if text in _MISSING else text


def _number(value):
    try:
        return float(str(value).replace("%", "").strip())
    except (TypeError, ValueError):
        return None


def stat_band(category, value):
    """Same colour thresholds as the old UI: bad / ok / good / great, or ''."""
    number = _number(value)
    if number is None:
        return ""
    limits = {
        "wl": (47, 53, 60),
        "acs": (200, 225, 250),
        "kd": (0.9, 1.1, 1.25),
        "hs": (20, 30, 40),
    }.get(category)
    if not limits:
        return ""
    if number < limits[0]:
        return "bad"
    if number < limits[1]:
        return "ok"
    if number < limits[2]:
        return "good"
    return "great"


def peak_act_display(value):
    text = _text(value)
    return "N/A" if text.upper() == "UNRANKED" else text


def clipboard_name(player):
    game_name = str(player.get("game_name", "") or "").strip()
    tag = str(player.get("tag", "") or player.get("game_tag", "") or "").strip()
    if game_name and tag:
        return f"{game_name}#{tag}"
    return str(player.get("name", "") or player.get("display_name", "") or "Unknown").strip() or "Unknown"


def tracker_url(player):
    return "https://tracker.gg/valorant/profile/riot/" + quote(clipboard_name(player), safe="")


def vtl_url(player):
    return f"https://vtl.lol/id/{player.get('puuid')}"


def _first(value):
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _buddy_id(skin_entry):
    buddy = skin_entry[1] if isinstance(skin_entry, list) and len(skin_entry) > 1 else None
    if isinstance(buddy, dict):
        return buddy.get("CharmID", buddy.get("CharmLevelID", ""))
    return _first(buddy)


def player_skins(player):
    """Every weapon's equipped skin for the detail panel."""
    skins = player.get("skins") or {}
    rows = []
    for weapon in WEAPON_ORDER:
        entry = skins.get(weapon)
        skin_id = _first(entry)
        buddy_id = _buddy_id(entry)
        name = assets.clean_skin_name(assets.skin_name(skin_id)) if skin_id else ""
        rows.append({
            "weapon": weapon,
            "skinId": str(skin_id or ""),
            "name": name or (f"Standard {weapon}" if weapon != "Knife" else "Melee"),
            "image": assets.skin_icon(skin_id),
            "buddyImage": assets.buddy_icon(buddy_id),
        })
    return rows


def rare_buddies(player):
    """The Riot and Radiant gun buddies a player has equipped, each shown once."""
    found = {}
    for entry in (player.get("skins") or {}).values():
        buddy_id = _buddy_id(entry)
        name = assets.buddy_name(buddy_id)
        if name == RIOT_BUDDY or name.endswith("Radiant Buddy"):
            found.setdefault(name, {"name": "Riot gun buddy" if name == RIOT_BUDDY else name,
                                    "image": assets.buddy_icon(buddy_id)})
    # Riot first. Three at most, so the player's name keeps its space.
    return [found[name] for name in sorted(found, key=lambda name: name != RIOT_BUDDY)][:3]


def _rr_changes(values):
    changes = []
    for value in list(values or [])[:5]:
        number = _number(value)
        if number is None:
            continue
        changes.append(int(number))
    return changes


def build_row(player, self_puuid=None, flagged_players=None, player_icon_rules=None):
    """One player's display data. Keys are camelCase because QML reads them."""
    flagged_players = flagged_players or {}
    player_icon_rules = player_icon_rules or {}
    puuid = str(player.get("puuid") or "")
    agent = _text(player.get("agent"), "Unknown")
    rank = _text(player.get("rank"), "Unranked")
    peak_rank = _text(player.get("peak_rank"), "Unranked")
    peak_rank = "Unranked" if peak_rank.upper() == "UNRANKED" else peak_rank
    rr = _number(player.get("rr"))
    flag_entry = flagged_players.get(puuid)
    flag_reason = ""
    if isinstance(flag_entry, dict):
        flag_reason = str(flag_entry.get("reason", "") or "").strip() or "Flagged player"
    elif puuid in flagged_players:
        flag_reason = "Flagged player"
    icon_rule = player_icon_rules.get(puuid.strip().lower()) or {}
    party_index = player.get("party_group_index")
    skins = player.get("skins") or {}
    hs = _text(player.get("hs"))
    wl = _text(player.get("wl"))
    try:
        games = int(_number(player.get("matches")) or 0)
    except (TypeError, ValueError):
        games = 0

    return {
        "puuid": puuid,
        "team": str(player.get("team") or ""),
        "name": str(player.get("game_name") or player.get("name") or "Unknown"),
        "tag": str(player.get("tag") or ""),
        "clipboardName": clipboard_name(player),
        "nameHidden": player.get("name_source") == "agent_placeholder",
        "agent": agent,
        "agentIcon": assets.agent_icon(agent),
        "agentPortrait": assets.agent_portrait(agent),
        "level": _text(player.get("level"), ""),
        "card": assets.player_card(player.get("card")),
        "title": str(player.get("title_text") or "") or assets.player_title(player.get("title_id")),
        "isSelf": bool(self_puuid) and puuid == self_puuid,
        "rank": rank,
        "rankIcon": assets.rank_icon(rank),
        "rr": int(rr) if rr is not None else -1,
        "rrProgress": max(0.0, min(1.0, rr / 100.0)) if rr is not None and rank != "Radiant" else (1.0 if rank == "Radiant" else 0.0),
        "peakRank": peak_rank,
        "peakRankIcon": assets.rank_icon(peak_rank),
        "peakAct": peak_act_display(player.get("peak_act")),
        "games": games,
        "wl": wl.replace("%", "") if wl != "N/A" else wl,
        "wlBand": stat_band("wl", wl),
        "acs": _text(player.get("acs")),
        "acsBand": stat_band("acs", player.get("acs")),
        "kd": _text(player.get("kd")),
        "kdBand": stat_band("kd", player.get("kd")),
        "hs": hs,
        "hsBand": stat_band("hs", hs),
        "rrChanges": _rr_changes(player.get("rating_change")),
        "partyIndex": int(party_index) if isinstance(party_index, int) else -1,
        "partyLabel": str(player.get("party_group_label") or ""),
        "partyColour": PARTY_COLOURS[party_index % len(PARTY_COLOURS)] if isinstance(party_index, int) else "",
        "flagged": bool(flag_reason),
        "flagReason": flag_reason,
        "coPlayCount": int(player.get("co_play_count") or 0),
        "rareBuddies": rare_buddies(player),
        "remoteIcon": str(icon_rule.get("icon") or ""),
        "remoteIconTooltip": str(icon_rule.get("tooltip") or ""),
        "vandalImage": assets.skin_icon(_first(skins.get("Vandal"))),
        "phantomImage": assets.skin_icon(_first(skins.get("Phantom"))),
        "hasLoadout": bool(skins),
        "trackerUrl": tracker_url(player),
        "vtlUrl": vtl_url(player),
    }


def split_teams(frontend_data, self_puuid=None, game_mode=""):
    """Return (ally_players, enemy_players, ally_title, enemy_title).

    The side containing you is "Your team". If you are not in the list (lobby
    view, or nothing loaded) Red is shown first, like the old UI.
    Deathmatch alternates players between the two columns.
    """
    players = list(frontend_data.values()) if isinstance(frontend_data, dict) else list(frontend_data or [])
    if str(game_mode) == "Deathmatch":
        return players[0::2], players[1::2], "Players", "Players"

    red = [p for p in players if p.get("team") == "Red"]
    blue = [p for p in players if p.get("team") == "Blue"]
    self_team = next((p.get("team") for p in players if self_puuid and p.get("puuid") == self_puuid), None)
    if self_team == "Blue":
        return blue, red, "Your team", "Enemy team"
    if self_team == "Red":
        return red, blue, "Your team", "Enemy team"
    return red, blue, "Team 1", "Team 2"


# Riot's Red team attacks first and Blue defends first. (The old UI had these swapped.)
STARTING_SIDES = {"Red": "Attack", "Blue": "Defense"}


def starting_side(players, game_mode=""):
    """'Defense' / 'Attack' for a team list, or '' when it doesn't apply."""
    if str(game_mode) == "Deathmatch" or not players:
        return ""
    return STARTING_SIDES.get(str(players[0].get("team") or ""), "")
