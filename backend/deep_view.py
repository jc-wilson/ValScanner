"""Turn Deep Insight match summaries into what the page shows. No Qt needed.

``build`` returns the summary line, up to three tips, the account check and one entry per
dashboard card. Each card has ``blocks``: the detail shown when it is clicked.
"""
from collections import Counter, defaultdict
from datetime import datetime
import math

from backend import assets
from backend.players import build_row, stat_band
from core import account_check, minimap
from core.deep_insight import RANGES, SHOTGUNS, compare, rate, spot_keys, total
from core.rank_history import IRON_1, tier_name

FEW_GAMES = 5               # agents and maps with fewer games are greyed out
MIN_GAMES = 8               # below this there isn't enough to call anything a habit
MAX_TIPS = 3
CLEAR_Z, SURE_Z = 2.0, 3.0  # how far from normal counts, and counts as clear
MIN_CHANGE = 0.2
# Map tips need this many games there, with the habit showing in at least three of them.
MAP_GAMES, MAP_HABIT_GAMES = 4, 3
SITE_SHARE, SITE_ROUNDS = 0.7, 15
SPOT_FIGHTS, SPOT_LIFT = 5, 2.0
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
ATTACK, DEFEND, ALWAYS = "When you attack", "When you defend", "Any round"

# Rules for a tip, from "Deep analysis: tips on how to beat a player": you can act on it, alone,
# before the round starts, and it names a place, time, range or gun. Each one here was also
# tested on 107 real players: tips made from older games had to hold in their newest five.
#
# Tested and left out, because they didn't hold: swinging after they get a kill, expecting them
# back in the same spot, where they play after a plant, and who wins at which range.
#
# key, topic (only the clearest tip of a topic is shown), when, counts to compare, evidence,
# then (title, advice) above and below normal. None means there's nothing to do about it.
RULES = (
    ("push", "their defence", ATTACK, "pushes", "rounds_def", "Pushes up early in {own} of defence rounds. Normal is {normal}.",
     ("Hold for a push in the first 20 seconds", "Aim at the way they'd come from and let them walk into you."),
     ("Take space in the first 20 seconds", "They stay back, so you can move up without meeting them.")),
    ("early_def", "their defence", ATTACK, "early_def", "rounds_def", "Fights in the first 20 seconds of {own} of defence rounds. Normal is {normal}.",
     ("Expect a fight in the first 20 seconds", "Have your gun up from the start. Don't run in with your knife out."),
     ("Move up in the first 20 seconds", "They wait on site. Slow down once you get close to it.")),
    ("opening_def", "their defence", ATTACK, "first_fights_def", "rounds_def", "Takes the first fight in {own} of defence rounds. Normal is {normal}.",
     ("Don't be the first to peek", "They look for the first fight. Hold still and make them come to you."),
     None),
    ("solo_def", "their company", ATTACK, "alone_def", "placed_def", "Over 25 m from teammates in {own} of defence rounds. Normal is {normal}.",
     ("Take the fight, they'll be alone", "You can stay in the open after killing them. Nobody is close enough to trade."),
     ("Expect a second player within 25 m", "Get back behind cover as soon as you kill them.")),
    ("early_atk", "their attack", DEFEND, "early_atk", "rounds_atk", "Fights in the first 20 seconds of {own} of attack rounds. Normal is {normal}.",
     ("Be in position before 20 seconds", "They go in fast. Set up straight away and skip the early peek."),
     ("Stay on your site past 20 seconds", "They come late, so don't rotate just because it's quiet.")),
    ("entry", "their attack", DEFEND, "first_fights_atk", "rounds_atk", "Takes the first fight in {own} of attack rounds. Normal is {normal}.",
     ("Aim at the entrance, they come in first", "Hold an angle they have to walk into, not one they expect."),
     ("Stay hidden after the first enemy", "They follow behind. Don't show yourself until they're in too.")),
    ("lurk", "their flank", DEFEND, "alone_atk", "placed_atk", "Over 25 m from teammates in {own} of attack rounds. Normal is {normal}.",
     ("Watch your flank", "They go off on their own. Look behind you before you rotate."),
     ("Expect them with their team", "Fall back after one kill. The next enemy is right behind.")),
    ("flank", "their flank", DEFEND, "kills_alone_atk", "kills_placed_atk", "{own} of their attack kills come over 25 m from teammates. Normal is {normal}.",
     ("Watch your flank", "Their kills come from where their team isn't. Look behind you before you rotate."),
     None),
    ("operator", "their gun", ALWAYS, "full_buys_operator", "full_buys", "Has an Operator on {own} of full buys. Normal is {normal}.",
     ("Don't dry peek long angles on full buys", "Use smoke, a flash or a close route instead."),
     None),
    ("shotguns", "their gun", ALWAYS, "shotgun_rounds", "rounds", "Has a Judge or Bucky in {own} of rounds. Normal is {normal}.",
     ("Stay over 10 m away and check corners", "They like shotguns. Fight them across open ground."),
     None),
    ("phantom", "their range", ALWAYS, "full_buys_phantom", "full_buys_rifle", "Picks the Phantom in {own} of rifle rounds. Normal is {normal}.",
     ("Fight from over 20 m with a Vandal", "At that range, one Phantom headshot won't kill you through full shields. Yours will."),
     None),
    ("long", "their range", ALWAYS, "fights_Long", "fights", "{own} of their fights are over 30 m. Normal is {normal}.",
     ("Get within 15 m", "They like long fights. Use corners and smokes so they can't see you from far away."),
     ("Fight from over 30 m", "They avoid long fights, so hold the longest angle you can.")),
    ("close", "their range", ALWAYS, "fights_Close", "fights", "{own} of their fights are within 15 m. Normal is {normal}.",
     ("Fight from over 15 m", "They like it close. Hold angles where they have to cross open ground."),
     ("Get within 15 m", "They avoid close fights. Use corners and smokes to get near.")),
)

