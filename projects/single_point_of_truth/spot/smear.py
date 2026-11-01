# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/smear.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/smear.py
#  Used by   : train.py (_measure, beside reform.calibration), report.py
#              (headline, grids, verdict), tests/test_smear.py.
#  Uses      : numpy; spot/reform.py (extent, read, reformed_map), spot/scene.py
#              (LABEL, via reform).
#  Description:
#    HOW BLURRED IS THE RE-FORMED PICTURE — the readable scale for `reform`.
#
#    WHY THIS EXISTS. On 2026-07-30 Andrew looked at the live mask and said the
#    account he had just been given did not fit it. It did not. `reform` was
#    reading +0.77 across 185 rows and was being reported — by me, and by
#    `report.verdict` — as the picture re-forming. Fed a PERFECT wireframe
#    deliberately blurred, `reform.read` returns:
#
#        cube:  r=0 1.000   r=1 0.992   r=2 0.935   r=3 0.831   r=4 0.714
#               r=6 0.551   r=8 0.429   r=12 0.225  r=16 0.153
#
#    Every live figure sat at 2-6 px equivalent, mostly 3-4, against a stroke
#    2-4 px wide. The map was the wireframe smeared by about one to two stroke
#    widths — a glow along the edges, which is what was on the screen.
#
#    THE ENDPOINTS DID NOT CATCH IT AND COULD NOT. `reform` carries two proven
#    controls on every row: a location-only map reads 0.00, a perfect map reads
#    1.00. Both were passing on all 185 rows. They BRACKET the measurement; they
#    do not PARTITION it. Every smeared map lives in between with no declared
#    reading, and a bracketed number was read as though it were the top of the
#    bracket. Not a destructive average this time — an unlabelled middle. This
#    module labels the middle.
#
#    WHAT IT DOES. Takes the perfect map for the SAME scenes the row was
#    measured on, blurs it by each radius on a ladder, reads each through the
#    real `reform.read`, and inverts the row's own number against that ladder.
#    The answer is "this map scores what a perfect wireframe scores when it is
#    blurred by N pixels".
#
#    MEASURED ON THE ROW'S OWN SCENES, exactly like `reform.calibration` and
#    for its stated reason: a control that only runs in the suite proves the
#    code was right on fixture data; a control carried in the row proves it was
#    right on THIS scene. It also removes every question a precomputed
#    per-figure table would have raised — no cache key, no frozen seed set, no
#    drift between the table and the scenes actually being read.
#
#    IT IS A SCALE, NOT A NEW TEST. `smear_px` is a monotone re-expression of
#    `reform` and carries no independent information. It cannot be significant,
#    it is not in `analysis.SECONDARY_FAMILY`, and `docs/ANALYSIS_PLAN.md` lists
#    it as EXPLORATORY. It exists because +0.77 is unreadable by eye and "four
#    pixels of smear on a three pixel stroke" is not.
#
#    BLUR IS ONE FAMILY OF WRONG MAPS, NOT THE ONLY ONE. A map with four bright
#    strokes and eight dead ones is not a blur and this scale would still hand
#    back a number for it. That is why the same inversion is run against
#    `reform_fidelity`, which fails differently: if a map really is a blur the
#    two agree, and if they diverge it is wrong in some other way. The
#    disagreement is reported. A single number here with no way to fail would
#    be the same mistake one level down.
#
#    PIXELS ARE THE UNIT, and that is not a hard limit smuggled in. The thing
#    being measured is a pixel map; its grain is the medium's own, not a
#    threshold chosen for convenience. The reading is ALSO returned in stroke
#    widths, which is the scale that actually decides whether a picture
#    re-formed, and that one is derived from the scene rather than declared.
#  User intention (Andrew 2026-07-30):
#    "What you just said does not fit the mask I am watching." Then: "Then lets
#    correct this."
# ============================================================================
from __future__ import annotations

import numpy as np

from spot.reform import extent, read, reformed_map

