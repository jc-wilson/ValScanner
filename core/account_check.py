"""How likely is it that this account is a smurf, or that someone else is playing on it?

Both answers are estimates, not proof.

Someone else playing compares the newest games with the ones before. The weights were
fitted on 107 real players: their own games against games where another player of the same
rank had been swapped in. It gave 30% or more to about 4 in 10 of the swaps, and to 2 of the
107 real players. Changing role or moving house can look the same.

Smurf has no list of known smurfs to fit against, so its weights are judgement calls.
Each signal says why it counts.
"""
from collections import Counter
from datetime import datetime, timezone
import math

from core.deep_insight import RANGES, total
from core.rank_history import IMMORTAL_1, IRON_1, tier_name

BEFORE_LOOKING = 0.05       # assumed share of accounts that are smurfs or shared, before any evidence
MIN_GAMES = 8
MIN_COMPARE = 20            # games needed to tell two players apart
NEW_GAMES = 5               # smallest number of recent games that could be someone else
PLATINUM_1, GOLD_1 = 15, 12


def _chance(log_odds):
    return min(0.95, max(0.01, 1 / (1 + math.exp(-log_odds))))


_START = math.log(BEFORE_LOOKING / (1 - BEFORE_LOOKING))


# --- someone else playing --------------------------------------------------------------

# name, counts to compare, weight, how it reads
_HABITS = (
    ("Phantom or Vandal", "full_buys_phantom", "full_buys_rifle", 0.33, "Phantom in {:.0%} of rifle rounds, was {:.0%}"),
    ("Headshots", "heads", "hits", 0.63, "{:.0%} headshots, was {:.0%}"),
    ("Operator", "full_buys_operator", "full_buys", 0.23, "Operator on {:.0%} of full buys, was {:.0%}"),
    ("First fights", "first_fights", "rounds", 0.27, "Takes the first fight in {:.0%} of rounds, was {:.0%}"),
    ("Early fights", "early_atk", "rounds_atk", 0.08, "Fights early in {:.0%} of attack rounds, was {:.0%}"),
    ("Playing alone", "alone_atk", "placed_atk", 0.58, "Alone in {:.0%} of attack rounds, was {:.0%}"),
    ("Fight range", "fights_Close", "fights", 0.29, "{:.0%} of fights up close, was {:.0%}"),
    ("Staying alive", "survived", "rounds", 0.24, "Survives {:.0%} of rounds, was {:.0%}"),
    ("Planting", "plants", "rounds_atk", 0.10, "Plants in {:.0%} of attack rounds, was {:.0%}"),
)
_SCORE_WEIGHT, _AGENTS_WEIGHT, _HOURS_WEIGHT, _SERVER_WEIGHT, _OFFSET = 0.29, 3.83, 2.97, 3.28, -9.12
# How much more often a swap scored in each band than a real player did.
_BANDS = ((-1, 0.1), (0, 0.25), (1, 1.1), (2, 2.0), (3, 5.4), (math.inf, 40))
_TWO_PCS = 5


def _overlap(a, b):
    n, m = sum(a.values()), sum(b.values())
    return sum(min(a[key] / n, b[key] / m) for key in a) if n and m else 1.0


def _against_lobby(matches):
    mine, others = total(matches), total(matches, "others")
    return (mine["score"] / max(1, mine["rounds"])) / max(1e-6, others["score"] / max(1, others["rounds"]))


def _totals(matches):
    counts = total(matches)
    counts["fights"] = sum(counts[f"fights_{name}"] for name, _ in RANGES)
    return counts


