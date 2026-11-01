# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/grade.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/grade.py
#  Used by   : train.py (the third measurement), report.py, gui.py, tests.
#  Uses      : numpy; spot/solids.py.
#  Description:
#    IS IT A RULER, OR JUST A BOUNCER.
#
#    The premise says the model becomes a MEASURE OF DIFFERENCE from its one
#    image — that things which are not the truth should be scored by HOW FAR
#    they are from it. Everything measured before this asked yes-or-no
#    questions: can it find its figure, does it leak onto an unseen one. A model
#    that answers "not you" to a near-identical shape and to a wildly different
#    one, with equal force, passes both and fails the premise.
#
#    So this asks the ordered question: does the score fall off IN STEP WITH the
#    distance?
#
#    NOBODY DEFINES "DIFFERENT" — THE PICTURES DO. The distance between two
#    shapes is measured from their own rendered wireframes, averaged over many
#    orientations, as a rotation-free radial ink profile. This matters more than
#    it sounds. The obvious human answer was "count edges", and it is WRONG
#    here: measured, a cube's nearest neighbour is the icosahedron at 2.19 while
#    the octahedron sits at 5.52 — even though cube and octahedron have
#    identical edge counts. A stick built on edge count would have measured the
#    model against a ruler that disagreed with the pixels, and a real result
#    would have read as a failure.
#
#    WHAT THE NUMBER MEANS
#       +1   scores fall off exactly with distance: a ruler
#        0   no ordering at all: a bouncer, or noise
#       -1   ordered BACKWARDS — near shapes scored lower than far ones, a
#            failure mode no previous measurement here could have seen
#
#    TIES ARE AVERAGED, and that is not a detail. The first version of this
#    ranked without handling ties, so a model returning the SAME score for every
#    shape — the purest possible bouncer — scored +1.00 on one truth, because
#    the tie-breaking invented an ordering out of nothing. It is guarded by a
#    test now.
#
#    THE NULL SHUFFLES SHAPE IDENTITY, not scores: it asks "how well would this
#    correlation do if the distances belonged to different shapes". With only
#    the four unseen platonic solids there are 4! = 24 relabelings, so the
#    smallest reachable p was 0.04 and even a perfect ruler could not beat it.
#    That is why spot/solids.PROBES exists — twelve prisms and antiprisms, never
#    trained on in any role, purely to give this measurement enough points.
#  User intention (Andrew 2026-07-26):
#    "can you think of a stick like that" — after correctly rejecting the
#    version where I picked what "different" meant and then checked whether the
#    model agreed with me.
# ============================================================================
from __future__ import annotations

import numpy as np

from spot import solids as sol_mod

# Bins in the radial ink profile. 16 is enough to separate all five platonic
# solids by a factor of 4.8 between the closest and furthest pair, and coarse
# enough that it is describing the figure rather than one rasterisation of it.
_BINS = 16
_SIG_SAMPLES = 40
_SIG_SIZE = 96

_SIG: dict = {}


def signature(name: str) -> np.ndarray:
    """A rotation-free description of how a shape's wireframe puts ink down.

    Radial profile: centre the drawn strokes, normalise their extent, and
    histogram how far each inked pixel sits from the middle. Rotating the solid
    does not change it, which is required — the scene draws every figure at a
    uniformly random 3D orientation, so any distance that moved with rotation
    would be measuring the draw and not the shape.
    """
    if name in _SIG:
        return _SIG[name]
    acc = []
    for i in range(_SIG_SAMPLES):
        rot = sol_mod.random_rotation(np.random.default_rng(7000 + i),
                                      sol_mod.orientation_dimension(name))
        pts, edges = sol_mod.project(
            name, rot, _SIG_SIZE, 0.80,
            ink_px=sol_mod.pair_ink_px(name, name, _SIG_SIZE, 0.80))
        m = sol_mod.stroke_mask(pts, edges, _SIG_SIZE, 3.0)
        ys, xs = np.where(m)
        if not len(ys):
            continue
        r = np.hypot(ys - ys.mean(), xs - xs.mean())
        r = r / (r.max() or 1.0)
        h, _e = np.histogram(r, bins=_BINS, range=(0.0, 1.0), density=True)
        acc.append(h)
    _SIG[name] = np.mean(acc, axis=0) if acc else np.zeros(_BINS)
    return _SIG[name]


