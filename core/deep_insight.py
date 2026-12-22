"""Deep Insight: what a player's ranked match reports say about how they play.

``read_match`` boils one 500 KB match report down to a small summary, so a report on 50
matches never holds 50 reports in memory. ``Report`` adds summaries together.

"Normal" is always the other nine players in the same matches. They are the same rank,
on the same maps and in the same games, so nothing has to be shipped or kept up to date.

Plain Python only: no Qt, no Riot.
"""
from collections import Counter, defaultdict
import math

MATCH_LIMIT = 50            # most matches to read for one player
HISTORY_PAGE = 20           # match IDs per request
EARLY_SECONDS = 20          # "early in the round"
TRADE_SECONDS = 5
FORWARD = 0.5               # past halfway from defender spawn to attacker spawn
ALONE_METRES = 25           # nearest teammate, averaged over the round
POINT_BLANK_METRES = 8       # shotgun distance
STAY_METRES = 3             # barely moved after a kill
FOLLOW_SECONDS = (1.5, 6)   # how soon after a kill to look at whether they moved
SPIKE_METRES = 20           # "far from the spike" after planting
SAME_SPOT_METRES = 10
FULL_BUY = 3900
RANGES = (("Close", 15), ("Medium", 30), ("Long", math.inf))
UNITS_PER_METRE = 100

# Riot's own label for this spawn is off the edge of the map. Read off the map picture instead.
SPAWN_FIXES = {("Summit", "Attacker Side"): (650, 5900)}

OPERATOR = "Operator"
SHOTGUNS = ("Judge", "Bucky")


def _low(value):
    return str(value or "").strip().lower()


def _distance(a, b):
    return math.hypot(a["x"] - b["x"], a["y"] - b["y"])


def range_name(metres):
    return next(name for name, limit in RANGES if metres < limit)


def server_name(pod):
    """'aresriot.aws-euc1-prod.eu-gp-frankfurt-1' -> 'Frankfurt'."""
    parts = str(pod or "").rsplit(".", 1)[-1].split("-")
    if "gp" not in parts:
        return ""
    words = [word for word in parts[parts.index("gp") + 1:] if not word.isdigit()]
    return " ".join(words).title()


class Lookups:
    """Names and callouts, from the metadata files the app already downloads."""

    def __init__(self, agents=None, maps=None, weapons=None):
        self.agents = {_low(a.get("uuid")): a.get("displayName") or "" for a in agents or []}
        self.weapons = {_low(uuid): name for uuid, name in (weapons or {}).items()}
        self.maps = {}
        for data in maps or []:
            callouts = [
                (c["location"]["x"], c["location"]["y"], c.get("superRegionName") or "", c.get("regionName") or "")
                for c in data.get("callouts") or [] if c.get("location")
            ]
            callouts = [(*SPAWN_FIXES.get((data.get("displayName"), side), (x, y)), side, place) if place == "Spawn" else (x, y, side, place)
                        for x, y, side, place in callouts]
            spawns = {side: {"x": x, "y": y} for x, y, side, name in callouts if name == "Spawn"}
            entry = {
                "name": data.get("displayName") or "",
                "callouts": callouts,
                "attack": spawns.get("Attacker Side"),
                "defence": spawns.get("Defender Side"),
                "scale": tuple(data.get(k) or 0 for k in ("xMultiplier", "xScalarToAdd", "yMultiplier", "yScalarToAdd")),
            }
            for key in (data.get("uuid"), data.get("mapUrl")):
                if key:
                    self.maps[_low(key)] = entry

    def map(self, map_id):
        return self.maps.get(_low(map_id)) or {"name": "", "callouts": [], "attack": None, "defence": None, "scale": (0, 0, 0, 0)}


def callout(game_map, spot):
    """(site or area, place) nearest to a position, e.g. ('B', 'Hookah')."""
    if not spot or not game_map["callouts"]:
        return "", ""
    nearest = min(game_map["callouts"], key=lambda c: (c[0] - spot["x"]) ** 2 + (c[1] - spot["y"]) ** 2)
    return nearest[2], nearest[3]