def _differences(new, old):
    """[(how much it adds, what changed)] between two sets of games."""
    a, b, found = _totals(new), _totals(old), []
    for _, part, whole, weight, words in _HABITS:
        n, m = a[whole], b[whole]
        if n < 5 or m < 5:
            continue
        x, y, both = a[part] / n, b[part] / m, (a[part] + b[part] + 1) / (n + m + 2)
        z = min(6, abs(x - y) / math.sqrt(both * (1 - both) * (1 / n + 1 / m)))
        found.append((weight * z, words.format(x, y)))
    x, y = _against_lobby(new), _against_lobby(old)
    z = min(6, abs(x - y) * math.sqrt(len(new) * len(old) / (len(new) + len(old))) / 0.25)
    found.append((_SCORE_WEIGHT * z, f"Scores {x - 1:+.0%} against the lobby, was {y - 1:+.0%}"))
    agents = [Counter(m["agent"] for m in games) for games in (new, old)]
    top = [counter.most_common(1)[0][0] or "unknown" for counter in agents]
    found.append((_AGENTS_WEIGHT * (1 - _overlap(*agents)),
                  f"Different agents: mostly {top[0]}, was {top[1]}" if top[0] != top[1] else "A different mix of agents"))
    hours = [Counter(datetime.fromtimestamp(m["time"], timezone.utc).hour // 4 for m in games) for games in (new, old)]
    found.append((_HOURS_WEIGHT * (1 - _overlap(*hours)), "Plays at different times of day"))
    servers = [Counter(m["server"] for m in games) for games in (new, old)]
    found.append((_SERVER_WEIGHT * (1 - _overlap(*servers)), "Plays on different servers"))
    return found


def two_pcs(matches):
    """True when their Windows version went backwards or back and forth. One PC only moves up."""
    seen = [m["windows"] for m in sorted(matches, key=lambda m: m["time"]) if m.get("windows")]
    order = [version for index, version in enumerate(seen) if index == 0 or version != seen[index - 1]]

    def number(version):
        return [int(part) for part in version.split(".") if part.isdigit()]
    return any(number(later) < number(earlier) for earlier, later in zip(order, order[1:])) or len(order) > len(set(order))


def someone_else(matches):
    """{'chance', 'signals', 'games'} or None without enough games. ``games``: how many recent ones look different."""
    matches = sorted(matches, key=lambda m: -m["time"])
    if len(matches) < MIN_COMPARE:
        return None
    best = None
    for size in range(NEW_GAMES, len(matches) - 9, 2):
        found = _differences(matches[:size], matches[size:])
        score = _OFFSET + sum(part for part, _ in found)
        if best is None or score > best[0]:
            best = (score, size, found)
    score, size, found = best
    odds = next(ratio for limit, ratio in _BANDS if score <= limit)
    signals = [{"text": text, "up": True} for part, text in sorted(found, reverse=True)[:4] if part >= 0.8] if odds > 1.5 else []
    if two_pcs(matches):
        odds *= _TWO_PCS
        signals.insert(0, {"text": "Played on two different PCs", "up": True})
    if not signals:
        signals = [{"text": "Recent games look like the same player as before", "up": False}]
    return {"chance": _chance(_START + math.log(odds)), "signals": signals, "games": size if odds > 1.5 else 0}


# --- smurf ----------------------------------------------------------------------------------

def climb(recent):
    """Average RR a game over the last 25 ranked games and the 25 before, or None."""
    earned = [game["earned"] for game in recent][::-1]      # newest first
    if len(earned) < 15:
        return None
    new, old = earned[:25], earned[25:50]
    return sum(new) / len(new), sum(old) / len(old) if len(old) >= 10 else None


def rr_gap(recent):
    """How much more RR they get for a win than they lose. Riot gives more when it rates someone above their rank."""
    wins = [game["earned"] for game in recent[-25:] if game["earned"] > 0]
    losses = [-game["earned"] for game in recent[-25:] if game["earned"] < 0]
    if len(wins) < 4 or len(losses) < 3:
        return None
    return sum(wins) / len(wins), sum(losses) / len(losses)


def smurf(matches, history=None):
    """{'chance', 'signals'} or None without enough games. ``history`` is ``rank_history``."""
    if len(matches) < MIN_GAMES:
        return None
    history = history or {}
    acts, recent = history.get("career") or [], history.get("recent") or []
    level = max((m.get("level") or 0) for m in matches)
    tier = recent[-1]["tier"] if recent else acts[-1]["tier"] if acts else 0
    # A low level means little in Iron, where most new players are, and a lot in Diamond.
    ranked_well = 1.0 if tier >= PLATINUM_1 or not tier else 0.7 if tier >= GOLD_1 else 0.4
    signals = []

    def add(weight, text):
        signals.append((weight, text))

    def pick(value, steps, text):
        """The first step the value reaches. Steps are (test, weight)."""
        for reached, weight in steps:
            if reached(value):
                add(weight, text)
                return

    if level:
        pick(level, ((lambda v: v < 50, 2.2 * ranked_well), (lambda v: v < 100, 1.4 * ranked_well), (lambda v: v < 150, 0.6 * ranked_well),
                     (lambda v: v >= 500, -2.0), (lambda v: v >= 300, -1.2)), f"Account level {level}")
    if acts:
        games = sum(act["games"] for act in acts)
        pick(games, ((lambda v: v < 100, 1.5 * ranked_well), (lambda v: v < 200, 0.8 * ranked_well), (lambda v: v >= 600, -1.0)),
             f"{games} ranked games ever, across {len(acts)} act{'' if len(acts) == 1 else 's'}")
        placed = [act for act in acts if act["tier"] >= IRON_1]
        peak = max((act["tier"] for act in placed), default=0)
        if tier and peak - tier >= 6:
            add(0.8, f"Finished an act at {tier_name(peak)}, now {tier_name(tier)}")
        jumps = [(b["tier"] - a["tier"], a, b) for a, b in zip(placed, placed[1:])]
        if jumps:
            size, before, after = max(jumps, key=lambda jump: jump[0])
            if size >= 5:
                add(0.7, f"Jumped from {tier_name(before['tier'])} to {tier_name(after['tier'])} in one act ({after['act']})")
    against = _against_lobby(matches)
    pick(against, ((lambda v: v >= 1.3, 1.5), (lambda v: v >= 1.2, 0.8), (lambda v: v < 1.0, -0.8)),
         f"Scores {abs(against - 1):.0%} {'more' if against >= 1 else 'less'} than others in their games")
    won = sum(m["result"] == "win" for m in matches) / len(matches)
    if len(matches) >= 15:
        pick(won, ((lambda v: v >= 0.65, 1.0), (lambda v: v < 0.48, -0.5)), f"Won {won:.0%} of their last {len(matches)}")
    gap = rr_gap(recent)
    if gap and tier < IMMORTAL_1:       # above that, RR works differently
        pick(gap[0] - gap[1], ((lambda v: v >= 8, 1.5), (lambda v: v >= 4, 0.7), (lambda v: v <= -2, -0.7)),
             f"Gets {gap[0]:.0f} RR for a win and loses {gap[1]:.0f} for a loss")
    pace = climb(recent)
    if pace:
        new, old = pace
        if new >= 8:
            add(0.8, f"Climbing fast: {new:+.0f} RR a game over the last 25")
        if old is not None and new - old >= 6:
            add(0.5, f"Climbing faster than before: {new:+.0f} RR a game, was {old:+.0f}")
        elif new <= 0:
            add(-0.4, "Not climbing over their last 25 games")
    signals.sort(key=lambda item: -abs(item[0]))
    if not signals:
        signals = [(0, "Nothing unusual about their level, rank or results")]
    return {"chance": _chance(_START + sum(weight for weight, _ in signals)),
            "signals": [{"text": text, "up": weight > 0} for weight, text in signals]}