def distance(a: str, b: str) -> float:
    """How different two shapes LOOK. Symmetric, zero on the diagonal."""
    return float(np.abs(signature(a) - signature(b)).sum())


def _ranks(x) -> np.ndarray:
    """Ranks with TIES AVERAGED.

    Without this, a constant input produces an arbitrary strict ordering and a
    bouncer scores a perfect correlation. That is not hypothetical — it is what
    the first version of this file did, and the validation caught it.
    """
    x = np.asarray(x, dtype=float)
    order = np.argsort(x)
    r = np.empty(len(x), dtype=float)
    r[order] = np.arange(len(x), dtype=float)
    i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and x[order[j + 1]] == x[order[i]]:
            j += 1
        if j > i:
            r[order[i:j + 1]] = r[order[i:j + 1]].mean()
        i = j + 1
    return r


def ordered_grade(distances, values, permutations: int = 499,
                  seed: int = 3) -> dict:
    """Does score fall as an explicitly measured distance rises?

    This is the common ruler used when the observations themselves already
    carry a distance.  Shape identity needs the grouped permutation in
    :func:`grade`, but angle observations are individual rendered scenes and
    can be shuffled directly.
    """
    d = np.asarray(distances, dtype=float)
    vals = np.asarray(values, dtype=float)
    keep = np.isfinite(d) & np.isfinite(vals)
    d, vals = d[keep], vals[keep]
    if len(d) < 3 or d.std() < 1e-9 or vals.std() < 1e-9:
        return {"grade": 0.0, "grade_p": 1.0, "grade_points": int(len(d))}

    obs = -float(np.corrcoef(_ranks(d), _ranks(vals))[0, 1])
    rng = np.random.default_rng(seed)
    null = []
    for _ in range(int(permutations)):
        dd = rng.permutation(d)
        null.append(
            -float(np.corrcoef(_ranks(dd), _ranks(vals))[0, 1])
            if dd.std() > 1e-9 else 0.0)
    null = np.asarray(null)
    p = (1 + int((null >= obs).sum())) / (1 + len(null))
    return {"grade": round(float(obs - null.mean()), 4),
            "grade_p": round(float(p), 4),
            "grade_points": int(len(d))}


def grade(truth: str, observations: list, permutations: int = 499,
          seed: int = 3) -> dict:
    """Does the score fall off with distance from the truth?

    `observations` is [(shape_name, score), ...] over MANY scenes — several per
    shape. Per-scene rather than per-shape averages on purpose: aggregating to
    one number per shape throws away the spread that says whether an ordering is
    solid or a coincidence of four points.
    """
    if not observations:
        return {"grade": None, "grade_p": None, "grade_shapes": 0}
    shapes = [s for s, _v in observations]
    vals = np.asarray([v for _s, v in observations], dtype=float)
    uniq = sorted(set(shapes))
    if len(uniq) < 3 or vals.std() < 1e-9:
        # fewer than three distinct shapes cannot show an ordering, and a model
        # with no spread has nothing to order. Reporting a number either way
        # would be reporting the tie-breaking.
        return {"grade": 0.0, "grade_p": 1.0, "grade_shapes": len(uniq)}

    d = np.asarray([distance(truth, s) for s in shapes], dtype=float)
    if d.std() < 1e-9:
        return {"grade": 0.0, "grade_p": 1.0, "grade_shapes": len(uniq)}

    rv = _ranks(vals)
    # NEGATED: a ruler scores DISTANT shapes LOWER, so score falling as distance
    # rises is the positive result.
    obs = -float(np.corrcoef(_ranks(d), rv)[0, 1])

    rng = np.random.default_rng(seed)
    null = []
    for _ in range(permutations):
        swap = dict(zip(uniq, rng.permutation(uniq)))
        dd = np.asarray([distance(truth, swap[s]) for s in shapes], dtype=float)
        null.append(-float(np.corrcoef(_ranks(dd), rv)[0, 1])
                    if dd.std() > 1e-9 else 0.0)
    null = np.asarray(null)
    # Phipson-Smyth: a Monte-Carlo p can never honestly read exactly zero
    p = (1 + int((null >= obs).sum())) / (1 + permutations)
    return {"grade": round(float(obs - null.mean()), 4),
            "grade_p": round(float(p), 4),
            "grade_shapes": len(uniq)}


