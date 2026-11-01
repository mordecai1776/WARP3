# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/reform.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/reform.py
#  Used by   : train.py (per-probe measurement), gui.py (readout), tests.
#  Uses      : numpy.
#  Description:
#    THE END-STATE TEST — does the picture RE-FORM in the mask?
#
#    The per-pixel score map is not merely a detector output. If the model has
#    compressed the one truth into a concept, its map over the footprint should
#    reproduce the STRUCTURE of what is actually there — the picture reforming
#    inside the mask. This module measures how much of the image has re-formed.
#
#    Three numbers, because one of them alone would lie:
#      reform        Pearson r between the map and the image structure inside
#                    the truth's footprint. High = the map has the picture in
#                    it, not just a blob over its location.
#      reform_null   the SAME correlation computed on pure-void canvases, where
#                    by construction there is no picture to re-form. This is
#                    the brightness/contrast shortcut's score: a model that
#                    merely tracks luminance correlates here too.
#      reform_excess reform - reform_null. THE number. Structure recovered
#                    beyond what tracking raw intensity already buys.
#
#    Correlation (not MSE) on purpose: the map lives in [-1,1] and the image in
#    [-1,1] with different scale and offset, and reformation is a claim about
#    SHAPE, not absolute value. r is invariant to both.
#  User intention (Andrew 2026-07-25):
#    "The end result in a perfect example would be the picture reforming with
#    the mask and that should be tested for. That is the reason why we went
#    per pixel."
# ============================================================================
from __future__ import annotations

import numpy as np


def luminance(canvas: np.ndarray) -> np.ndarray:
    """Channel-first RGB (or mono) -> single structure channel in [-1,1]."""
    if canvas.ndim == 2:
        return canvas.astype(np.float32)
    if canvas.shape[0] == 1:
        return canvas[0].astype(np.float32)
    r, g, b = canvas[0], canvas[1], canvas[2]
    return (0.299 * r + 0.587 * g + 0.114 * b).astype(np.float32)


def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    """r over flattened arrays; 0.0 when either side is flat (undefined)."""
    a = a.reshape(-1).astype(np.float64)
    b = b.reshape(-1).astype(np.float64)
    if a.size < 4 or b.size != a.size:
        return 0.0
    a = a - a.mean()
    b = b - b.mean()
    da = float(np.sqrt((a * a).sum()))
    db = float(np.sqrt((b * b).sum()))
    if da < 1e-9 or db < 1e-9:          # a constant map re-forms nothing
        return 0.0
    return float((a * b).sum() / (da * db))


def footprint_slice(mask: np.ndarray):
    """Bounding box of the truth's footprint as slices, or None if absent."""
    ys, xs = np.where(mask > 0.5)
    if len(ys) == 0:
        return None
    return (slice(int(ys.min()), int(ys.max()) + 1),
            slice(int(xs.min()), int(xs.max()) + 1))


def reformation(pmap: np.ndarray, canvas: np.ndarray, mask: np.ndarray) -> float:
    """How much of the picture has re-formed inside the mask (Pearson r).

    Compared against the canvas itself rather than the pristine truth because
    the canvas is exactly what the model was shown — feathered edges, chosen
    scale, chosen position. Comparing to the pristine truth would score the
    model against something it never saw.
    """
    sl = footprint_slice(mask)
    if sl is None:
        return 0.0
    return _pearson(pmap[sl], luminance(canvas)[sl])


def reform_report(pmap_pos, canvas_pos, mask_pos,
                  pmap_neg=None, canvas_neg=None) -> dict:
    """The three-number reformation record (see module header)."""
    got = reformation(pmap_pos, canvas_pos, mask_pos)
    null = 0.0
    if pmap_neg is not None and canvas_neg is not None:
        # whole-frame correlation on void: no footprint exists there, so any
        # correlation is the intensity-tracking shortcut, not reformation
        null = _pearson(pmap_neg, luminance(canvas_neg))
    return {"reform": round(got, 4),
            "reform_null": round(null, 4),
            "reform_excess": round(got - null, 4)}


def reform_curve(rows: list) -> dict:
    """Correlation between reformation and HOW MUCH IT HAS TRAINED.

    This is the study's dependent variable in its per-pixel form: not whether a
    final model reformed the picture, but whether reformation RISES with
    training. Spearman (rank) because the relationship is expected to be
    monotone-but-not-linear — a plateau then a rise would be crushed by
    Pearson.
    """
    pts = [(r.get("step"), r.get("reform_excess")) for r in rows
           if r.get("step") is not None and r.get("reform_excess") is not None]
    if len(pts) < 4:
        return {}
    steps = np.array([p[0] for p in pts], dtype=np.float64)
    vals = np.array([p[1] for p in pts], dtype=np.float64)
    rs = np.argsort(np.argsort(steps)).astype(np.float64)
    rv = np.argsort(np.argsort(vals)).astype(np.float64)
    return {"reform_vs_training_spearman": round(_pearson(rs, rv), 4),
            "reform_final": round(float(vals[-1]), 4),
            "reform_best": round(float(vals.max()), 4),
            "reform_checks": len(pts)}
