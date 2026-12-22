"""Turn rank history into ready-to-draw graphs for QML. No Qt needed."""

import math
from datetime import datetime

from backend import assets
from core.rank_history import IMMORTAL_POINTS, IRON_1, RADIANT, points, tier_name

EMPTY = {"points": [], "lines": [], "low": 0, "high": 1, "summary": ""}


def _plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def _graph(entries, line_label, step, summary):
    values = [entry["value"] for entry in entries]
    low = max(0, math.floor((min(values) - step * 0.1) / step) * step)     # nothing is below Iron 1
    high = math.ceil((max(values) + step * 0.1) / step) * step
    while (high - low) / step > 7:
        step *= 2
    first = math.ceil(low / step) * step
    lines = [{"value": v, "label": line_label(v)} for v in range(int(first), int(high) + 1, int(step))]
    return {"points": entries, "lines": [line for line in lines if line["label"]],
            "low": low, "high": high, "summary": summary}


def recent_graph(history):
    entries = []
    for game in history:
        map_name = assets.map_info(game["map"])["name"]
        played = datetime.fromtimestamp(game["time"] / 1000).strftime("%d %b").lstrip("0") if game["time"] else ""
        entries.append({
            "value": points(game["tier"], game["rr"]),
            "delta": game["earned"],
            "label": played,
            "title": f"{game['earned']:+d} RR" + (f" on {map_name}" if map_name else ""),
            "detail": f"{tier_name(game['tier'])}, {game['rr']} RR",
        })
    if not entries:
        return dict(EMPTY)
    total = sum(entry["delta"] for entry in entries)

    def label(value):
        if value > IMMORTAL_POINTS:
            return f"Immortal {value - IMMORTAL_POINTS} RR"
        return tier_name(IRON_1 + value // 100) if value >= 0 else ""

    return _graph(entries, label, 100, f"{total:+d} RR in {_plural(len(entries), 'game')}")


def career_graph(history):
    entries = []
    for act in history:
        if act["tier"] < IRON_1:
            continue
        # Equal steps between ranks; RR only places you inside a division.
        inside = act["rr"] if act["tier"] < IRON_1 + 21 else 0
        entries.append({
            "value": (act["tier"] - IRON_1) * 100 + min(99, inside),
            "delta": 0,
            "label": act["act"],
            "title": f"{act['act']}: {tier_name(act['tier'])}",
            "detail": f"{_plural(act['games'], 'game')}, {round(act['wins'] / act['games'] * 100)}% won",
        })
    if not entries:
        return dict(EMPTY)

    def label(value):
        tier = IRON_1 + value // 100
        if value < 0 or tier > RADIANT:
            return ""
        return tier_name(tier).split()[0] if value % 300 == 0 else tier_name(tier)

    return _graph(entries, label, 300 if max(e["value"] for e in entries) - min(e["value"] for e in entries) > 300 else 100,
                  _plural(len(entries), "act"))


def _win_rate(acts):
    games = sum(act["games"] for act in acts)
    return {"games": games, "winRate": f"{round(sum(act['wins'] for act in acts) / games * 100)}%" if games else "N/A"}


def build(player):
    history = (player or {}).get("rank_history") or {}
    acts = history.get("career") or []
    return {
        "recent": recent_graph(history.get("recent") or []),
        "career": career_graph(acts),
        "lastAct": {**_win_rate(acts[-1:]), "act": acts[-1]["act"] if acts else ""},
        "allTime": _win_rate(acts),
    }
