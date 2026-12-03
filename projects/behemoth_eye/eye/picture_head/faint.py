# WARP3/projects/behemoth_eye/eye/picture_head/faint.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_head/faint.py
#  Used by   : picture_head/head.py (PictureHead.read), picture_head/through.py.
#  Uses      : eye/errors/makers.py (BY_NAME — how far an error moves pixels),
#              eye/errors/training_size.py (SHOWS_PX); numpy.
#  Description:
#    Two things from the faint-bend research (design/research/
#    FAINT_LENS_BEND.md):
#      * the FLOOR — what the head reads of a kind that moves pixels (the
#        lens) says how far it would move this picture's pixels; under
#        SHOWS_PX that is too faint to show at this size, so the reading is
#        said unknown and the head does not fix it;
#      * POOLING BY LENS — a lens bends every picture it takes the same way,
#        so pictures whose record names the same lens add up to one reading
#        for it (the mean of their known readings and how far they spread);
#        known once enough pictures agree.
#  User intention (Andrew, 2026-10-28): "then lets do all of them" (count the
#    bend in pixels, pool pictures from the same lens, a floor below which the
#    head says unknown). BUILD_LOG 876.
# ============================================================================
"""The floor (too faint to show at this size) and one reading per lens, pooled over its pictures."""
from __future__ import annotations

import numpy as np

# Intention: pictures of one lens that must agree before its pooled reading is known, and how far they may spread
# (on -1..1) and still agree.
POOL_ENOUGH, POOL_SPREAD = 5, 0.15


def moves_px(kind: str, first: float, high: int, wide: int):
    """Intention: how far the kind, at the strength its first reading says (over its strongest), would move pixels of
    a high x wide picture; None when the kind moves no pixel or is not known."""
    from ..errors.makers import BY_NAME
    maker = BY_NAME.get(str(kind))
    if maker is None or not maker.strengths:
        return None
    top = max(abs(float(s)) for s in maker.strengths)
    return maker.moves_px(float(first) * top, int(high), int(wide))


def too_faint(kind: str, first: float, high: int, wide: int) -> bool:
    """Intention: whether the kind, as read, would move no pixel of this picture by SHOWS_PX (it cannot be seen)."""
    from ..errors.training_size import SHOWS_PX
    moved = moves_px(kind, first, high, wide)
    return moved is not None and moved < SHOWS_PX


class LensPool:
    """Intention: each named lens's pooled reading — its pictures' known readings added up."""

    def __init__(self, kept: dict | None = None) -> None:
        """Intention: back as kept: by lens name, how many pictures, and the sums of their readings and squares."""
        self.lenses = {str(k): {"n": int(v["n"]), "sum": list(v["sum"]), "squares": list(v["squares"])}
                       for k, v in dict(kept or {}).items()}

    def add(self, lens: str, values) -> None:
        """Intention: one picture's known readings for its lens."""
        values = [float(v) for v in values]
        got = self.lenses.setdefault(str(lens), {"n": 0, "sum": [0.0] * len(values), "squares": [0.0] * len(values)})
        if len(got["sum"]) != len(values):
            got.update(n=0, sum=[0.0] * len(values), squares=[0.0] * len(values))
        got["n"] += 1
        got["sum"] = [a + v for a, v in zip(got["sum"], values)]
        got["squares"] = [a + v * v for a, v in zip(got["squares"], values)]

    def said(self, lens: str, names) -> dict | None:
        """Intention: the lens's pooled reading — how many pictures, each number's mean and spread, known once
        POOL_ENOUGH pictures agree within POOL_SPREAD; None for a lens never seen."""
        got = self.lenses.get(str(lens))
        if not got or got["n"] == 0:
            return None
        n = got["n"]
        mean = np.array(got["sum"]) / n
        spread = np.sqrt(np.maximum(np.array(got["squares"]) / n - mean * mean, 0.0))
        return {"lens": str(lens), "pictures": n,
                "numbers": {name: {"value": round(float(m), 4), "spread": round(float(s), 4),
                                   "known": n >= POOL_ENOUGH and float(s) <= POOL_SPREAD}
                            for name, m, s in zip(names, mean, spread)}}

    def kept(self) -> dict:
        """Intention: plain data to keep with the head."""
        return {k: dict(v) for k, v in self.lenses.items()}
