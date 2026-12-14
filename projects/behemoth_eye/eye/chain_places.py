# WARP3/projects/behemoth_eye/eye/chain_places.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/chain_places.py
#  Used by   : eye/eye.py (Eye._teach_chain - where each member of a concept's chain is on a piece);
#              eye/tests/test_a_concept_learns_with_its_chain_held_and_free_in_equal_measure.py.
#  Uses      : nothing outside the standard library.
#  Description:
#    Where each concept of a chain is on one piece. A concept with its own
#    token on the piece is where its token is. A hidden concept has no token:
#    it was found where two or more concepts fired on the same look (eye/
#    fired_together.py), so on a piece it is where what feeds it is together
#    - the smallest place that holds at least two of its feeders, on one
#    side. With fewer than two of them on the piece it has no place there,
#    and is not taught there. The chain is gone through lowest layer first,
#    so a hidden concept fed by hidden concepts finds their places already
#    worked out: levels.
#  User intention (Andrew, 2026-12-13 11:21): "And when it learns something it
#    should learn that concept and its chain and run it a layer at a time."
#    (2026-12-13 13:51): "they should form trees that funnel into bigger
#    concepts". (2026-12-05): "hidden concepts on top of hidden concepts".
# ============================================================================
"""Where each concept of a chain is on a piece - by its token, or where what feeds it is together."""
from __future__ import annotations


def box_of(places: list):
    """The smallest place holding at least two given places on one side, as (side, center, span); None with fewer.

    Intention: `places` are (side, center, span), a span being the whole width of the place. The side with the most
    of them is taken (the first such side when two have as many).
    """
    by_side: dict = {}
    for side, center, span in places:
        by_side.setdefault(side, []).append((center, span))
    if not by_side:
        return None
    side = max(by_side, key=lambda s: len(by_side[s]))
    on = by_side[side]
    if len(on) < 2:
        return None
    lows = [min(c[d] - s[d] / 2.0 for c, s in on) for d in range(len(on[0][0]))]
    highs = [max(c[d] + s[d] / 2.0 for c, s in on) for d in range(len(on[0][0]))]
    return (side, tuple((low + high) / 2.0 for low, high in zip(lows, highs)),
            tuple(high - low for low, high in zip(lows, highs)))


def chain_places(members: list, by_token: dict, kind_of, under_of) -> dict:
    """{member: (side, center, span)} for each member of a chain that has a place on the piece.

    Intention: `members` come lowest layer first (chain_turns.chain_below). `by_token` gives the place of each name
    whose own token is on the piece; `kind_of(name)` a concept's kind; `under_of(name)` what feeds it. A hidden
    concept is where its feeders that have a place are together (`box_of`).
    """
    out: dict = {}
    for member in members:
        if member in by_token:
            out[member] = by_token[member]
        elif kind_of(member) == "hidden":
            box = box_of([out[u] for u in under_of(member) if u in out])
            if box is not None:
                out[member] = box
    return out