# THE LADDER, IN PIXELS. Dense where the answer lives and sparse where it does
# not: a 2-4 px stroke means everything interesting happens between 0 and 8,
# and past ~16 px the figure is gone and the exact number stops meaning
# anything. Integer radii because the box blur below is integer — see the
# header on why pixels are the honest unit here.
BLUR_RADII = (0, 1, 2, 3, 4, 6, 8, 12, 16, 24)

# Passes of the box kernel. Three is the standard box-blur approximation to a
# gaussian and is where the error stops falling fast; one pass leaves a square
# kernel whose corners read differently along a diagonal stroke than along an
# axis-aligned one, which would make the ladder depend on figure orientation.
BLUR_PASSES = 3

# HOW MUCH THE LADDER MUST FALL BETWEEN TWO RUNGS FOR THE GAP TO BE READABLE,
# as a fraction of that ladder's own full range.
#
# Past a certain radius the figure is gone and the ladder flattens: hypercube5
# at 66% coverage reads 0.2333 at 16 px and 0.2346 at 24 px, which is a RISE of
# 0.0013 — noise, not signal, and the only non-monotone step measured on any
# figure. Interpolating inside a flat stretch turns a 0.001 wobble into eight
# pixels of reported difference. That is false precision, which is the same
# disease as the unlabelled middle: a number that looks like a measurement and
# is not.
#
# So the scale REFUSES there instead. A fraction of the range rather than a
# fixed value, because the range differs by figure — the ladder decides its own
# floor and no constant here has to be right for every canvas.
MIN_READABLE_FALL = 0.02


def blur(a: np.ndarray, radius: int) -> np.ndarray:
    """Separable box blur, `BLUR_PASSES` passes. Radius 0 is the identity.

    Edges are extended rather than zero-padded. Zero padding would darken the
    border of the canvas, and the extent box can touch it — that would put a
    gradient into the map that the model never produced and the ladder would
    measure the padding.
    """
    out = np.asarray(a, dtype=np.float64)
    r = int(radius)
    if r <= 0:
        return out.copy()
    k = 2 * r + 1
    for _ in range(BLUR_PASSES):
        c = np.cumsum(np.pad(out, ((0, 0), (r + 1, r)), mode="edge"), axis=1)
        out = (c[:, k:] - c[:, :-k]) / k
        c = np.cumsum(np.pad(out, ((r + 1, r), (0, 0)), mode="edge"), axis=0)
        out = (c[k:, :] - c[:-k, :]) / k
    return out


def blurred_map(zones: np.ndarray, radius: int) -> np.ndarray:
    """The PERFECT re-formation, blurred. The map the ladder is built from.

    No rescaling afterwards, deliberately. Both readings this feeds are
    invariant to scale and offset — AUC is a rank statistic and fidelity is a
    correlation — so normalising would be a step that cannot change the answer,
    and a step that cannot change the answer is a step that can only hide one.
    """
    return blur(reformed_map(zones), radius)


def ladder(zones_list: list, radii=BLUR_RADII) -> dict:
    """What `reform` and `reform_fidelity` read for a blurred perfect map.

    Averaged over the same scenes the row was measured on, through the same
    `reform.read` those numbers came from — so the ladder and the value being
    inverted cannot have been produced by different code.
    """
    zs = [np.asarray(z) for z in zones_list if extent(np.asarray(z)).any()]
    if not zs:
        return {"radii": (), "reform": (), "fidelity": ()}
    ref, fid = [], []
    for r in radii:
        reads = [d for d in (read(blurred_map(z, r), z) for z in zs)
                 if d is not None]
        if not reads:
            return {"radii": (), "reform": (), "fidelity": ()}
        ref.append(float(np.mean([d["reform"] for d in reads])))
        fid.append(float(np.mean([d["reform_fidelity"] for d in reads])))
    return {"radii": tuple(int(r) for r in radii),
            "reform": tuple(round(v, 4) for v in ref),
            "fidelity": tuple(round(v, 4) for v in fid)}