# Worth knowing, but nothing you can do about it alone before the round.
HABITS = (
    ("Clutches", "clutches_won", "clutches", "Wins {own} of rounds when last alive. Normal is {normal}."),
    ("Big rounds", "multi_kills", "rounds", "Gets 3 or more kills in {own} of rounds. Normal is {normal}."),
    ("Survival", "survived", "rounds", "Still alive at the end of {own} of rounds. Normal is {normal}."),
    ("First deaths", "first_deaths", "rounds", "First to die in {own} of rounds. Normal is {normal}."),
    ("Trades", "deaths_traded", "round_deaths", "{own} of their deaths get traded. Normal is {normal}."),
)


def percent(value, digits=0):
    return "N/A" if value is None else f"{value * 100:.{digits}f}%"


def _share(value):
    """Small shares need a decimal, or 2% and 2% look the same."""
    return percent(value, 1 if value is not None and 0 < value < 0.1 else 0)


def _plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def _add_combined(counts):
    counts["fights"] = sum(counts[f"fights_{name}"] for name, _ in RANGES)
    counts["shotgun_rounds"] = sum(counts[f"rounds_with_{gun}"] for gun in SHOTGUNS)
    return counts


def _totals(matches):
    return _add_combined(total(matches)), _add_combined(total(matches, "others"))


# --- how to beat them ----------------------------------------------------------------

def _stands_out(result):
    return result is not None and abs(result[2]) >= CLEAR_Z and abs(result[0] - result[1]) >= result[1] * MIN_CHANGE


def find_tips(matches, current_map=""):
    """Every tip that applies, clearest first, with one per topic. The page shows the first three."""
    if len(matches) < MIN_GAMES:
        return []
    mine, others = _totals(matches)
    found = map_tips(matches, current_map)
    for key, topic, when, part, whole, evidence, high, low in RULES:
        result = compare(mine, others, part, whole)
        words = None if result is None else high if result[2] > 0 else low
        if words is None or not _stands_out(result):
            continue
        own, normal, z, _ = result
        found.append({"key": key, "topic": topic, "when": when, "title": words[0], "advice": words[1],
                      "evidence": evidence.format(own=_share(own), normal=_share(normal)), "weight": abs(z), "sure": abs(z) >= SURE_Z})
    found.sort(key=lambda item: -item["weight"])
    topics, tips = set(), []
    for item in found:
        if item["topic"] not in topics:
            topics.add(item["topic"])
            tips.append(item)
    return tips


