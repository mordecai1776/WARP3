# WARP3/projects/behemoth_eye/eye/picture_head/known.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/picture_head/known.py
#  Used by   : picture_head/reality.py, picture_head/through.py,
#              picture_head/tests/test_head_reality.py.
#  Uses      : numpy, torch.
#  Description:
#    Known or unknown, for everything the head reads. Every pair has two
#    halves — the positive taught the value, the negative its opposite — so
#    how far they disagree is how unsure the pair is: sure = 1 - |positive +
#    negative| / 2. A value is "known" only when its pair has been taught and
#    its halves agree within UNSURE_BEYOND; otherwise it is said to be
#    unknown, with why, and is never handed on as if it were a fact. What was
#    unknown is counted and its pieces kept (Unknowns), so they are there to
#    learn from when a truth for them comes.
#  User intention (Andrew, 2026-10-27): "There should also be something for
#    those when they are unknown". BUILD_LOG 820.
# ============================================================================
"""Known or unknown: a pair's two halves agreeing, and the unknowns kept to learn from."""
from __future__ import annotations

import numpy as np
import torch

# Intention: halves that disagree by more than this (on -1..1) mean the value is not known.
UNSURE_BEYOND = 0.25
# Intention: how many unknown pieces are kept for each reading (the newest).
KEPT_UNKNOWN = 50


def halves(pair, rows: torch.Tensor) -> tuple:
    """Intention: (value, sure), each (n, outputs): the pair's answer and how much its two halves agree, 0..1."""
    rows = rows.float()
    with torch.no_grad():
        normal = torch.tanh(pair.normal.logits(rows.to(pair.normal.device))).float().cpu().numpy()
        inverse = torch.tanh(pair.inverse.logits(rows.to(pair.inverse.device))).float().cpu().numpy()
    return (normal - inverse) / 2.0, 1.0 - np.abs(normal + inverse) / 2.0


def said(value: float, sure: float, taught: bool, why_not: str = "") -> dict:
    """Intention: one value as the head says it — the value only when it is known, how sure, and why when it is not."""
    known = bool(taught) and sure >= 1.0 - UNSURE_BEYOND
    # Intention (Codex-205; kept as a second line by Claude, BUILD_LOG 840): NumPy certainty scalars must give
    # the same native bool as Python scalars, so readings go through ordinary JSON. The rule line above stays
    # word for word, as Andrew's design test reads it.
    known = bool(known)
    out = {"known": known, "sure": round(float(sure), 4)}
    if known:
        out["value"] = round(float(value), 4)
    else:
        out["why"] = why_not if not taught and why_not else ("never taught" if not taught else "its two halves disagree")
    return out


class Unknowns:
    """Intention: what the head could not tell, by reading — how many times, and the newest pieces, to learn from later."""

    def __init__(self, kept: dict | None = None) -> None:
        """Intention: counts and pieces by reading name (back as kept)."""
        kept = kept or {}
        self.counts = {str(k): int(v) for k, v in dict(kept.get("counts", {})).items()}
        self.pieces = {str(k): list(v) for k, v in dict(kept.get("pieces", {})).items()}

    def offer(self, reading: str, source: str, why: str) -> None:
        """Intention: one reading the head could not tell for one piece."""
        self.counts[reading] = self.counts.get(reading, 0) + 1
        self.pieces[reading] = (self.pieces.get(reading, []) + [{"source": str(source), "why": str(why)}])[-KEPT_UNKNOWN:]

    def kept(self) -> dict:
        """Intention: plain data to keep with the head."""
        return {"counts": dict(self.counts), "pieces": {k: list(v) for k, v in self.pieces.items()}}