def on_minimap(game_map, spot):
    """Position on Riot's square minimap picture, 0 to 1 each way."""
    x_scale, x_add, y_scale, y_add = game_map["scale"]
    if not spot or not x_scale:
        return None
    return round(spot["y"] * x_scale + x_add, 4), round(spot["x"] * y_scale + y_add, 4)


def spot_keys(event):
    """The spot counters one fight belongs to: (what, side, place), plus a total for each."""
    kinds = ["fight", "kill"] if event["won"] else ["fight"]
    if event["seconds"] <= EARLY_SECONDS:
        kinds.append("early")
    if event["after_plant"]:
        kinds.append("post")
    place = " ".join(filter(None, (event["area"], event["place"])))
    for kind in kinds:
        yield kind, event["side"], ""
        if place:
            yield kind, event["side"], place


def _is_forward(game_map, spot):
    attack, defence = game_map["attack"], game_map["defence"]
    if not (spot and attack and defence):
        return False
    home, away = _distance(spot, defence), _distance(spot, attack)
    return home / max(1.0, home + away) > FORWARD


def _round_kills(round_data):
    kills = [kill for player in round_data.get("playerStats") or [] for kill in player.get("kills") or []]
    return sorted(kills, key=lambda kill: kill.get("roundTime") or 0)