def other_habits(matches):
    if len(matches) < MIN_GAMES:
        return []
    mine, others = _totals(matches)
    found = []
    for title, part, whole, text in HABITS:
        result = compare(mine, others, part, whole)
        if _stands_out(result):
            found.append({"title": title, "text": text.format(own=_share(result[0]), normal=_share(result[1]))})
    return found


def map_tips(matches, current_map):
    """Tips about places, for the map being played right now."""
    games = [m for m in matches if current_map and m["map"] == current_map]
    if len(games) < MAP_GAMES:
        return []
    tips = []
    for side, when, topic, title, advice in (
            ("def", ATTACK, "their defence", "Aim at {spot} for the first 20 seconds", "They like to fight there early when they defend."),
            ("atk", DEFEND, "their attack", "Hold {spot} for the first 20 seconds", "They like to come through there early when they attack.")):
        spot = _favourite_spot(games, side)
        if spot:
            name, count, whole, normal, z = spot
            tips.append({"key": f"spot_{side}", "topic": topic, "when": when, "title": title.format(spot=name), "advice": advice,
                         "evidence": f"{count} of their {whole} early fights on {current_map} are there. Normal is {_share(normal)}.",
                         "weight": z, "sure": True})
    for side, when, title, advice, doing in (
            ("def", ATTACK, "Expect them on {site}", "Clear {site} carefully, or go somewhere else to avoid them.", "defence"),
            ("atk", DEFEND, "Start on {site}", "They nearly always attack it. Start somewhere else to avoid them.", "attack")):
        site = _favourite_site(games, side)
        if site:
            name, count, whole, z = site
            tips.append({"key": f"site_{side}", "topic": f"site_{side}", "when": when, "title": title.format(site=name), "advice": advice.format(site=name),
                         "evidence": f"Near {name} at the first kill in {count} of {whole} {doing} rounds on {current_map}.", "weight": z, "sure": False})
    return tips


def _favourite_spot(games, side):
    """Where they fight early far more than others do: (place, count, all their early fights, normal share, z)."""
    mine, others, seen_in = Counter(), Counter(), Counter()
    for game in games:
        spots = Counter(key for event in game["events"] for key in spot_keys(event) if key[:2] == ("early", side))
        mine.update(spots)
        seen_in.update(spots.keys())
        others.update({key: count for key, count in game["others_spots"].items() if key[:2] == ("early", side)})
    whole, others_whole = mine["early", side, ""], others["early", side, ""]
    best = None
    for (_, _, place), count in mine.items():
        key = ("early", side, place)
        if not place or count < SPOT_FIGHTS or seen_in[key] < MAP_HABIT_GAMES or not others_whole:
            continue
        own, normal = count / whole, others[key] / others_whole
        spread = min(max(normal, 0.02), 0.98)
        z = (own - normal) / math.sqrt(spread * (1 - spread) / whole)
        if own >= normal * SPOT_LIFT and z >= SURE_Z and (best is None or z > best[4]):
            best = (place, count, whole, normal, z)
    return best


def _favourite_site(games, side):
    mine, others = total(games), total(games, "others")
    whole = mine[f"seen_{side}"]
    if whole < SITE_ROUNDS:
        return None
    site = max("ABC", key=lambda name: mine[f"seen_{side}_{name}"])
    part = f"seen_{side}_{site}"
    shown_in = sum(game["mine"][part] * 2 > game["mine"][f"seen_{side}"] for game in games)
    result = compare(mine, others, part, f"seen_{side}")
    if mine[part] / whole < SITE_SHARE or shown_in < MAP_HABIT_GAMES or result is None or result[2] < CLEAR_Z:
        return None
    return site, mine[part], whole, result[2]