def _monotone(values) -> tuple:
    """A non-increasing version of the ladder, by running minimum.

    The ladder falls with radius by construction and has been measured
    non-increasing for all six figures. This guards the case anyway, because an
    inversion against a ladder that rises somewhere is ambiguous — two radii
    give one value — and it would return whichever the loop met first. A
    running minimum makes the answer the SHARPEST radius consistent with the
    value, which is the conservative direction: it never reports a map as
    blurrier than it can be shown to be.
    """
    out, lo = [], float("inf")
    for v in values:
        lo = min(lo, float(v))
        out.append(lo)
    return tuple(out)


def invert(value, radii, values) -> dict:
    """The radius whose ladder value matches `value`. Continuous, not snapped.

    LINEAR BETWEEN RUNGS, NOT NEAREST RUNG. Snapping to the nearest measured
    radius would report a smooth change in the map as a staircase, and would
    make a 3.4 px map and a 2.6 px map both "3 px" while the difference between
    them is the whole question. Nothing here is done in chunks.

    Returns `px: None` rather than a number when the value falls off the end of
    the ladder, with `saturated` saying which end. A map worse than the widest
    blur measured is not "24 px" — it is off the scale, and a number that
    pretends otherwise is exactly the kind this module exists to remove.
    """
    if value is None or not radii or not values:
        return {"px": None, "saturated": None}
    v = float(value)
    xs = [float(r) for r in radii]
    ys = _monotone(values)
    if v >= ys[0]:
        # Sharper than the unblurred perfect map. Only the perfect map itself
        # should land here, and it lands exactly on 0.
        return {"px": 0.0, "saturated": None}
    if v <= ys[-1]:
        return {"px": None, "saturated": "beyond"}
    floor = MIN_READABLE_FALL * (ys[0] - ys[-1])
    for i in range(len(ys) - 1):
        hi, lo = ys[i], ys[i + 1]
        if hi >= v > lo:
            span = hi - lo
            # THE SCALE REFUSES WHERE IT CANNOT DISCRIMINATE. Two rungs that
            # differ by less than the floor are the same reading, and dividing
            # by that difference would convert ladder noise into pixels.
            if span < floor:
                return {"px": None, "saturated": "unresolved"}
            return {"px": round(xs[i] + (hi - v) / span
                                * (xs[i + 1] - xs[i]), 2),
                    "saturated": None}
    return {"px": None, "saturated": "beyond"}


_LADDERS: dict = {}


def for_figure(figure: str, scenes: int = 9, cfg=None) -> dict:
    """The ladder for a figure's OWN memorization scenes, cached.

    THIS IS WHAT MAKES OLD ROWS READABLE. `reform` was recorded for 185 rows
    before this scale existed, and those rows are not lost: the scenes they were
    measured on are DETERMINISTIC — `_mem_specs` uses fixed counters — so the
    calibration can be rebuilt exactly and their stored `reform` inverted
    against it. Nothing is re-trained and no model is loaded; only the scene is
    redrawn.

    Cached because a report re-renders after every cell and six ladders is a
    couple of seconds, once.
    """
    key = (figure, int(scenes))
    if key in _LADDERS:
        return _LADDERS[key]
    from spot.config import SpotConfig
    from spot import scene as scene_mod
    from spot.solids import PARTNER
    from spot.train import _mem_specs
    cfg = cfg or SpotConfig()
    specs = _mem_specs(cfg, figure, PARTNER.get(figure, "cube"), int(scenes))
    zs = [scene_mod.build(cfg, **kw)[1] for kw in specs]
    _LADDERS[key] = ladder(zs)
    return _LADDERS[key]


