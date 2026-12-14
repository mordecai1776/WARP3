# WARP3/warp2/ask/need_turns.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/ask/need_turns.py
#  Used by   : warp2/ask/media_clips.py (ClipList.next_by_need - which label's clip is taught next);
#              warp2/ask/tests/test_the_next_clip_goes_to_the_thinnest_tree.py.
#  Uses      : nothing outside the standard library.
#  Description:
#    Whose turn it is when each has a need. Every turn, each name's credit
#    grows by its share of all the need there is; the name with the most
#    credit takes the turn and pays one turn for it. So over time each name
#    is taken in the measure of its need - twice the need, twice the turns -
#    with no name ever left out and no chance in it: the same needs give the
#    same turns. With every need the same, the names simply go round.
#    The credits are plain data, kept by whoever uses this between turns.
#  User intention (Andrew, 2026-12-13 17:33, to the list of what was not
#    done - "the lesson chooser by thinness"): "then continue". Project rule
#    (smooth): "nothing is done in chunks. Everything is done at a gradient
#    that can be weighted".
# ============================================================================
"""Turns given in the measure of need - each name's share of the turns is its share of the need."""
from __future__ import annotations


# Intention: how many places two credits are compared to. # fault: ok it is the exactness of the sums, not a bar on
# anything learned: a credit stays between about -1 and 1, and its sums are true to some fifteen places.
PLACES = 9


class NeedTurns:
    """The credit each name has toward its next turn."""

    def __init__(self, credit: dict | None = None) -> None:
        """Intention: the credits as kept (none: everyone starts level)."""
        self.credit = {str(name): float(amount) for name, amount in (credit or {}).items()}

    def take(self, needs: dict) -> str:
        """The name whose turn it is, given each name's need now ({name: need, nought or more}).

        Intention: every name gains its share of the need (the same share each when nobody needs anything), the
        one with the most credit is taken - the first by name when two are level - and pays one turn. A name no
        longer among the needs keeps no credit.
        """
        names = sorted(str(name) for name in needs)
        if not names:
            raise LookupError("no name to give a turn to")
        need = {name: max(0.0, float(needs[name])) for name in names}
        whole = sum(need.values())
        self.credit = {name: self.credit.get(name, 0.0) for name in names}
        for name in names:
            self.credit[name] += need[name] / whole if whole > 0.0 else 1.0 / len(names)
        # Intention: credits that are level but for the last places of the sums (a third added three times is not
        # quite one) are level - then the first by name goes.
        taken = max(names, key=lambda name: (round(self.credit[name], PLACES), -names.index(name)))
        self.credit[taken] -= 1.0
        return taken