# --- is it really them? ------------------------------------------------------------------

def account(matches, player):
    """Smurf and someone-else chances, ready to show."""
    def entry(title, result, needed):
        if result is None:
            return {"title": title, "value": "?", "band": "", "note": f"Needs {needed} ranked games", "signals": []}
        chance = result["chance"]
        games = result.get("games")
        return {
            "title": title, "value": percent(chance), "band": "bad" if chance >= 0.6 else "ok" if chance >= 0.3 else "",
            "note": ("Likely" if chance >= 0.6 else "Possible" if chance >= 0.3 else "Unlikely")
            + (f", from their last {games} games" if games and chance >= 0.3 else ""),
            "signals": result["signals"],
        }
    history = (player or {}).get("rank_history") or {}
    return [entry("Smurf", account_check.smurf(matches, history), account_check.MIN_GAMES),
            entry("Someone else playing", account_check.someone_else(matches), account_check.MIN_COMPARE)]


# --- blocks ------------------------------------------------------------------------------

def _stat(label, value, band="", note=""):
    return {"label": label, "value": value, "band": band, "note": note}


def _comparison(mine, others, label, part, whole):
    result = compare(mine, others, part, whole)
    if result is None:
        return None
    own, normal, _, n = result
    top = max(own, normal, 0.01)
    # The bar's full width is the next round number up, so 5% and 7% can still be told apart.
    scale = next(step for step in (0.1, 0.25, 0.5, 1.0) if top <= step)
    return {"label": label, "own": _share(own), "normal": _share(normal),
            "ownBar": own / scale, "normalBar": normal / scale, "sample": n}


def _compare_block(title, mine, others, rows, width=1):
    built = [_comparison(mine, others, *row) for row in rows]
    return {"kind": "compare", "title": title, "rows": [row for row in built if row], "width": width}


def _bars_block(title, counter, whole=None, limit=8):
    whole = whole or sum(counter.values())
    rows = counter.most_common(limit)
    top = rows[0][1] if rows else 1
    return {"kind": "bars", "title": title, "width": 1, "rows": [
        {"label": name, "value": percent(count / whole), "bar": count / top} for name, count in rows if count]}


def _columns_block(title, labels, values, note="", every=1):
    top = max(values) or 1
    return {"kind": "columns", "title": title, "note": note, "width": 1, "rows": [
        {"label": label if index % every == 0 else "", "bar": value / top, "tip": f"{label}: {_plural(value, 'game')}"}
        for index, (label, value) in enumerate(zip(labels, values))]}


def _record(matches):
    mine = total(matches)
    results = Counter(m["result"] for m in matches)
    return {
        "games": len(matches), "wins": results["win"], "losses": results["loss"], "draws": results["draw"],
        "win": results["win"] / len(matches),
        "kd": mine["kills"] / max(1, mine["deaths"]),
        "acs": mine["score"] / max(1, mine["rounds"]),
        "adr": mine["damage"] / max(1, mine["rounds"]),
    }


def _grouped(matches, key):
    groups = defaultdict(list)
    for match in matches:
        if match[key]:
            groups[match[key]].append(match)
    return sorted(((name, _record(games), games) for name, games in groups.items()), key=lambda g: (-g[1]["games"], g[0]))


def _cell(text, band=""):
    return {"text": text, "band": band}


def _record_cells(record):
    return [
        _cell(str(record["games"])),
        _cell(percent(record["win"]), stat_band("wl", record["win"] * 100)),
        _cell(f"{record['kd']:.2f}", stat_band("kd", record["kd"])),
        _cell(f"{record['acs']:.0f}", stat_band("acs", record["acs"])),
        _cell(f"{record['adr']:.0f}"),
    ]


def _table(title, columns, rows, width=2):
    return {"kind": "table", "title": title, "columns": columns, "rows": rows, "width": width}


# --- cards ----------------------------------------------------------------------------------

