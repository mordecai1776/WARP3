# WARP3/warp2/pieces_book/guess.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/guess.py
#  Used by   : warp2/pieces_book/{state,numbers,walk}.py.
#  Uses      : nothing.
#  Description:
#    THE COUNTING GUESSER. How sure a yes is, from how often it was yes before
#    in the same setting: the widest setting first, each narrower one starting
#    from the one before it and moved by what it has seen itself (one seen
#    thing weighs as much as the wider setting's word). This is the place the
#    Eye's pair is to take on the rungs; until it does, counting stands in.
#  User intention (Andrew, 2026-11-18 03:19): the tag system and compression by function
#    "are both easy forms for the eye to learn on and it learns higher and
#    higher forms each time". (03:21): "all we need is one among thousands to
#    be right". BUILD_LOG 1640p.
# ============================================================================
"""How sure a yes is, from counts in wider and narrower settings."""
from __future__ import annotations

# Intention: with nothing seen at all a yes and a no are as likely as each other.
EVEN = 0.5


class Guess:
    """Intention: yes/no counts by setting, read from the widest setting to the narrowest."""

    def __init__(self) -> None:
        """Intention: nothing seen yet."""
        self.seen: dict = {}

    def p(self, keys: tuple) -> float:
        """Intention: how sure a yes is in these settings (widest first)."""
        p = EVEN
        for key in keys:
            row = self.seen.get(key)
            if row:
                p = (row[0] + p) / (row[1] + 1)
        return p

    def learn(self, keys: tuple, bit: int) -> None:
        """Intention: what the answer was, counted in every one of the settings."""
        for key in keys:
            row = self.seen.get(key)
            if row:
                row[0] += bit
                row[1] += 1
            else:
                self.seen[key] = [bit, 1]
