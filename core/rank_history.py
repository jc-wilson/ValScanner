"""Rank history from data Riot already sends with each player's rank.

``points`` puts every rank on one scale so it can be drawn: 100 per division,
starting at Iron 1. From Immortal up, RR keeps counting instead of resetting.
"""

RECENT_GAMES = 20     # one request, made for everyone
FULL_HISTORY = 60     # loaded when someone's page is opened
IRON_1, IMMORTAL_1, RADIANT = 3, 24, 27
IMMORTAL_POINTS = (IMMORTAL_1 - IRON_1) * 100
RANK_NAMES = [
    f"{name} {division}"
    for name in ("Iron", "Bronze", "Silver", "Gold", "Platinum", "Diamond", "Ascendant", "Immortal")
    for division in (1, 2, 3)
] + ["Radiant"]


def tier_name(tier):
    index = int(tier) - IRON_1
    return RANK_NAMES[index] if 0 <= index < len(RANK_NAMES) else "Unranked"


def points(tier, rr):
    return IMMORTAL_POINTS + int(rr) if tier >= IMMORTAL_1 else (int(tier) - IRON_1) * 100 + int(rr)


def career(mmr, acts, old_acts=()):
    """One entry per ranked act played, oldest first.

    acts: {season uuid: (start time, label)}. old_acts used the rank numbers
    from before Ascendant existed, so Immortal and Radiant shift up by three.
    """
    skill = ((mmr or {}).get("QueueSkills") or {}).get("competitive") or {}
    entries = []
    for season, info in (skill.get("SeasonalInfoBySeasonID") or {}).items():
        if season not in acts or not isinstance(info, dict):
            continue
        games = int(info.get("NumberOfGames") or 0)
        if not games:
            continue
        tier = int(info.get("CompetitiveTier") or 0)
        if season in old_acts and tier > 20:
            tier += 3
        start, label = acts[season]
        entries.append((start, {
            "act": label,
            "tier": tier,
            "rr": int(info.get("RankedRating") or 0),
            "games": games,
            "wins": int(info.get("NumberOfWinsWithPlacements") or info.get("NumberOfWins") or 0),
        }))
    return [entry for _, entry in sorted(entries, key=lambda item: item[0])]


def recent(updates):
    """Recent ranked results, oldest first. Placement games have no rank and are left out."""
    results = []
    for match in reversed((updates or {}).get("Matches") or []):
        tier = int(match.get("TierAfterUpdate") or 0)
        if tier < IRON_1:
            continue
        results.append({
            "tier": tier,
            "rr": int(match.get("RankedRatingAfterUpdate") or 0),
            "earned": int(match.get("RankedRatingEarned") or 0),
            "map": str(match.get("MapID") or ""),
            "time": int(match.get("MatchStartTime") or 0),
        })
    return results