def _performance(matches, mine, others):
    record = _record(matches)
    hs = rate(mine, "heads", "hits")
    games = len(matches)
    normal = lambda part, whole, form: form.format(rate(others, part, whole) or 0)
    recent = []
    for match in matches:
        one = match["mine"]
        rounds = max(1, one["rounds"])
        played = datetime.fromtimestamp(match["time"]).strftime("%d %b").lstrip("0") if match["time"] else ""
        recent.append({"icon": assets.agent_icon(match["agent"]), "label": match["map"] or "Unknown map", "note": played, "faded": False, "cells": [
            _cell(f"{match['score'][0]}-{match['score'][1]}", {"win": "good", "loss": "bad"}.get(match["result"], "")),
            _cell(f"{one['kills']} / {one['deaths']} / {one['assists']}"),
            _cell(f"{one['kills'] / max(1, one['deaths']):.2f}", stat_band("kd", one["kills"] / max(1, one["deaths"]))),
            _cell(f"{one['score'] / rounds:.0f}", stat_band("acs", one["score"] / rounds)),
            _cell(f"{one['damage'] / rounds:.0f}"),
        ]})
    return {
        "key": "performance", "title": "Performance", "icon": "star",
        "headline": _stat("K/D", f"{record['kd']:.2f}", stat_band("kd", record["kd"])),
        "lines": [
            _stat("ADR", f"{record['adr']:.0f}"),
            _stat("ACS", f"{record['acs']:.0f}", stat_band("acs", record["acs"])),
            _stat("Headshots", percent(hs), stat_band("hs", (hs or 0) * 100)),
            _stat("Won", percent(record["win"]), stat_band("wl", record["win"] * 100)),
        ],
        "stats": [
            _stat("K/D", f"{record['kd']:.2f}", stat_band("kd", record["kd"]), normal("kills", "deaths", "Normal {:.2f}")),
            _stat("ACS", f"{record['acs']:.0f}", stat_band("acs", record["acs"]), normal("score", "rounds", "Normal {:.0f}")),
            _stat("ADR", f"{record['adr']:.0f}", "", normal("damage", "rounds", "Normal {:.0f}")),
            _stat("Headshots", percent(hs), stat_band("hs", (hs or 0) * 100), normal("heads", "hits", "Normal {:.0%}")),
            _stat("KAST", percent(rate(mine, "kast", "rounds")), "", normal("kast", "rounds", "Normal {:.0%}")),
            _stat("Won", percent(record["win"]), stat_band("wl", record["win"] * 100), f"{record['wins']} of {games}"),
            _stat("Kills per game", f"{mine['kills'] / games:.1f}"),
            _stat("Deaths per game", f"{mine['deaths'] / games:.1f}"),
        ],
        "blocks": [_table("Every game", ["Score", "K / D / A", "K/D", "ACS", "ADR"], recent, 3)],
    }


def _agents(matches, current_agent):
    groups = _grouped(matches, "agent")
    if not groups:
        return None
    rows = [{"icon": assets.agent_icon(name), "label": name, "note": "Playing now" if name == current_agent else assets.agent_role(name),
             "faded": record["games"] < FEW_GAMES, "cells": _record_cells(record)} for name, record, _ in groups]
    roles = Counter()
    for name, record, _ in groups:
        roles[assets.agent_role(name) or "Other"] += record["games"]
    now = next((record for name, record, _ in groups if name == current_agent), None)
    card = {
        "key": "agents", "title": "Agents", "icon": "users", "image": assets.agent_icon(groups[0][0]),
        "headline": _stat("Most played", groups[0][0]),
        "lines": [_stat(name, _plural(record["games"], "game"), "", f"{record['kd']:.2f} K/D") for name, record, _ in groups[:4]],
        "stats": [],
        "blocks": [_table("Agents", ["Games", "Won", "K/D", "ACS", "ADR"], rows), _bars_block("Roles", roles)],
    }
    if current_agent:
        card["stats"] = [
            _stat("Playing now", current_agent),
            _stat("Games on them", str(now["games"]) if now else "0"),
            _stat("K/D on them", f"{now['kd']:.2f}" if now else "N/A", stat_band("kd", now["kd"]) if now else ""),
        ]
    return card


