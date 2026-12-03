# WARP3/warp2/pieces_book/reader.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/reader.py
#  Used by   : warp2/pieces_book/kept.py; tests/.
#  Uses      : warp2/pieces_book/{hashing,offers}.py.
#  Description:
#    THE SAME OFFERS, ONE FIELD AT A TIME (a reader). `Setting` keeps one mask
#    up as fields arrive: the last two places each setting was seen.
#    `one_offer` gives what a way offers for the next field from the fields so
#    far - the very number offers.vec_offer gives a writer, so the walk a
#    reader takes is the walk the writer took.
#  User intention (Andrew, 2026-11-18 03:19): the tag system and compression by function
#    "are both easy forms for the eye to learn on and it learns higher and
#    higher forms each time". (03:21): "all we need is one among thousands to
#    be right". BUILD_LOG 1640p.
# ============================================================================
"""Every way's offer for the next field, from the fields so far."""
from __future__ import annotations

from warp2.pieces_book.hashing import one_key
from warp2.pieces_book.offers import LIMIT, NONE


class Setting:
    """Intention: one mask kept up as fields arrive - the last two places each setting was seen."""

    def __init__(self, mask: tuple) -> None:
        """Intention: nothing seen yet."""
        self.mask, self.top = tuple(mask), max(mask)
        self.last: dict = {}
        self.t1 = self.t2 = -1
        self.key = None
        self.at = -1

    def look(self, H: list, t: int) -> None:
        """Intention: the last two places the setting at place t was seen (worked out once for a place)."""
        if self.at == t:
            return
        self.at = t
        if t < self.top:
            self.key, self.t1, self.t2 = None, -1, -1
            return
        self.key = one_key(H, t, self.mask)
        self.t1, self.t2 = self.last.get(self.key, (-1, -1))

    def push(self, H: list, t: int) -> None:
        """Intention: place t's setting is now the last one seen."""
        self.look(H, t)
        if self.key is not None:
            self.last[self.key] = (t, self.t1)


def _one(out: list, i: int) -> int:
    """Intention: the field at place i when it is a usable number, else NONE."""
    if i < 0:
        return NONE
    v = out[i]
    return v if 0 <= v < LIMIT else NONE


def one_offer(desc: tuple, out: list, H: list, settings: dict) -> int:
    """Intention: what the way offers for the next field (settings: each mask's Setting)."""
    t = len(out)
    kind = desc[0]
    if kind == "bk":
        return _one(out, t - desc[1])
    if kind == "ln":
        b1, b2 = _one(out, t - desc[1]), _one(out, t - 2 * desc[1])
        if b1 < 0 or b2 < 0 or b1 == b2:
            return NONE
        return max(2 * b1 - b2, NONE) if 2 * b1 - b2 >= 0 else NONE
    s = settings[desc[1]]
    s.look(H, t)
    if s.t1 < 0:
        return NONE
    v1 = _one(out, s.t1)
    if kind == "a1":
        return v1
    if kind == "a2":
        return _one(out, s.t2)
    if kind == "dl":
        v2 = _one(out, s.t2)
        if v1 < 0 or v2 < 0 or v1 == v2 or 2 * v1 - v2 < 0:
            return NONE
        return 2 * v1 - v2
    a = desc[2]
    xa, ya = _one(out, t - a), _one(out, s.t1 - a)
    if v1 < 0 or xa < 0 or ya < 0:
        return NONE
    if kind == "st":
        v = xa + v1 - ya
        return v if v >= 0 else NONE
    b = desc[3]
    xb, yb = _one(out, t - b), _one(out, s.t1 - b)
    if xb < 0 or yb < 0:
        return NONE
    v = xa - xb + v1 - ya + yb if kind == "df" else xa + xb + v1 - ya - yb
    return v if v >= 0 else NONE
