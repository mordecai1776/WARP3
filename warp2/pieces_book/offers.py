# WARP3/warp2/pieces_book/offers.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/offers.py
#  Used by   : warp2/pieces_book/{miner,kept}.py; tests/.
#  Uses      : numpy.
#  Description:
#    WHAT EVERY WAY OFFERS, A WHOLE FILE AT ONCE (a writer and the miner). A
#    way is a short tuple: ('a1', mask) as last time in the same setting;
#    ('a2', mask) as the time before last; ('dl', mask) gone on by the same
#    step; ('st', mask, a) the field a back moved as last time; ('df', mask, a,
#    b) the field a back minus the field b back, moved as last time; ('sm',
#    mask, a, b) the two added, moved as last time (add and subtract between
#    boxes, on the data's own fields); ('bk', a) same as a back; ('ln', a) same
#    step again from a back. NONE where a way has nothing to offer. FAMILY
#    names each kind in plain words.
#  User intention (Andrew, 2026-11-18 03:19): the tag system and compression by function
#    "are both easy forms for the eye to learn on and it learns higher and
#    higher forms each time". (03:21): "all we need is one among thousands to
#    be right". BUILD_LOG 1640p.
# ============================================================================
"""Every way's offer for every field of a file at once."""
from __future__ import annotations

import numpy as np

# Intention: "nothing to offer" (no field is negative), and the most a field may be to take part in a sum.
NONE = -(1 << 62)
LIMIT = 1 << 60  # fault: ok five such fields added still fit a machine whole number
FAMILY = {"a1": "as last time in the same setting", "a2": "as the time before last", "dl": "gone on by the same step",
          "st": "a field back moved as last time", "df": "one field back minus another, moved as last time",
          "sm": "two fields back added, moved as last time", "bk": "same as a field back",
          "ln": "same step again from a field back"}


def _at(G: np.ndarray, idx: np.ndarray) -> np.ndarray:
    """Intention: G at idx where idx is a place and the field there is a usable number, else NONE."""
    v = np.where(idx >= 0, G[np.maximum(idx, 0)], NONE)
    return np.where((v >= 0) & (v < LIMIT), v, NONE)


def _kept(v: np.ndarray) -> np.ndarray:
    """Intention: an offer below nought is no offer."""
    return np.where(v >= 0, v, NONE)


def vec_offer(desc: tuple, G: np.ndarray, T: np.ndarray, twos: dict) -> np.ndarray:
    """Intention: what the way offers at every place in T (twos: each mask's last two places, hashing.last_two)."""
    kind = desc[0]
    if kind == "bk":
        return _at(G, T - desc[1])
    if kind == "ln":
        b1, b2 = _at(G, T - desc[1]), _at(G, T - 2 * desc[1])
        return _kept(np.where((b1 >= 0) & (b2 >= 0) & (b1 != b2), 2 * b1 - b2, NONE))
    t1, t2 = twos[desc[1]]
    t1, t2 = t1[T], t2[T]
    v1 = _at(G, t1)
    if kind == "a1":
        return v1
    if kind == "a2":
        return _at(G, t2)
    if kind == "dl":
        v2 = _at(G, t2)
        return _kept(np.where((v1 >= 0) & (v2 >= 0) & (v1 != v2), 2 * v1 - v2, NONE))
    a = desc[2]
    xa, ya = _at(G, T - a), _at(G, np.where(t1 >= 0, t1 - a, -1))
    ok = (v1 >= 0) & (xa >= 0) & (ya >= 0)
    if kind == "st":
        return _kept(np.where(ok, xa + v1 - ya, NONE))
    b = desc[3]
    xb, yb = _at(G, T - b), _at(G, np.where(t1 >= 0, t1 - b, -1))
    ok &= (xb >= 0) & (yb >= 0)
    if kind == "df":
        return _kept(np.where(ok, xa - xb + v1 - ya + yb, NONE))
    return _kept(np.where(ok, xa + xb + v1 - ya - yb, NONE))