def _maps(matches, current_map):
    groups = _grouped(matches, "map")
    if not groups:
        return None
    rows = []
    for name, record, games in groups:
        mine = total(games)
        rows.append({
            "icon": "", "label": name, "note": "Playing now" if name == current_map else "", "faded": record["games"] < FEW_GAMES,
            "cells": _record_cells(record) + [_cell(percent(rate(mine, f"rounds_{side}_won", f"rounds_{side}"))) for side in ("atk", "def")],
        })
    enough = [group for group in groups if group[1]["games"] >= FEW_GAMES]
    ranked = sorted(enough, key=lambda group: (-group[1]["win"], -group[1]["kd"]))
    now = next((record for name, record, _ in groups if name == current_map), None)
    lines = []
    if len(ranked) > 1:
        for label, (name, record, _) in (("Best", ranked[0]), ("Worst", ranked[-1])):
            lines.append(_stat(f"{label}: {name}", percent(record["win"]) + " won", "", _plural(record["games"], "game")))
    trusted = bool(now) and now["games"] >= FEW_GAMES      # no colours on a handful of games
    if now:
        lines.append(_stat("K/D on this map", f"{now['kd']:.2f}", stat_band("kd", now["kd"]) if trusted else ""))
    lines += [_stat(name, _plural(record["games"], "game"), "", percent(record["win"]) + " won")
              for name, record, _ in groups if name not in {current_map, *(g[0] for g in ranked[:1] + ranked[-1:] if len(ranked) > 1)}][:4 - len(lines)]
    headline = _stat(f"Won on {current_map}, {_plural(now['games'], 'game')}", percent(now["win"]),
                     stat_band("wl", now["win"] * 100) if trusted else "") \
        if now else _stat("Most played", groups[0][0])
    return {"key": "maps", "title": "Maps", "icon": "map", "headline": headline, "lines": lines, "stats": [],
            "blocks": [_table("Maps", ["Games", "Won", "K/D", "ACS", "ADR", "Attack won", "Defence won"], rows, 3)]}


def _style(mine, others):
    first = rate(mine, "first_fights", "rounds") or 0
    word = "Aggressive" if first >= 1.25 * (rate(others, "first_fights", "rounds") or 0) else \
        "Passive" if first <= 0.75 * (rate(others, "first_fights", "rounds") or 0) else "Balanced"
    return {
        "key": "style", "title": "Fighting style", "icon": "swords",
        "headline": _stat("Overall", word),
        "lines": [
            _stat("Takes first fight", percent(rate(mine, "first_fights", "rounds")), "", "of rounds"),
            _stat("Wins first fight", percent(rate(mine, "first_kills", "first_fights"))),
            _stat("Clutches won", f"{mine['clutches_won']} of {mine['clutches']}"),
            _stat("Deaths traded", percent(rate(mine, "deaths_traded", "round_deaths"))),
        ],
        "stats": [],
        "blocks": [
            _compare_block("First fights", mine, others, [
                ("On attack", "first_fights_atk", "rounds_atk"), ("On defence", "first_fights_def", "rounds_def"),
                ("First fights won", "first_kills", "first_fights"), ("First to die", "first_deaths", "rounds")]),
            _compare_block("Pace", mine, others, [
                ("In a fight early, attack", "early_atk", "rounds_atk"), ("In a fight early, defence", "early_def", "rounds_def"),
                ("Alive at the end", "survived", "rounds"), ("Plants the spike", "plants", "rounds_atk")]),
            _compare_block("Key moments", mine, others, [
                ("Clutches won", "clutches_won", "clutches"), ("Rounds with 3+ kills", "multi_kills", "rounds"),
                ("Deaths traded", "deaths_traded", "round_deaths"), ("KAST", "kast", "rounds")]),
        ],
    }