def _read_round(round_data, teams, game_map, lookups, counts, events, last_round):
    """Add one round to every player's counts and events.

    ``last_round`` carries where each defender died or got a kill into the next round.
    """
    winner, role = round_data.get("winningTeam"), round_data.get("winningTeamRole")
    if role not in ("Attacker", "Defender"):
        return
    side = {puuid: "atk" if (team == winner) == (role == "Attacker") else "def" for puuid, team in teams.items()}
    alive = defaultdict(set)
    for puuid, team in teams.items():
        alive[team].add(puuid)

    kills = _round_kills(round_data)
    in_kast, dead, clutching = set(), set(), {}
    early, first_spot, near = set(), {}, defaultdict(list)
    kill_count = Counter()
    first_fight_done = False
    just_killed = {}            # puuid -> (seconds, where they stood)
    planted = round_data.get("plantRoundTime") if round_data.get("bombPlanter") else None
    spike = round_data.get("plantLocation") if planted else None
    fought_at = {}

    for index, kill in enumerate(kills):
        killer, victim = kill.get("killer"), kill.get("victim")
        if victim not in teams:      # someone revived can die twice
            continue
        seconds = (kill.get("roundTime") or 0) / 1000
        spots = {p.get("subject"): p.get("location") for p in kill.get("playerLocations") or [] if p.get("location")}
        spots[victim] = kill.get("victimLocation")

        # Where everyone is, sampled at every kill.
        for puuid, spot in spots.items():
            if puuid not in teams or not spot:
                continue
            first_spot.setdefault(puuid, spot)
            mates = [_distance(spot, other) for mate, other in spots.items()
                     if mate != puuid and other and teams.get(mate) == teams[puuid]]
            if mates:
                near[puuid].append(min(mates) / UNITS_PER_METRE)
            if puuid in just_killed:
                then, stood = just_killed[puuid]
                if seconds - then >= FOLLOW_SECONDS[0]:
                    del just_killed[puuid]
                    if seconds - then <= FOLLOW_SECONDS[1]:
                        counts[puuid]["after_kill"] += 1
                        counts[puuid]["after_kill_stayed"] += _distance(spot, stood) / UNITS_PER_METRE <= STAY_METRES

        fight = killer in teams and teams[killer] != teams[victim]
        if fight:
            weapon = lookups.weapons.get(_low((kill.get("finishingDamage") or {}).get("damageItem")), "")
            metres = _distance(spots[killer], spots[victim]) / UNITS_PER_METRE if spots.get(killer) and spots.get(victim) else None
            for puuid, won in ((killer, True), (victim, False)):
                mine, short = counts[puuid], side[puuid]
                if not first_fight_done:
                    mine["first_fights"] += 1
                    mine[f"first_fights_{short}"] += 1
                    mine["first_kills" if won else "first_deaths"] += 1
                if seconds <= EARLY_SECONDS:
                    early.add(puuid)
                    if short == "def" and _is_forward(game_map, spots.get(puuid)):
                        early.add((puuid, "forward"))
                if metres is not None:
                    band = range_name(metres)
                    mine[f"fights_{band}"] += 1
                    mine[f"fights_{band}_won"] += won
                spot = spots.get(puuid)
                mates = [_distance(spot, other) / UNITS_PER_METRE for mate, other in spots.items()
                         if spot and other and mate != puuid and teams.get(mate) == teams[puuid]]
                if mates:
                    what = "kills" if won else "deaths"
                    mine[f"{what}_placed_{short}"] += 1
                    mine[f"{what}_alone_{short}"] += min(mates) > ALONE_METRES
                if metres is not None and not won:
                    mine["deaths_ranged"] += 1
                    mine["deaths_point_blank"] += metres <= POINT_BLANK_METRES
                after_plant = spike is not None and (kill.get("roundTime") or 0) > planted
                if after_plant and short == "atk" and spot:
                    mine["post_plant"] += 1
                    mine["post_plant_far"] += _distance(spot, spike) / UNITS_PER_METRE > SPIKE_METRES
                if spot:
                    fought_at[puuid] = (spot, won)
                area, place = callout(game_map, spot)
                events[puuid].append({
                    "side": short, "won": won, "seconds": seconds, "area": area, "place": place,
                    "after_plant": after_plant, "at": on_minimap(game_map, spot),
                })
            if spots.get(killer):
                just_killed[killer] = (seconds, spots[killer])
            first_fight_done = True
            counts[killer]["kills_seen"] += 1
            if weapon:
                counts[killer][f"kills_with_{weapon}"] += 1
            kill_count[killer] += 1
            in_kast.add(killer)
            for helper in kill.get("assistants") or []:
                in_kast.add(helper)
            # Was this kill revenge for a teammate, and does it save that teammate's KAST?
            for earlier in kills[:index]:
                if (earlier.get("killer") == victim and teams.get(earlier.get("victim")) == teams[killer]
                        and seconds - (earlier.get("roundTime") or 0) / 1000 <= TRADE_SECONDS):
                    in_kast.add(earlier["victim"])
                    counts[earlier["victim"]]["deaths_traded"] += 1
        counts[victim]["round_deaths"] += 1
        dead.add(victim)

        team = teams[victim]
        alive[team].discard(victim)
        enemies = set().union(*(players for other, players in alive.items() if other != team))
        if len(alive[team]) == 1 and enemies:
            clutching.setdefault(next(iter(alive[team])), len(enemies))

    for puuid, team in teams.items():
        mine, short = counts[puuid], side[puuid]
        mine["rounds"] += 1
        mine[f"rounds_{short}"] += 1
        mine["rounds_won"] += team == winner
        mine[f"rounds_{short}_won"] += team == winner
        mine["survived"] += puuid not in dead
        mine["kast"] += puuid in in_kast or puuid not in dead
        mine["multi_kills"] += kill_count[puuid] >= 3
        mine[f"early_{short}"] += puuid in early
        mine["pushes"] += (puuid, "forward") in early
        if near[puuid]:
            mine[f"placed_{short}"] += 1
            mine[f"alone_{short}"] += sum(near[puuid]) / len(near[puuid]) > ALONE_METRES
        if puuid in clutching:
            mine["clutches"] += 1
            mine["clutches_won"] += team == winner
        if puuid in first_spot:
            area = callout(game_map, first_spot[puuid])[0]
            if area in ("A", "B", "C", "Mid"):
                mine[f"seen_{short}"] += 1
                mine[f"seen_{short}_{area}"] += 1
        if short == "def":
            before = last_round.get(puuid)
            if before and puuid in first_spot:
                kind = "kill" if before[1] else "death"
                mine[f"next_after_{kind}"] += 1
                mine[f"next_after_{kind}_same"] += _distance(first_spot[puuid], before[0]) / UNITS_PER_METRE <= SAME_SPOT_METRES
    last_round.clear()
    last_round.update({puuid: seen for puuid, seen in fought_at.items() if side[puuid] == "def"})

    for player in round_data.get("playerStats") or []:
        puuid = player.get("subject")
        if puuid not in teams:
            continue
        for hit in player.get("damage") or []:
            counts[puuid]["damage"] += hit.get("damage") or 0
            counts[puuid]["heads"] += hit.get("headshots") or 0
            counts[puuid]["hits"] += (hit.get("headshots") or 0) + (hit.get("bodyshots") or 0) + (hit.get("legshots") or 0)
        weapon = lookups.weapons.get(_low((player.get("economy") or {}).get("weapon")), "")
        if weapon:
            counts[puuid][f"rounds_with_{weapon}"] += 1
            if ((player.get("economy") or {}).get("loadoutValue") or 0) >= FULL_BUY:
                counts[puuid]["full_buys"] += 1
                counts[puuid]["full_buys_operator"] += weapon == OPERATOR
                counts[puuid]["full_buys_phantom"] += weapon == "Phantom"
                counts[puuid]["full_buys_rifle"] += weapon in ("Vandal", "Phantom")
    planter, defuser = round_data.get("bombPlanter"), round_data.get("bombDefuser")
    if planter in teams:
        counts[planter]["plants"] += 1
    if defuser in teams:
        counts[defuser]["defuses"] += 1