def test_shapes(truth: str, partner: str | None = None) -> list:
    """Everything this model has never met, plus every probe.

    ONLY THE TRUTH IS EXCLUDED NOW. It used to exclude the partner as well,
    because the partner was shown as a training NEGATIVE and a figure the model
    had been trained against is not unseen. There are no partners and no figure
    negatives — every negative is void — so the only figure this model has met
    is its own.

    `partner` is accepted and ignored so stored specs and older call sites do
    not have to be rewritten to say nothing.

    Twenty-two ladder figures plus twelve probes is 34 shapes, and the
    permutation null needs that count: with only the four unseen platonic
    solids there were 4! = 24 relabelings, so the smallest reachable p was 0.04
    and a perfect ruler could not have beaten it.
    """
    del partner
    unseen = [s for s in sol_mod.ALL_FIGURES if s != truth]
    return unseen + list(sol_mod.PROBES)


# ---------------------------------------------------------------------------
#  THE CROSSOVER — where the ruler changes sign, as a number
#
#  WHY THIS EXISTS. v8 reported the shape ruler pooled across three surface
#  bands and called it null: mean -0.009, t -1.0, 2 of 96 cells under p=0.05.
#  Split by band the same 96 cells read +0.113 at medium (t +5.9, 14 cells)
#  and -0.103 at fine (t -6.2). The ruler works on a coarse surface and runs
#  BACKWARDS on a fine one, and the average of those two is nothing.
#
#  So the question is no longer "is there a ruler". It is "where does it
#  invert", and that is a number with units: the rendered surface period, in
#  pixels, at which the grade passes through zero. v8 brackets it between 19.9
#  and 9.4 px against strokes of 2-4 px. This locates it.
#
#  LINEAR IN LOG PERIOD, because the axis is log-spaced and because a spatial
#  frequency effect has no reason to be linear in raw pixels. The crossing is
#  taken between the two rungs that actually straddle zero rather than from a
#  fit to the whole curve: a fit would let the far wings, where the grade has
#  saturated, drag the estimate of a point they say nothing about.
# ---------------------------------------------------------------------------

def crossover(periods_px, grades) -> dict:
    """Where the grade crosses zero, in rendered pixels.

    `periods_px` and `grades` are matched and ordered by period. Returns the
    crossing, the bracket it was found in, and how many sign changes the curve
    had — more than one means the curve is not the monotone thing this summary
    assumes, and the number should not be read as if it were.
    """
    import math
    pts = [(float(p), float(g)) for p, g in zip(periods_px, grades)
           if p is not None and g is not None and p > 0]
    pts.sort()
    if len(pts) < 2:
        return {"grade_crossover_px": None, "grade_crossings": 0,
                "grade_crossover_low_px": None,
                "grade_crossover_high_px": None}
    crossings = []
    for (p0, g0), (p1, g1) in zip(pts, pts[1:]):
        if g0 == 0.0:
            crossings.append((p0, p0, p0))
        elif (g0 < 0.0) != (g1 < 0.0):
            # linear interpolation in log period
            t = -g0 / (g1 - g0)
            lp = math.log(p0) + t * (math.log(p1) - math.log(p0))
            crossings.append((math.exp(lp), p0, p1))
    if not crossings:
        return {"grade_crossover_px": None, "grade_crossings": 0,
                "grade_crossover_low_px": None,
                "grade_crossover_high_px": None}
    # THE ONE THAT MATTERS is the rising crossing — surface getting coarser,
    # grade going from negative to positive — because that is the transition
    # v8 found. Extra crossings are reported so a wobbly curve cannot be read
    # as a clean threshold.
    best = crossings[0]
    for c, p0, p1 in crossings:
        i = pts.index((p0, [g for pp, g in pts if pp == p0][0]))
        if i + 1 < len(pts) and pts[i][1] < 0.0 <= pts[i + 1][1]:
            best = (c, p0, p1)
            break
    return {"grade_crossover_px": round(float(best[0]), 3),
            "grade_crossings": len(crossings),
            "grade_crossover_low_px": round(float(best[1]), 3),
            "grade_crossover_high_px": round(float(best[2]), 3)}
