"""Turn Deep Insight match summaries into what the page shows. No Qt needed.

``build`` returns the summary line, the "how to play them" list and one entry per
dashboard card. Each card has ``blocks``: the detail shown when it is clicked.
"""
from collections import Counter, defaultdict
from datetime import datetime

from backend import assets
from backend.players import build_row, stat_band
from core.deep_insight import RANGES, SHOTGUNS, compare, rate, total
from core.rank_history import IRON_1, tier_name

FEW_GAMES = 5               # agents and maps with fewer games are greyed out
MIN_GAMES = 8               # below this there isn't enough to call anything a habit
CLEAR_Z = 2.0               # how far from normal counts. In real matches, about 6 in 7 of
MIN_CHANGE = 0.2            # these were still true in the player's other games.
SURE_Z = 3.0
SITE_SHARE, SITE_ROUNDS = 0.7, 15
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

# key, counts to compare, icon, then (title, advice) when it is above and below normal.
# {own} and {normal} are percentages. None means that direction isn't worth telling anyone.
RULES = (
    ("push", "pushes", "rounds_def", "{own} of defence rounds have an early fight in a forward spot. Normal is {normal}.",
     ("Pushes early on defence", "Hold your angle for the first 20 seconds and let them come to you."),
     ("Never pushes on defence", "You can take space early. Expect them deep on site.")),
    ("early_atk", "early_atk", "rounds_atk", "In a fight within 20 seconds in {own} of attack rounds. Normal is {normal}.",
     ("Fast on attack", "Be set up early, with utility ready for the rush."),
     ("Slow on attack", "Don't over-rotate early. Their fights come late in the round.")),
    ("entry", "first_fights_atk", "rounds_atk", "Takes the first fight in {own} of attack rounds. Normal is {normal}.",
     ("First in on attack", "Set up a crossfire so the first kill gets traded."),
     ("Lets others go first on attack", "Don't relax after the first kill. They come in behind it.")),
    ("opening_def", "first_fights_def", "rounds_def", "Takes the first fight in {own} of defence rounds. Normal is {normal}.",
     ("Looks for the first fight on defence", "Don't peek them alone. Flash or go in pairs."),
     None),
    ("dies_first", "first_deaths", "rounds", "First to die in {own} of rounds. Normal is {normal}.",
     ("Often dies first", "Look for the early pick. They give it away more than most."),
     ("Rarely dies first", "They won't hand you an opening. Pick on someone else first.")),
    ("lurk", "alone_atk", "placed_atk", "Far from teammates in {own} of attack rounds. Normal is {normal}.",
     ("Lurks on attack", "Keep someone watching the flank until you've seen them."),
     ("Stays with the team on attack", "Expect to be traded. Use utility on the group, not a solo peek.")),
    ("solo_def", "alone_def", "placed_def", "Far from teammates in {own} of defence rounds. Normal is {normal}.",
     ("Holds alone on defence", "Hit their spot with two or more. Help takes a while to arrive."),
     ("Plays close to teammates on defence", "Clear for a second player before you swing.")),
    ("operator", "rounds_with_Operator", "rounds", "Has an Operator in {own} of rounds. Normal is {normal}.",
     ("Operator player", "Smoke or flash long angles and don't dry peek."),
     None),
    ("close_guns", "shotgun_rounds", "rounds", "Has a Judge or Bucky in {own} of rounds. Normal is {normal}.",
     ("Likes shotguns", "Keep your distance and clear close corners with utility."),
     None),
    ("close", "fights_Close", "fights", "{own} of their fights are within 15 m. Normal is {normal}.",
     ("Prefers close fights", "Hold longer angles and make them cross open ground."),
     ("Avoids close fights", "Get close. Use smokes to shorten the distance.")),
    ("clutch", "clutches_won", "clutches", "Wins {own} of rounds when last alive. Normal is {normal}.",
     ("Strong in clutches", "Don't take them on one at a time. Push together and trade."),
     None),
    ("untraded", "deaths_traded", "round_deaths", "{own} of their deaths get traded. Normal is {normal}.",
     None,
     ("Rarely gets traded", "Killing them is low risk. You can hold your ground after.")),
    ("survives", "survived", "rounds", "Still alive at the end of {own} of rounds. Normal is {normal}.",
     ("Hard to kill", "They play for late rounds. Save utility to find them."),
     None),
    ("multi", "multi_kills", "rounds", "Gets 3 or more kills in {own} of rounds. Normal is {normal}.",
     ("Takes over rounds", "Spread out. Don't let them find you one after another."),
     None),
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


# --- how to play them ----------------------------------------------------------------

def find_insights(matches, current_map=""):
    """The habits that stand out from the other players in their matches, clearest first."""
    if len(matches) < MIN_GAMES:
        return []
    mine, others = _totals(matches)
    found = []
    for key, part, whole, evidence, high, low in RULES:
        result = compare(mine, others, part, whole)
        if result is None:
            continue
        own, normal, z, _ = result
        words = high if z > 0 else low
        if words is None or abs(z) < CLEAR_Z or abs(own - normal) < normal * MIN_CHANGE:
            continue
        found.append({
            "key": key, "title": words[0], "advice": words[1],
            "evidence": evidence.format(own=_share(own), normal=_share(normal)), "weight": abs(z),
            # Clutches are rare, so even a big difference is less certain.
            "sure": abs(z) >= SURE_Z and key != "clutch",
        })
    # These two say the same thing. Keep the one that is further from normal.
    for first, second in (("entry", "early_atk"), ("push", "opening_def"), ("lurk", "untraded")):
        pair = [item for item in found if item["key"] in (first, second)]
        if len(pair) == 2:
            found.remove(min(pair, key=lambda item: item["weight"]))
    found.sort(key=lambda item: -item["weight"])
    site = site_insight(matches, current_map)
    return ([site] if site else []) + found


def site_insight(matches, current_map):
    """Which site they defend on the map being played right now."""
    if not current_map:
        return None
    held = total([m for m in matches if m["map"] == current_map])
    if held["held"] < SITE_ROUNDS:
        return None
    area = max("ABC", key=lambda name: held[f"held_{name}"])
    share = held[f"held_{area}"] / held["held"]
    if share < SITE_SHARE:
        return None
    return {
        "key": "site", "weight": 99, "sure": False, "title": f"Usually defends {area} on {current_map}",
        "evidence": f"Near {area} at the first kill in {held[f'held_{area}']} of {held['held']} defence rounds here.",
        "advice": f"Expect them on {area}. Go elsewhere if you'd rather avoid them.",
    }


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
    held = Counter({f"{name} site" if name != "Mid" else "Mid": mine[f"held_{name}"] for name in ("A", "B", "C", "Mid")})
    maps = []
    for name, record, games in _grouped(matches, "map"):
        dots = [{"x": e["at"][0], "y": e["at"][1], "won": e["won"], "side": e["side"], "early": e["seconds"] <= 20}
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
    insights = find_insights(matches, current_map)
    dates = [datetime.fromtimestamp(m["time"]).strftime("%d %b").lstrip("0") for m in (matches[-1], matches[0]) if m["time"]]
    span = " to ".join(dict.fromkeys(dates))
    if insights:
        note = ""
    elif len(matches) < MIN_GAMES:
        note = f"Only {_plural(len(matches), 'ranked game')}, which isn't enough to call anything a habit."
    else:
        note = "Nothing stands out. They play much like everyone else in their matches."
    cards = [_rank(player), _performance(matches, mine, others), _agents(matches, agent), _maps(matches, current_map),
             _style(mine, others), _guns(mine, others), _positioning(matches, mine, others, current_map), _activity(matches)]
    return {
        "games": len(matches),
        "summary": "  ·  ".join(filter(None, [
            _plural(len(matches), "ranked game"), span, f"{record['wins']} won, {record['losses']} lost"
            + (f", {record['draws']} drawn" if record["draws"] else "")])),
        "insights": insights,
        "insightNote": note,
        "cards": [card for card in cards if card],
    }
