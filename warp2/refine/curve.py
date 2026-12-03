# WARP3/warp2/refine/curve.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/refine/curve.py
#  Used by   : warp2/refine/refinery.py.
#  Uses      : warp2/refine/proxy.py (any learner with fit and score);
#              stdlib math.
#  Description:
#    The level a block trains a fresh learner to, and how that level moves
#    with more data: trained on an eighth, a quarter, a half and all of the
#    block, scored on the same held-out rows. The last doubling's gain says
#    what one more doubling of data is expected to add.
#  User intention (Andrew, 2026-09-23): a block that trains "a fresh network of
#    any kind to a expected level that we can refine over time".
# ============================================================================
from __future__ import annotations


class LearningCurve:
    """The level at each size, and what the next doubling is expected to add."""

    def __init__(self, learner) -> None:
        """Intention: keep the learner the curve is measured with."""
        self.learner = learner

    def of(self, texts: list, weights: list, test: list) -> dict:
        """Intention: sizes by halving from the whole, so every point uses the same rows the next one does."""
        sizes = sorted({max(1, len(texts) >> shift) for shift in (3, 2, 1, 0)})
        points = []
        for size in sizes:
            model = self.learner.fit(texts[:size], weights[:size])
            points.append({"rows": size, "level": round(self.learner.score(model, test), 6)})
        gain = points[-1]["level"] - points[-2]["level"] if len(points) > 1 else 0.0
        return {"points": points, "level": points[-1]["level"] if points else 0.0,
                "next_doubling": round(gain, 6)}