def _guns(mine, others):
    prefix = "kills_with_"
    kills = Counter({key[len(prefix):]: count for key, count in mine.items() if key.startswith(prefix)})
    if not kills:
        return None
    favourite = kills.most_common(1)[0][0]
    ranges = [name for name, _ in RANGES]
    return {
        "key": "guns", "title": "Guns", "icon": "gun",
        "headline": _stat("Most kills with", favourite),
        "lines": [_stat(name, percent(count / sum(kills.values())), "", "of kills") for name, count in kills.most_common(3)]
        + [_stat("Holding Operator", _share(rate(mine, "rounds_with_Operator", "rounds")), "", "of rounds")],
        "stats": [],
        "blocks": [
            _bars_block("Kills by gun", kills),
            _compare_block("Rounds holding", mine, others, [
                (gun, f"rounds_with_{gun}", "rounds") for gun in ("Vandal", "Phantom", "Operator", "Sheriff", "Judge", "Spectre")]),
            _compare_block("Range", mine, others,
                           [(f"{name} fights", f"fights_{name}", "fights") for name in ranges]
                           + [(f"{name} fights won", f"fights_{name}_won", f"fights_{name}") for name in ranges]),
        ],
    }


def _positioning(matches, mine, others, current_map):
    held = Counter({f"{name} site" if name != "Mid" else "Mid": mine[f"seen_def_{name}"] for name in ("A", "B", "C", "Mid")})
    maps = []
    for name, record, games in _grouped(matches, "map"):
        right, down = minimap.shift(name, [e["at"] for game in games for e in game["events"] if e["at"]])
        dots = [{"x": e["at"][0] + right, "y": e["at"][1] + down, "won": e["won"], "side": e["side"], "early": e["seconds"] <= 20}
                for game in games for e in game["events"] if e["at"]]
        if not dots:
            continue
        spots = {}
        for side in ("atk", "def"):
            counter = Counter(" ".join(filter(None, (e["area"], e["place"])))
                              for game in games for e in game["events"] if e["side"] == side and e["place"])
            spots[side] = [{"label": spot, "value": str(count), "bar": count / counter.most_common(1)[0][1]}
                           for spot, count in counter.most_common(6)]
        maps.append({"name": name, "games": record["games"], "image": assets.minimap(games[0]["map_id"]), "dots": dots, "spots": spots})
    maps.sort(key=lambda entry: entry["name"] != current_map)       # the current map first, then most played
    pushes = rate(mine, "pushes", "rounds_def")
    return {
        "key": "positioning", "title": "Positioning", "icon": "target",
        "headline": _stat("Pushes on defence", _share(pushes), "", f"Normal {_share(rate(others, 'pushes', 'rounds_def'))}"),
        "lines": [
            _stat("Alone on attack", percent(rate(mine, "alone_atk", "placed_atk")), "", "of rounds"),
            _stat("Alone on defence", percent(rate(mine, "alone_def", "placed_def")), "", "of rounds"),
        ] + ([_stat(f"Main spot, {maps[0]['name']} defence", maps[0]["spots"]["def"][0]["label"])] if maps and maps[0]["spots"]["def"] else []),
        "stats": [],
        "blocks": ([{"kind": "map", "title": "Where they fight", "maps": maps, "width": 2}] if maps else []) + [
            _compare_block("Habits", mine, others, [
                ("Pushes on defence", "pushes", "rounds_def"), ("Alone on attack", "alone_atk", "placed_atk"),
                ("Alone on defence", "alone_def", "placed_def")]),
            _bars_block("Defends, all maps", +held),
        ],
    }