def for_row(row: dict, cfg=None) -> dict:
    """Smear for a row that predates this module. DERIVED, not recorded.

    Returns {} when the row already carries its own reading — a recomputed
    value must never quietly replace a measured one, even if they would agree.
    """
    if row.get("smear_px") is not None or "smear_px" in row:
        return {}
    figure, value = row.get("truth"), row.get("reform")
    if not figure or value is None:
        return {}
    try:
        lad = for_figure(figure, int(row.get("reform_scenes") or 9), cfg)
    except Exception:
        return {}
    a = invert(value, lad["radii"], lad["reform"])
    if a["px"] is None:
        return {"smear_saturated": a["saturated"], "smear_derived": True}
    from spot.config import SpotConfig
    c = cfg or SpotConfig()
    w = 0.5 * (float(getattr(c, "stroke_width_min", 2.0))
               + float(getattr(c, "stroke_width_max", 4.0)))
    return {"smear_px": a["px"], "smear_stroke_widths": round(a["px"] / w, 2),
            # FLAGGED AS DERIVED wherever it travels. A number rebuilt from a
            # stored value and a redrawn scene is weaker evidence than one
            # measured beside the map it describes, and the row should say so.
            "smear_derived": True}


def measure(reform_value, fidelity_value, zones_list,
            stroke_px: float | None = None, lad: dict | None = None,
            prefix: str = "smear") -> dict:
    """The row's smear fields. Cheap enough to run beside the endpoints.

    Cost is `len(BLUR_RADII)` extra `reform.read` calls per scene — ten AUCs
    over a few thousand pixels. `average_registered` in the same block runs a
    coarse-to-fine offset search over ~58 offsets per scene per scale variant,
    so this is a rounding error next to the measurement it explains.

    `lad` LETS ONE LADDER SERVE BOTH READINGS. Exact and registered reform are
    the same question asked of the same scenes, so they inverted against the
    same calibration — recomputing it would double the cost to reproduce a
    number already in hand, and would leave two ladders that could drift.
    `prefix` names the second set of fields.
    """
    lad = ladder(zones_list) if lad is None else lad
    a = invert(reform_value, lad["radii"], lad["reform"])
    b = invert(fidelity_value, lad["radii"], lad["fidelity"])
    P = prefix
    out = {
        P + "_px": a["px"],
        P + "_saturated": a["saturated"],
        # THE SAME INVERSION THROUGH A READING THAT FAILS DIFFERENTLY. AUC says
        # the strokes outrank the holes; fidelity says by how much and how
        # evenly. A real blur moves both together. A map that is bright on some
        # strokes and dead on others moves them apart, and then neither number
        # is a smear radius and the row should say so rather than pick one.
        P + "_px_fidelity": b["px"],
        # fidelity minus AUC. NEAR ZERO MEANS THE MAP REALLY IS A BLUR and the
        # reading can be taken at face value. Measured on a map with half the
        # strokes killed — bright on six edges, dead on six — AUC reads 9.1 px
        # and fidelity 2.4 px, a disagreement of -6.7: patchiness drags the
        # rank statistic far more than the correlation, so a LARGE NEGATIVE
        # number is the signature of a map that is not smeared but incomplete.
        # None when either end is off the scale, because a difference against a
        # missing number is not a small disagreement, it is no measurement.
        P + "_disagreement_px": (
            None if a["px"] is None or b["px"] is None
            else round(b["px"] - a["px"], 2)),
        # THE LADDER TRAVELS WITH THE ROW. It is six floats and it makes the
        # row self-describing: the reading can be re-derived, or re-inverted
        # later against a different value, without re-rendering the scene. A
        # scale whose calibration is not in the record is a scale that cannot
        # be checked.
        P + "_ladder_px": lad["radii"],
        P + "_ladder_reform": lad["reform"],
    }
    # IN STROKE WIDTHS — the reading that actually answers the question.
    # "Four pixels of smear" means nothing until it is set against how wide a
    # line is; on a 2 px stroke it is a blob and on a 12 px stroke it is sharp.
    # Derived from the scene rather than declared, so no threshold in this
    # project has to name a pixel count.
    if stroke_px:
        w = float(stroke_px)
        out[P + "_stroke_widths"] = (
            None if a["px"] is None else round(a["px"] / w, 2))
        # The disagreement in the same unit, so nothing downstream has to
        # reconstruct the stroke width to decide whether it is a large one.
        out[P + "_disagreement_widths"] = (
            None if out[P + "_disagreement_px"] is None
            else round(out[P + "_disagreement_px"] / w, 2))
    return out
