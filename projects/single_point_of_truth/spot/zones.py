# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/zones.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/zones.py
#  Used by   : train.py (the only evaluation), gui.py, tests.
#  Uses      : numpy; spot/scene.py.
#  Description:
#    THE ONLY MEASUREMENTS. Two things, read off four zones.
#
#    1. finds_image — CAN IT POINT AT THE FIGURE.
#       AUC of the pixel score, LABEL pixels against everything else. 0.5 is
#       chance by construction.
#
#       IT IS ALWAYS REPORTED BESIDE AN UNTRAINED CONTROL. An untrained network
#       of the same architecture is not at 0.5: it responds to whatever pixel
#       statistics the figure happens to have, and it measured 0.523 on one
#       figure and 0.452 on another with a spread of 0.07 across seeds. Without
#       that control a trained 0.51 reads as "learning" when it is a fresh net,
#       and it did — a whole grid was read that way on 2026-07-26. The trained
#       number alone is not evidence. See train.py:_untrained_baseline.
#
#    2. solid_separation — DOES IT GIVE DIFFERENT FIGURES DIFFERENT VALUES.
#       Fraction of score variance explained by WHICH SOLID a pixel belongs to,
#       against a shuffled-identity null, minus the same quantity on an
#       untrained net. Colour never enters it.
#
#    THE FOUR LEVELS, reported separately because the ORDER is the finding:
#       void_score      the random field
#       pattern_score   the set-pattern surface
#       partner_score   the OTHER solid's strokes
#       label_score     the truth solid's strokes
#
#    label > partner > pattern > void is a model that has separated the figure
#    from a different figure, from a surface, and from noise — in that order.
#
#    label_minus_partner IS THE FINDING. Both are strokes: same colour
#    distribution, same width, same total line length, and the shortcut audit
#    puts every cheap statistic separating them between 0.458 and 0.547. If
#    that gap opens, nothing except the ARRANGEMENT of the lines can have
#    opened it. If the model has only learned "a line is truth", label and
#    partner sit on top of each other — and a single positive-versus-negative
#    number could never have shown the difference.
#  User intention (Andrew 2026-07-26):
#    "This will give us known points of complexity ... clear and concise data
#    on what happens up to memorization and then what and how it evolves as it
#    trains further."
# ============================================================================
from __future__ import annotations

import numpy as np

from spot.scene import LABEL, PARTNER, PATTERN, VOID