def _activity(matches):
    times = [datetime.fromtimestamp(m["time"]) for m in matches if m["time"]]     # this computer's time zone
    servers = Counter(m["server"] for m in matches if m["server"])
    if not times:
        return None
    hours, days = Counter(t.hour for t in times), Counter(t.weekday() for t in times)
    parts = Counter("Night" if t.hour < 6 else "Morning" if t.hour < 12 else "Afternoon" if t.hour < 18 else "Evening" for t in times)
    usual, count = parts.most_common(1)[0]
    parties = Counter({1: "Solo", 2: "Duo", 3: "Trio"}.get(m["party"], "Full stack") for m in matches if m["party"])
    active_days = max(1, (max(times) - min(times)).days + 1)
    return {
        "key": "activity", "title": "Activity", "icon": "clock",
        "headline": _stat("Usually plays", usual, "", percent(count / len(times)) + " of games"),
        "lines": ([_stat("Main server", servers.most_common(1)[0][0])] if servers else [])
        + ([_stat("Plays solo", percent(parties["Solo"] / sum(parties.values())), "", "of games")] if parties else [])
        + [_stat("Busiest day", DAYS[days.most_common(1)[0][0]]),
           _stat("Ranked per week", f"{len(times) / active_days * 7:.0f}" if active_days >= 7 else str(len(times)))],
        "stats": [],
        "blocks": [
            _columns_block("Time of day", [f"{h:02d}:00" for h in range(24)], [hours[h] for h in range(24)], "Your time zone", 6),
            _columns_block("Day of the week", DAYS, [days[d] for d in range(7)]),
            _bars_block("Servers", servers), _bars_block("Party", parties),
        ],
    }


def _rank(player):
    row = build_row(player or {})
    acts = ((player or {}).get("rank_history") or {}).get("career") or []
    peak_act = "" if row["peakAct"] == "N/A" else row["peakAct"]
    lines, blocks = [_stat("Peak", row["peakRank"], "", peak_act)], [{"kind": "rank", "title": "", "width": 3}]
    if acts:
        games, wins = sum(act["games"] for act in acts), sum(act["wins"] for act in acts)
        lines += [_stat("Total ranked", _plural(games, "game")), _stat("Won overall", percent(wins / games)),
                  _stat("Acts played", str(len(acts)))]
        blocks.append(_table("Every act", ["RR", "Games", "Won"], [
            {"icon": assets.rank_icon(tier_name(act["tier"])), "label": act["act"], "note": tier_name(act["tier"]), "faded": False,
             "cells": [_cell(str(act["rr"]) if act["tier"] >= IRON_1 else ""), _cell(str(act["games"])),
                       _cell(percent(act["wins"] / act["games"]), stat_band("wl", act["wins"] / act["games"] * 100))]}
            for act in reversed(acts)], 3))
    return {"key": "rank", "title": "Rank", "icon": "trend", "image": row["rankIcon"],
            "headline": _stat(f"{row['rr']} RR" if row["rr"] >= 0 and row["rank"] != "Unranked" else "Current rank", row["rank"]),
            "lines": lines, "stats": [], "blocks": blocks}


def build(matches, player=None, current_map=""):
    """The whole page for one player. ``matches`` are ``read_match`` summaries."""
    matches = sorted(matches, key=lambda match: -match["time"])
    if not matches:
        return {}
    mine, others = _totals(matches)
    agent = str((player or {}).get("agent") or "")
    agent = agent if agent in assets.agent_names() else ""
    record = _record(matches)
    tips = find_tips(matches, current_map)
    dates = [datetime.fromtimestamp(m["time"]).strftime("%d %b").lstrip("0") for m in (matches[-1], matches[0]) if m["time"]]
    span = " to ".join(dict.fromkeys(dates))
    if tips:
        note = ""
    elif len(matches) < MIN_GAMES:
        note = f"Only {_plural(len(matches), 'ranked game')}, which isn't enough to call anything a habit."
    else:
        note = "No clear habits. They play much like everyone else in their games."
    cards = [_rank(player), _performance(matches, mine, others), _agents(matches, agent), _maps(matches, current_map),
             _style(mine, others), _guns(mine, others), _positioning(matches, mine, others, current_map), _activity(matches)]
    return {
        "games": len(matches),
        "summary": "  ·  ".join(filter(None, [
            _plural(len(matches), "ranked game"), span, f"{record['wins']} won, {record['losses']} lost"
            + (f", {record['draws']} drawn" if record["draws"] else "")])),
        "tips": tips[:MAX_TIPS],
        "moreTips": tips[MAX_TIPS:],
        "tipNote": note,
        "habits": other_habits(matches),
        "account": account(matches, player),
        "cards": [card for card in cards if card],
    }
