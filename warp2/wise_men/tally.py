# WARP2/warp2/wise_men/tally.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/wise_men/tally.py
#  Used by   : warp2/wise_men/rounds.py (WiseRound).
#  Uses      : warp2/wise_men/ballot.py (CORRECT).
#  Description:
#    All ballots counted into one result. A category is kept when the voters
#    who scored it hold more than half of all the vote weight — one model's
#    pet category does not count on its own — and "correct" is always kept.
#    An item's score in a category is the weighted mean of the voters who
#    scored it there. Its overall score is the mean of its category scores.
#    Each voter's agreement (how close its scores were to what was agreed,
#    0 to 1) is given back, so a learner's trust can follow it. A count
#    stands only when the voters who voted hold more than half of the
#    panel's vote weight (`heard_enough`; fix 6.2, PoLL 2024).
#  User intention (Andrew, 2026-10-08):
#    "the best in categories thing" — every item scored in each agreed
#    category, the best chosen from that.
# ============================================================================
from __future__ import annotations

from warp2.wise_men.ballot import CORRECT


def _kept(ballots: dict, weights: dict) -> list:
    """Intention: the categories enough of the vote weight scored, plus "correct"."""
    total = sum(weights.get(v, 1.0) for v in ballots) or 1.0
    support: dict = {}
    for voter, cats in ballots.items():
        for category in cats:
            support[category] = support.get(category, 0.0) + weights.get(voter, 1.0)
    return sorted({c for c, s in support.items() if s > total / 2.0} | {CORRECT})


def _scores(ballots: dict, weights: dict, categories: list, count: int) -> dict:
    """Intention: {category: {item: weighted mean}} over the voters who scored that item there."""
    out: dict = {}
    for category in categories:
        row = {}
        for at in range(1, count + 1):
            given = [(weights.get(v, 1.0), cats[category][at]) for v, cats in ballots.items()
                     if at in cats.get(category, {})]
            mass = sum(w for w, _ in given)
            if mass > 0:
                row[at] = sum(w * s for w, s in given) / mass
        if row:
            out[category] = row
    return out


def _agreement(ballots: dict, agreed: dict) -> dict:
    """Intention: per voter, 1 less half the mean gap between its scores and the agreed ones (0 to 1)."""
    out = {}
    for voter, cats in ballots.items():
        gaps = [abs(score - agreed[c][at]) for c, row in cats.items() if c in agreed
                for at, score in row.items() if at in agreed[c]]
        if gaps:
            out[voter] = 1.0 - (sum(gaps) / len(gaps)) / 2.0
    return out


def count(ballots: dict, weights: dict, items: int) -> dict:
    """The votes counted: categories, per-item scores, overall scores, and each voter's agreement.

    Intention: the overall score is the plain mean over the item's categories,
    so being right ("correct") always weighs in.
    """
    ballots = {v: c for v, c in ballots.items() if c}
    categories = _kept(ballots, weights)
    scores = _scores(ballots, weights, categories, items)
    overall = {}
    for at in range(1, items + 1):
        found = [row[at] for row in scores.values() if at in row]
        overall[at] = sum(found) / len(found) if found else 0.0
    return {"categories": scores, "overall": overall, "agreement": _agreement(ballots, scores),
            "voters": sorted(ballots)}


def per_item(counted: dict, at: int) -> dict:
    """Intention: one item's score in each category, ready to keep with it."""
    return {c: round(row[at], 4) for c, row in counted["categories"].items() if at in row}


def heard_enough(counted: dict, weights: dict) -> bool:
    """Whether the voters who voted hold more than half of the vote weight of the panel asked.

    Intention (2026-10-09, fix 6.2, check E1): A PANEL ONLY COUNTS WHEN IT
    VOTES. A stage where every ballot came back empty scored every item 0.0,
    made item 1 "best" and went to training with `voters: []`. The quorum is
    the panel's own weight, so it needs no number set by hand.
    """
    total = sum(float(w) for w in weights.values())
    voted = sum(float(weights.get(v, 0.0)) for v in counted.get("voters", []))
    return total > 0.0 and voted > total / 2.0
