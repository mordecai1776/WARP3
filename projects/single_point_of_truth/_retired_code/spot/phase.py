# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/phase.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/phase.py
#  Used by   : train.py (per-probe measurement), gui.py (readout), tests.
#  Uses      : numpy; spot/reform.py.
#  Description:
#    ANDREW'S TWO VALIDATION POINTS, measured on UNSEEN images.
#
#    The scalar concept measure (eta2) was inherited from a paper written
#    before this went per-pixel, and it asks a question the literature says is
#    blocked: recovering SEMANTIC CLASS from one image. Asano, Rupprecht &
#    Vedaldi (ICLR 2020, arXiv:1904.13132) showed a single image with strong
#    augmentation learns EARLY conv layers as well as millions of labelled
#    images, but the deep-layer gap "cannot be closed". Our numbers match that
#    exactly: localization ~+1.5 and reformation ~+0.3 (low-level, works),
#    concept eta2 ~0 (semantic, blocked).
#
#    So this module measures the per-pixel premise instead — the model as a
#    MEASURE OF DIFFERENCE from its one image:
#
#    POINT 1 — MEMORIZATION looks like a PURE WHITE SIGNAL.
#      A memorizing model sees every image as itself: the map saturates hot
#      across the whole probe. `whiteness` is the fraction of the probe map
#      near the top of the range. High whiteness with no structure = still
#      memorizing, and any correlation measured on such a map is meaningless
#      (a saturated map has almost no variance to correlate).
#
#    POINT 2 — CONCEPT looks like THE PICTURE, IN DIFFERENT COLOURS.
#      The end state is a mask that "matches the image to a great degree but
#      of different colors": the map over an UNSEEN image reproduces THAT
#      image's own structure (structure_match), while spending a RANGE of
#      levels rather than one saturated tone (level_range). Structure without
#      range is a stencil; range without structure is noise. Both are required.
#
#    Everything here is measured on images the model never trained on, which is
#    what makes it a test rather than a restatement of the training objective.
#  User intention (Andrew 2026-07-25):
#    "The point is to ... hit past the memorization phase into the thing being
#    trained being treated as a concept so the model can act as a measure of
#    difference from said image ... first the memorization which will probably
#    see other images as itself so it will give a pure white signal ... in the
#    end we should have an image that matches the image in the mask to a great
#    degree but of different colors."
# ============================================================================
from __future__ import annotations

import numpy as np

from spot.reform import luminance, _pearson


def whiteness(pmap: np.ndarray, hot: float = 0.5) -> float:
    """POINT 1 — fraction of the map saturated hot ("sees it as itself")."""
    a = np.asarray(pmap)
    return float((a > hot).mean()) if a.size else 0.0


def blackness(pmap: np.ndarray, cold: float = -0.5) -> float:
    """The mirror failure: the map rejects the whole image outright."""
    a = np.asarray(pmap)
    return float((a < cold).mean()) if a.size else 0.0


def level_range(pmap: np.ndarray) -> float:
    """POINT 2a — how much of the colour range the map actually spends.

    Normalized interquartile-to-full spread. A saturated (all-white or
    all-black) map scores ~0 however extreme it looks; a map that lays out
    genuinely different levels across the picture scores high.
    """
    a = np.asarray(pmap).reshape(-1)
    if a.size < 4:
        return 0.0
    lo, hi = np.percentile(a, 5), np.percentile(a, 95)
    return float(np.clip((hi - lo) / 2.0, 0.0, 1.0))


def structure_match(pmap: np.ndarray, image: np.ndarray) -> float:
    """POINT 2b — does the map re-form THIS (unseen) image's own structure?

    Pearson between the map and the image's luminance over the whole frame.
    Correlation, not error: the claim is about SHAPE, not absolute level —
    "matches the image but of different colors" is precisely a statement that
    structure agrees while values differ.
    """
    return _pearson(np.asarray(pmap), luminance(np.asarray(image)))


def probe_report(pmap: np.ndarray, image: np.ndarray) -> dict:
    """Both validation points for one unseen image."""
    w = whiteness(pmap)
    b = blackness(pmap)
    r = level_range(pmap)
    s = structure_match(pmap, image)
    return {"whiteness": round(w, 4), "blackness": round(b, 4),
            "level_range": round(r, 4), "structure_match": round(s, 4),
            # a saturated map cannot carry a meaningful correlation, so say so
            # rather than letting a spurious number into the record
            "saturated": bool(w > 0.9 or b > 0.9 or r < 0.05)}


def classify(reports: list) -> dict:
    """Name the phase from a set of unseen-image reports.

    DEAD        the map is constant — nothing to interpret.
    MEMORIZING  saturated hot on unseen images: everything looks like the
                truth. Andrew's predicted "pure white signal".
    REJECTING   saturated cold: everything looks like void. The opposite
                failure, and just as uninformative.
    SEPARATING  the map has left saturation and is spending levels, but does
                not yet follow the unseen image's structure.
    CONCEPT     the map follows unseen images' structure while spending a
                range of levels — the picture re-forming in different colours.
    """
    if not reports:
        return {}
    w = float(np.mean([r["whiteness"] for r in reports]))
    b = float(np.mean([r["blackness"] for r in reports]))
    rng = float(np.mean([r["level_range"] for r in reports]))
    st = float(np.mean([r["structure_match"] for r in reports]))
    sat = float(np.mean([1.0 if r["saturated"] else 0.0 for r in reports]))

    # ORDER MATTERS. Saturation is checked BEFORE flatness: an all-white map
    # has almost no level range, so a flatness-first test called Andrew's
    # predicted "pure white signal" DEAD — misreporting the memorization phase
    # we are specifically watching for as a broken model. Saturated-hot is
    # MEMORIZING, saturated-cold is REJECTING, and only an unsaturated flat map
    # is actually dead.
    if w > 0.85:
        phase = "MEMORIZING"
    elif b > 0.85:
        phase = "REJECTING"
    elif rng < 0.02:
        phase = "DEAD"
    elif st > 0.25 and rng > 0.15:
        phase = "CONCEPT"
    else:
        phase = "SEPARATING"
    return {"phase": phase,
            "probe_whiteness": round(w, 4),
            "probe_blackness": round(b, 4),
            "probe_level_range": round(rng, 4),
            "probe_structure_match": round(st, 4),
            "probe_saturated_fraction": round(sat, 4)}


def difference_ordering(scores: dict, truth_similarity: dict) -> float:
    """Is the model a MEASURE OF DIFFERENCE from its one image?

    Spearman between the score it gives each unseen image and how similar that
    image actually is to the truth. This is the operational form of the premise
    — not "can it name the label", but "does its output order images by
    distance from the north star". Rank-based, because the scalar is an
    empirical ordering and was never claimed to be a calibrated metric.
    """
    keys = [k for k in scores if k in truth_similarity]
    if len(keys) < 4:
        return 0.0
    a = np.array([scores[k] for k in keys], dtype=np.float64)
    b = np.array([truth_similarity[k] for k in keys], dtype=np.float64)
    ra = np.argsort(np.argsort(a)).astype(np.float64)
    rb = np.argsort(np.argsort(b)).astype(np.float64)
    return _pearson(ra, rb)