def read_match(match, puuid, lookups):
    """One match, summarised for one player. None if it can't be used."""
    players = {p.get("subject"): p for p in match.get("players") or [] if not p.get("isObserver")}
    player = players.get(puuid)
    if not player or not match.get("roundResults"):
        return None
    info = match.get("matchInfo") or {}
    teams = {subject: p.get("teamId") for subject, p in players.items()}
    game_map = lookups.map(info.get("mapId"))
    counts, events, last_round = defaultdict(Counter), defaultdict(list), {}
    for round_data in match["roundResults"]:
        _read_round(round_data, teams, game_map, lookups, counts, events, last_round)
    for subject, p in players.items():
        stats = p.get("stats") or {}
        for key in ("kills", "deaths", "assists", "score"):
            counts[subject][key] += stats.get(key) or 0
    if not counts[puuid]["rounds"]:
        return None

    others = Counter()
    for subject, tally in counts.items():
        if subject != puuid:
            others.update(tally)
    # Where everyone else fights, so a spot only counts as theirs if it isn't just a busy spot.
    others_spots = Counter()
    for subject, seen in events.items():
        if subject != puuid:
            others_spots.update(key for event in seen for key in spot_keys(event))
    result = {team.get("teamId"): team for team in match.get("teams") or []}
    mine = result.get(player.get("teamId")) or {}
    theirs = next((team for key, team in result.items() if key != player.get("teamId")), {})
    drawn = mine.get("roundsWon") == theirs.get("roundsWon")
    party = player.get("partyId")
    return {
        "id": info.get("matchId") or "",
        "time": (info.get("gameStartMillis") or 0) / 1000,
        "map": game_map["name"],
        "map_id": info.get("mapId") or "",
        "server": server_name(info.get("gamePodId")),
        "agent": lookups.agents.get(_low(player.get("characterId")), ""),
        "result": "draw" if drawn else "win" if mine.get("won") else "loss",
        "score": (mine.get("roundsWon") or 0, theirs.get("roundsWon") or 0),
        "party": sum(1 for p in players.values() if party and p.get("partyId") == party),
        "mine": counts[puuid],
        "others": others,
        "events": events[puuid],
        "others_spots": others_spots,
        "level": player.get("accountLevel") or 0,
        "windows": (player.get("platformInfo") or {}).get("platformOSVersion") or "",
    }


# --- adding matches up -------------------------------------------------------------

def rate(counts, part, whole):
    return counts[part] / counts[whole] if counts[whole] else None


def total(matches, key="mine"):
    added = Counter()
    for match in matches:
        added.update(match[key])
    return added


def compare(mine, others, part, whole):
    """(their rate, normal rate, z score, sample). z is how far from normal, in standard errors."""
    n, normal = mine[whole], rate(others, part, whole)
    if not n or normal is None:
        return None
    own = mine[part] / n
    spread = min(max(normal, 0.02), 0.98)
    return own, normal, (own - normal) / math.sqrt(spread * (1 - spread) / n), n