def auc(pos: np.ndarray, neg: np.ndarray) -> float:
    """P(a random label pixel outscores a random non-label pixel).

    TIES ARE AVERAGED. Without it, `np.argsort(np.argsort(x))` invents a strict
    order out of equal values, so a FLAT map — the purest possible "I have
    learned nothing" — returns whatever that arbitrary permutation happened to
    produce instead of 0.5. grade.py already carries this exact fix and the
    comment explaining that a bouncer once scored +1.00 because of it; this
    function had the same defect and had simply never been fed a constant.

    spot/reform.py feeds it one deliberately: its location-only control is
    +1 across the whole extent by construction, and that control has to read
    exactly 0.00 or the measurement it calibrates means nothing. Fixed
    2026-07-30 while restoring reform.
    """
    if len(pos) == 0 or len(neg) == 0:
        return 0.5
    x = np.concatenate([pos, neg])
    order = np.argsort(x, kind="mergesort")
    sx = x[order]
    # VECTORISED tie-averaging. A python loop here would run over every pixel
    # of a 384x384 map on every scene of every rung; this is the same result in
    # array operations. For the run of equal values starting at sorted position
    # s with length c, the 1-based ranks are s+1 .. s+c and their mean is
    # s + (c+1)/2.
    first = np.empty(len(sx), dtype=bool)
    first[0] = True
    np.not_equal(sx[1:], sx[:-1], out=first[1:])
    grp = np.cumsum(first) - 1
    counts = np.bincount(grp)
    starts = np.concatenate(([0], np.cumsum(counts)[:-1]))
    r = np.empty(len(x), dtype=np.float64)
    r[order] = (starts + (counts + 1) / 2.0)[grp]
    n1, n0 = len(pos), len(neg)
    return float((r[:n1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def read(pmap: np.ndarray, zones: np.ndarray) -> dict:
    """The four zone scores and the one AUC, for a single scene.

    A zone that is not present in this scene reports 0.0 and contributes
    nothing to the AUC — a training canvas has no pattern and no partner, and
    inventing a number for an absent region would put a constant into the
    average that looks like a measurement.
    """
    p = np.asarray(pmap).reshape(-1)
    z = np.asarray(zones).reshape(-1)
    lab = p[z == LABEL]
    par = p[z == PARTNER]
    pat = p[z == PATTERN]
    vod = p[z == VOID]
    rest = [a for a in (par, pat, vod) if a.size]
    return {
        "label_score": float(lab.mean()) if lab.size else 0.0,
        "partner_score": float(par.mean()) if par.size else 0.0,
        "pattern_score": float(pat.mean()) if pat.size else 0.0,
        "void_score": float(vod.mean()) if vod.size else 0.0,
        "finds_image": auc(lab, np.concatenate(rest)) if rest else 0.5,
        # PRESENCE, carried alongside so `average` can tell "this zone scored
        # zero" from "this zone was not in the scene". Without it a training
        # canvas — which has no pattern and no partner — reported
        # label_minus_partner as label_score minus a placeholder 0.0, a gap
        # against a region that was never there. It read like a measurement.
        "_has_partner": 1.0 if par.size else 0.0,
        "_has_pattern": 1.0 if pat.size else 0.0,
        "_has_void": 1.0 if vod.size else 0.0,
    }


def average(reports: list) -> dict:
    """Mean over scenes, plus the gaps that make the ORDER readable.

    A gap is emitted ONLY if both of its zones were actually present in the
    scenes averaged. A memorization scene has no pattern and no partner, so it
    reports four scores and no gaps rather than gaps against nothing.
    """
    if not reports:
        return {}
    out = {k: float(np.mean([r[k] for r in reports])) for k in reports[0]}
    has_par = out.pop("_has_partner", 0.0) > 0.5
    has_pat = out.pop("_has_pattern", 0.0) > 0.5
    has_void = out.pop("_has_void", 0.0) > 0.5
    if not has_par:
        out.pop("partner_score", None)
    if not has_pat:
        out.pop("pattern_score", None)
    # THE decisive one: strokes that are truth against strokes that are not.
    if has_par:
        out["label_minus_partner"] = out["label_score"] - out["partner_score"]
    if has_pat:
        out["label_minus_pattern"] = out["label_score"] - out["pattern_score"]
    if has_par and has_pat:
        out["partner_minus_pattern"] = (out["partner_score"]
                                        - out["pattern_score"])
    if has_pat and has_void:
        out["pattern_minus_void"] = out["pattern_score"] - out["void_score"]
    if has_void:
        out["label_minus_void"] = out["label_score"] - out["void_score"]
    return {k: round(v, 4) for k, v in out.items()}


def false_alarm_ratio(mem_report: dict, test_report: dict,
                      min_range: float = 0.05):
    """Unseen-stroke response divided by the model's demonstrated own range.

    Keeping the equation here lets the trained result and its deterministic
    endpoint controls pass through exactly the same measurement code.
    """
    own_range = (mem_report.get("label_score", 0.0)
                 - mem_report.get("void_score", 0.0))
    gap = test_report.get("partner_minus_pattern")
    if gap is None or own_range <= min_range:
        return None
    return round(float(gap) / float(own_range), 4)


def false_alarm_calibration(mem_zones: list, test_zones: list) -> dict:
    """Known endpoints for the false-alarm measurement, independent of a net.

    The generic-edge map marks every stroke positive and must read 1.  The
    identity-specific map marks only LABEL positive; because the test contains
    no LABEL, it must read 0.  These calibrate the scene and equation.  A
    learned segment is an experimental result, not a promised endpoint.
    """
    def reports(zones_list, edge_map):
        return average([read(edge_map(z), z) for z in zones_list])

    def generic_edge(z):
        return np.where((z == LABEL) | (z == PARTNER), 1.0, -1.0)

    def identity_only(z):
        return np.where(z == LABEL, 1.0, -1.0)

    edge = false_alarm_ratio(
        reports(mem_zones, generic_edge), reports(test_zones, generic_edge))
    specific = false_alarm_ratio(
        reports(mem_zones, identity_only), reports(test_zones, identity_only))
    return {
        "control_edge_false_alarm_ratio": edge,
        "control_specific_false_alarm_ratio": specific,
    }


def solid_separation(pmaps: list, ids: list, permutations: int = 199,
                     seed: int = 12345) -> dict:
    """How much of the score variance is explained by WHICH SOLID a pixel is.

    `pmaps` and `ids` are matched lists: for each scene, the pixel scores of
    the figure's own pixels and the name of the solid they belong to. Several
    scenes per solid, several solids.

    eta2 against a SHUFFLED-IDENTITY null. The null matters because with few
    solids and many pixels, some variance is explained by identity purely by
    chance; shuffling the labels on the same numbers measures how much.
    """
    groups: dict = {}
    for vals, oid in zip(pmaps, ids):
        if len(vals):
            groups.setdefault(oid, []).append(float(np.mean(vals)))
    groups = {k: v for k, v in groups.items() if len(v) >= 2}
    if len(groups) < 2:
        return {"solid_separation": None, "solid_separation_p": None}

    flat, labels = [], []
    for k, v in groups.items():
        flat += v
        labels += [k] * len(v)
    flat = np.asarray(flat, dtype=np.float64)
    grand = float(flat.mean())
    total = float(((flat - grand) ** 2).sum())
    if total < 1e-12:
        return {"solid_separation": 0.0, "solid_separation_p": 1.0}

    def eta2(labs):
        b = 0.0
        arr = np.asarray(labs)
        for k in set(labs):
            g = flat[arr == k]
            b += len(g) * (float(g.mean()) - grand) ** 2
        return b / total

    obs = eta2(labels)
    rng = np.random.default_rng(seed)
    null = []
    for _ in range(permutations):
        sh = labels[:]
        rng.shuffle(sh)
        null.append(eta2(sh))
    null = np.asarray(null)
    # Phipson-Smyth: a Monte-Carlo p can never honestly read exactly zero
    p = (1 + int((null >= obs).sum())) / (1 + permutations)
    return {"solid_separation": round(float(obs - null.mean()), 4),
            "solid_separation_p": round(float(p), 4),
            "solid_separation_null": round(float(null.mean()), 4)}
