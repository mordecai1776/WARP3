# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/expressible.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/expressible.py
#  Used by   : motion.py (per-figure size floor and the trained band),
#              scene.py (via motion), report.py, gui.py,
#              tests/test_expressible.py, run_expressible.py.
#  Uses      : numpy; spot/{solids,determinism,paths}.
#  Description:
#    THE DUAL — CAPABILITY TO EXPRESS THE FORM IN THE PIXEL FIELD, READ FROM
#    BELOW AND FROM ABOVE.
#
#    TWO ARMS, TWO DERIVATIONS, AND THEY MEET. Neither is the other's mirror
#    and neither is a rescaling of the other; they are limited by different
#    things and they are computed from different facts.
#
#      BOTTOM-UP   `express`. MEASURED, by rasterising. At small sizes the grid
#                  cannot carry the form — a cube and an octahedron are the same
#                  handful of pixels — and capability climbs as pixels are
#                  added. Limited by the GRID. This is an ACHIEVEMENT: it says
#                  what the raster demonstrably does hold.
#
#      TOP-DOWN    `contain`. DERIVED, in closed form, no raster at all. Once
#                  the figure outgrows the frame the picture holds a FRAGMENT,
#                  and structure that is not in the frame cannot identify
#                  anything. Limited by the FRAME. This is an UPPER BOUND: it
#                  says what could at best still be there.
#
#      THE CROSSING  capability is `min(express, contain)` — the grid has to
#                  carry it AND the frame has to contain it, and whichever is
#                  smaller is the binding one. Below the crossing the grid
#                  binds; above it the frame does. The band between is where the
#                  figure is both fully expressible and fully present.
#
#    A MEASURED ACHIEVEMENT UNDER A DERIVED BOUND IS THE POINT. This project
#    has been burnt once by a scale with two proven endpoints and an unlabelled
#    middle (see spot/smear.py). Bracketing a measurement from above with
#    something computed from the geometry alone is that correction applied one
#    level up: `express` can never legitimately exceed `contain`, and if it
#    does, the measurement is wrong rather than the figure being remarkable.
#
#    NO TRAINED NETWORK IS INVOLVED ANYWHERE IN THIS FILE. Everything here is a
#    property of the figure, the stroke, and the frame. Andrew: "bullshit I can
#    pull that from the math alone."
#
#    ---- THE BOTTOM-UP ARM -----------------------------------------------
#
#    It is Andrew's inverse question, taken literally:
#
#      "At what point could said thing be argued to be another thing with
#       perfect knowledge." (2026-08-02)
#
#    So: draw the figure, draw every other figure on the roster, and take the
#    best case the OTHER figure can make for itself.
#
#        express(f, side) = 1 - mean over f's poses of
#                               max over every rival g and every g pose of
#                                   fine_overlap(mask_f, mask_g)
#
#    MAX over the rival, because "with perfect knowledge" means the rival picks
#    its most favourable orientation. MEAN over the figure's own poses, because
#    the figure does not get to pick — it has to be itself at every angle it is
#    drawn at.
#
#    1.0 means no other figure on the roster can account for this figure's fine
#    structure. 0.0 means some other figure reproduces it, and at that size the
#    drawn thing is not a single point of truth, it is two.
#
#    ---- WHY THE OVERLAP IS WEIGHTED, AND WEIGHTED THE WAY IT IS ----------
#
#    Andrew 2026-08-02: "it has to be weighted to the small deviations of its
#    smallest parts."
#
#    PLAIN IoU IS AN AREA MEASURE AND THE BULK SWAMPS THE DETAIL. A hypercube6
#    puts 192 edges on the canvas; most of that ink is a dense tangle in the
#    middle that a cross6 also produces. The handful of pixels where the two
#    figures actually differ are a rounding error in an area ratio, so plain IoU
#    would report them as nearly the same figure while the thing that tells them
#    apart sat there unweighted.
#
#    So every pixel is weighted by HOW FINE THE STRUCTURE IS THERE:
#
#        w(p) = 1 / (1 + ink within FINE_RADIUS strokes of p)
#
#    An isolated stroke — a thin limb, a single edge standing clear — is worth
#    nearly 1 per pixel. A pixel buried inside a tangle is worth a fraction of
#    that, because a tangle is bulk and bulk is what every dense figure has in
#    common. The weight field is built from the FIGURE'S OWN mask, not the
#    rival's: the question is how much of MY fine structure the rival can
#    reproduce, so the statistic is deliberately asymmetric. The figure does not
#    get to pick which of its parts count.
#
#    AND THE LADDER IS ANCHORED ON THE SMALLEST PARTS TOO. Each figure's
#    CRITICAL SIZE — the size at which its own finest feature is one stroke
#    wide, so two distinct parts merge into one — is measured from the geometry
#    and forced into the ladder as a rung. That is the size where a figure stops
#    being itself, and locating it by luck of a log-spaced grid would be
#    measuring the grid.
#
#    EXTENT-MATCHED, INK RECORDED. Rivals are drawn at the same EXTENT, not the
#    same total line length. Extent is "the same hole" — the thing Andrew named
#    as the wanted similarity — and it is the only matching that survives the
#    whole roster: equalising ink across a 1-edge segment and a 192-edge
#    hypercube6 drives every figure but the sparsest into `solids.project`'s
#    frame clamp, which silently un-equalises them again. Ink per figure per
#    size is recorded in the table instead, so the edge-count base stays
#    declared and visible rather than being forced and lost.
#
#    BOTH FIGURES ARE CENTRED IN THE FRAME, ALWAYS. An earlier version let the
#    window wander over the figure's box on the far arm, so two fragments were
#    compared at independent offsets — and two 3 px strokes at unrelated
#    positions essentially never overlap, so the statistic read 0.98 at eight
#    times the frame and was measuring POSITION rather than form. Placement is a
#    nuisance field everywhere else in this experiment and it is one here.
#
#    ---- THE TOP-DOWN ARM ------------------------------------------------
#
#    A figure larger than the frame is seen through a window, and the window
#    lands somewhere on it. What identifies a polytope is where its edges MEET —
#    a window holding no vertex holds a straight line, and every figure on the
#    ladder has straight lines. So:
#
#        contain(f, side) = E[ fraction of f's projected vertices inside the
#                              window ], over rotations and over placement
#
#    and the placement expectation is EXACT, not sampled. For a window of edge
#    F whose top-left is uniform on [0, S-F] per axis, a vertex at x is inside
#    when that top-left lies in [x-F, x], so
#
#        p(x) = |[x-F, x] intersect [0, S-F]| / (S-F)
#
#    per axis, and the two axes multiply. Below the frame the figure fits whole
#    and this is 1.0 by construction.
#
#    IT IS AN UPPER BOUND AND IS NAMED AS ONE. Having the vertices in frame does
#    not make a figure identifiable; NOT having them makes it unidentifiable.
#    The bound is the honest half of that, and the measured arm says whether the
#    other half holds.
#  User intention (Andrew 2026-08-02):
#    "lets do a dual from a top down and expected bottom up of capability to
#    express in the pixel field."
#    "We will just have one at x and one at 10 x size. as a ratio of course"
#    "add a soft search to infinity ... and if something falls outside of
#    expected account for" / "wait 20 to 100"
#    "lets also hve the pattern continue in 100 to 1000 and in that pattern from
#    10000 and so on ... and fill in the inbetween in a montycarlo pattern"
#    "so a faded monty search" / "to a reasonibal limit in known space from
#    reaserch" / "it has to be weighted to the small devations of its smallest
#    parts."
# ============================================================================
from __future__ import annotations

import hashlib
import json
import math

import numpy as np

from spot import solids as sol_mod
from spot.determinism import counter_rng

# ---------------------------------------------------------------------------
#  THE DECLARED CONSTANTS
#
#  Every one of these is a number somebody chose, so every one is named and
#  argued here rather than appearing inline where it would look derived.
# ---------------------------------------------------------------------------

# THE LINE. Below this the drawn thing could be argued to be something else.
#
# IT WAS 0.5, AND 0.5 IS THE WORST PLACE TO PUT IT. At an overlap of exactly
# half, the rival explains as much of the picture as it fails to explain — the
# point where the argument stops being winnable either way. So the SMALLEST
# SIZE EVERY FIGURE WAS TRAINED AT was, by construction, the most ambiguous
# size it has. Andrew 2026-08-02, after looking at them: "make the smallest
# thing each can train on bigger than what it is."
#
# 0.65 says no other figure on the roster can account for more than about a
# third of this figure's fine structure. The floors it produces are 1.6x to
# 2.5x the old ones across the roster.
#
# WHY NOT HIGHER. Measured on this canvas: at 0.75 the cell24 needs 399 px and
# the hypercube6 414 px, both past the 384 px frame — those two figures would
# have NO trainable band at all. 0.65 is the tightest line every figure on the
# roster can still clear. It is a property of the canvas, not a preference, and
# raising the canvas is what would allow a stricter line.
DISTINCT_FLOOR = 0.65

# THE FINE WEIGHTING — "weighted to the small deviations of its smallest
# parts". Ink is counted within this many stroke widths of a pixel, and the
# pixel's weight is the reciprocal. 2 strokes is the smallest neighbourhood
# that can tell an isolated line from two lines running together, which is
# exactly the distinction "smallest parts" is about; larger radii start
# measuring the figure's overall density instead.
FINE_RADIUS_STROKES = 2.0

# The stroke used for the curve. A stroke width is a property of the raster and
# does not scale with the figure, so it is fixed at the midpoint of the drawn
# range rather than varied — varying it would make the curve a two-dimensional
# thing that answers a question nobody asked. Capped at side/6 exactly as
# motion.stroke_px caps it, so the small end of this curve is the small end the
# scene really draws.
CURVE_STROKE_PX = 3.0

# The fill fraction, matching cfg.solid_fill's default.
CURVE_FILL = 0.80

# HOW MANY WAYS EACH FIGURE IS DRAWN AT EACH RUNG. Own poses is the smaller
# number because the figure is AVERAGED over them; rival poses is the larger
# because the rival is MAXIMISED over them, and a max is the statistic that
# needs the samples. Own poses are the first OWN_POSES of the same list, so
# nothing is rasterised twice.
RIVAL_POSES = 8
OWN_POSES = 3

# NO IN-PLANE SPINS FOR THE RIVAL. THIS WAS TRIED AND MEASURED AND REMOVED.
#
# The idea was that "with perfect knowledge" should let the rival turn its
# fragment to match the figure's, so eight extra in-plane angles were added per
# rival orientation past the frame. Measured, express moved from 0.998 to
# 0.995 — three parts in a thousand — for eight times the rasterisation and
# eight times the comparison, and it stalled the full roster outright at the
# rungs where the figures are densest.
#
# It did nothing because it was never the angle. A random SO(d) draw already
# carries a uniform in-plane component, so eight more of them add coverage the
# base draws had; what the rival actually lacked was POSITION, and that is now
# handled exactly and for free by centring every mask on its own ink centroid
# (see `ink_record`). Named here rather than deleted quietly, so nobody adds it
# back on the same reasoning.
#
# `window_mask` keeps its `spin` argument — it is exact, it costs nothing when
# unused, and a later question about in-plane structure will want it.

# HOW FAR PAST THE FRAME THE MEASURED ARM IS CLAIMED AT ALL.
#
# THE ARMS OVERLAP HERE ON PURPOSE, AND ONLY HERE. Below the frame the figure
# fits whole, both figures are centred at the same extent, and the rival
# comparison is well posed. Past the frame it is a comparison between arbitrary
# CROPS, and finding the rival's best crop is a registration search — measured,
# eight orientations, eight in-plane spins and centroid alignment recovered a
# best overlap of 0.079 where a full search would plainly do far better, so the
# number was not "these are distinguishable", it was "my search did not look
# hard enough". Reporting that as distinctness is precisely the false precision
# spot/smear.py exists to remove.
#
# So the measured arm is claimed to 2x the frame and no further. Between 1x and
# 2x both arms are live, which is what gives the bound check teeth — outside
# that window one arm or the other is the only one being asked. Past 2x the
# curve is the DERIVED arm alone, which is exactly what it was built for, and
# `express` is recorded as null rather than as a number nobody should use.
EXPRESS_TOP_FRAMES = 2.0

# How many rotations the top-down bound is averaged over. Larger than the
# raster arm's because it costs a projection rather than a rasterisation, and
# the vertex spread varies with orientation for every figure above 2D.
CONTAIN_POSES = 24

# How many rotations the finest-feature measurement is taken over. It is a MIN
# over poses — the worst case, the orientation in which the figure's smallest
# part is smallest — so it wants samples for the same reason a max does.
FINEST_POSES = 16

# ---------------------------------------------------------------------------
#  THE BANDS — BAND A IS THE MEASURED READABLE BAND, NOT A RATIO
#
#  Andrew 2026-08-02: "Then change the band. I should not have to tell you
#  things like that."
#
#  IT WAS "the floor to ten times the floor", and the decade was a number I
#  chose and then bolted onto a measurement. Against the real canvas it did not
#  fit: for 21 of the 23 figures ten times the floor ran past the CEILING — past
#  the size where the dual had just finished proving the figure stops being
#  readable — so band A was asking for training at sizes it had itself ruled
#  out. A fixed ratio sitting on top of a measurement is exactly the hard limit
#  this project's adaptive rule exists to remove: the design should make the
#  need for the limit not exist.
#
#  So band A IS the interval the dual computes. Floor from the bottom-up arm,
#  ceiling from the top-down one. Nothing chosen, nothing to outgrow.
#
#      floor --- top  |gap|  2x --- 10x --- 100x --- 1000x --- ...
#      (trained)             (measured, decade by decade, to the horizon)
#
#  THE CANVAS IS THE ONE REAL LIMIT AND IT STAYS. The trained top is
#  min(ceiling, frame): past the frame the picture holds a FRAGMENT, and a
#  positive there would label one edge as the whole figure. That is not an
#  arbitrary cap, it is the raster.
#
#  THE BANDS ARE NOW DIFFERENT WIDTHS PER FIGURE, and that is the finding
#  rather than a defect. A segment is readable across six octaves on this
#  canvas; a hypercube6 across barely one. Every figure gets the same MEASURE —
#  the range over which it is unmistakably itself — and the numbers differ
#  because the figures do. `render` prints the width in octaves so the
#  inequality is visible rather than buried in a config.
#
#  THE MEASURED BANDS FOLLOW, anchored on where training stops. A seam factor
#  of 2 keeps a gap between the two regimes — nothing is ever both trained and
#  held out — then decades outward, which is the shape Andrew asked for: "lets
#  also hve the pattern continue in 100 to 1000 and in that pattern from 10000
#  and so on".
# ---------------------------------------------------------------------------

# The gap between the trained band and the first measured one.
BAND_SEAM = 2.0

# Retained ONLY as the band width for a figure whose ceiling cannot be read at
# all. Not the definition of anything any more, and a figure that needs it is
# reported by `anomalies`.
FALLBACK_BAND_RATIO = 10.0


def measured_bands(top_px: float, decades: int = 1) -> list:
    """The measured bands in pixels, from where training stops: (2x, 10x),
    (10x, 100x), (100x, 1000x), ... `decades` of them."""
    t = float(top_px)
    out = [(t * BAND_SEAM, t * 10.0)]
    for k in range(1, int(decades)):
        out.append((t * 10.0 ** k, t * 10.0 ** (k + 1)))
    return out



# ---------------------------------------------------------------------------
#  THE LADDER — A FADED MONTE-CARLO SEARCH TO THE HORIZON
#
#  Andrew: "fill in the inbetween in a montycarlo pattern" / "so a faded monty
#  search" / "to a reasonibal limit in known space from reaserch".
#
#  FOUR KINDS OF RUNG, and each is there for a different reason.
#
#    NEAR, DENSE, DETERMINISTIC. 2 px to twice the frame, log-spaced. This is
#    where the bottom-up arm rises and where every figure's floor lives, so it
#    is the one stretch that cannot be sampled — a floor located by a random
#    draw would move between runs, and the floor is what the trained band is
#    built on. Determinism is law.
#
#    CRITICAL RUNGS. Each figure's own critical size, where its finest feature
#    is one stroke wide and two distinct parts merge into one. Forced in, not
#    hoped for. That size is a property of the figure and it is where the
#    figure stops being itself; locating it by luck of a log grid would be
#    measuring the grid.
#
#    DECADE ANCHORS. Every decade boundary outward is always measured exactly,
#    so the bands have real endpoints under them rather than interpolations.
#
#    FADED FILL. Between the anchors, log-uniform Monte-Carlo points whose
#    COUNT FADES by decade: FILL_BASE in the first decade past the frame,
#    FILL_FADE as many in the next, and so on. That is what makes a search to
#    infinity cost something finite — resolution follows where the answer is
#    still changing, and a settled answer gets the one point it needs.
#
#  IT STOPS ITSELF. Two conditions, and the FIRST is the real one:
#
#    SETTLED   roster-wide capability has stayed at or below SETTLE_LEVEL for
#              SETTLE_BANDS consecutive decades. The answer is not moving, so
#              there is nothing further out to find. One stubborn figure keeps
#              the whole search alive, which is correct — the search exists to
#              find exactly that figure.
#    THE HORIZON  the largest raster that can exist in known space. Not a
#              chosen number — see HORIZON_PX.
#
#  Nothing is done in chunks: the fade is a continuous geometric weight, the
#  fill is drawn log-uniformly, and the stop is a threshold on a quantity still
#  being measured rather than a fixed rung count.
# ---------------------------------------------------------------------------
LADDER_MIN_PX = 2.0
NEAR_TOP_FRAMES = 2.0
NEAR_RUNGS = 16
# A critical size only earns a rung if a crossing could be near it. Nothing on
# this roster crosses below 16 px, and the readability gate cannot let a floor
# under 14 px through, so rungs below 8 px buy resolution where the answer is
# already known.
CRITICAL_RUNG_MIN_PX = 8.0
# Coarse on purpose — see near_rungs.
CRITICAL_DEDUPE = 0.22
FILL_BASE = 6
FILL_FADE = 0.6
SETTLE_LEVEL = 0.05
SETTLE_BANDS = 2

# THE HORIZON — "a reasonable limit in known space from research" (Andrew
# 2026-08-02). DERIVED FROM PHYSICS, NOT PICKED.
#
# A search to infinity still has to stop somewhere, and stopping at a round
# number somebody liked would be the arbitrary limit this project's adaptive
# principle exists to remove. So the stop is the largest raster that can exist:
#
#     a pixel cannot be smaller than the Planck length, 1.616255e-35 m
#         (CODATA 2022 recommended value)
#     a raster cannot be wider than the observable universe, whose comoving
#         diameter is about 8.8e26 m (~93 Gly)
#
#     8.8e26 / 1.616255e-35  =  5.4e61 pixels along one edge
#
# Past that a size is not large, it is meaningless — there is no space left to
# put the next pixel in. The search runs to there and no further, and getting
# there costs about sixty rungs because the fill has faded to one point per
# decade long before. In practice the settle condition ends it far sooner; the
# horizon is what the settle condition is a shortcut FOR.
PLANCK_LENGTH_M = 1.616255e-35
OBSERVABLE_UNIVERSE_M = 8.8e26
HORIZON_PX = OBSERVABLE_UNIVERSE_M / PLANCK_LENGTH_M      # ~5.4e61

# Bumped when anything in this file changes what the curve MEANS. The table is
# cached to disk, and a cache that outlives its definition is a wrong answer
# delivered quickly — this project has had that failure once already.
#   8 — back to the mask: the anti-aliasing was reverted, so the curve must
#       measure the picture the run draws again.
#   7 — the overlap itself is GREY (min/max), not a thresholded set test. v6
#       computed coverage and then threw it away one line later, so the floors
#       came out identical to v5 and the key change was invisible.
#   6 — the curve measures COVERAGE, because the scene now paints coverage.
#       Anti-aliasing carries the sub-pixel edge position a hard mask threw
#       away, and it is worth about 3x on the floor. A table built under 5
#       describes a rasteriser this program no longer uses.
#   5 — DISTINCT_FLOOR 0.50 -> 0.65, and the trained floor gained a second
#       gate: the figure must also carry enough ink for `reform` to read it.
#       Every floor moves; the segment moves 4 px -> 14 px.
#   4 — the trained band stopped being "floor x 10" and became the MEASURED
#       readable band, floor..min(ceiling, frame). Every table built under 3
#       carries a band that this file would no longer produce.
#   9 — stroke_for, _rotations, window_mask, fine_weights and readable_px REBUILT from this file's own
#       description (BUILD_LOG 2843): git's first copy held stand-ins there - a stroke that was a ratio, rotations
#       keyed on the count, a ten-point edge sketch, a weighting that returned nothing, and a readability gate
#       that did not ask reform. A table built under 8 was built by those stand-ins.
CURVE_VERSION = 9


# ---------------------------------------------------------------------------
#  THE SMALLEST PARTS — measured from the geometry, before any raster
# ---------------------------------------------------------------------------

_FINEST: dict = {}

# WHICH EDGE COUNTS AS "THE SMALLEST PART". A low quantile of projected edge
# length, not the minimum.
#
# THE MINIMUM IS ALWAYS ZERO AND SAYS NOTHING. Every polytope above 2D has, at
# some orientation, an edge pointing almost straight at the viewer, and it
# projects to a point. Taking the smallest edge over enough orientations
# therefore converges to 0 for every figure on the roster, which is a fact
# about orthographic projection rather than about any figure.
#
# The tenth percentile says "a tenth of this figure's edges are shorter than
# this", which is a statement about its fine structure that survives a
# degenerate view.
FINEST_QUANTILE = 0.10


def finest_feature(figure: str, fill: float = CURVE_FILL,
                   seed: int = 271828) -> float:
    """The figure's SMALLEST PART, as a fraction of its own extent.

    The FINEST_QUANTILE-th percentile of projected edge length, pooled over
    orientations. An edge foreshortened toward nothing is a piece of structure
    the raster loses first, so the short end of the edge-length distribution is
    where a figure stops being itself.
    """
    # CACHED. It is a constant of the figure, and it is O(E^2) per pose on a
    # 192-edge hypercube6 — recomputed once per ladder rung and twice more per
    # table row, it was the whole cost of building the table and it stalled the
    # full roster after the curve had already finished.
    ck = (figure, round(float(fill), 6), int(seed))
    if ck in _FINEST:
        return _FINEST[ck]
    d = sol_mod.orientation_dimension(figure)
    rng = counter_rng(int(seed), 7, f"finest-{figure}")
    fracs = []
    for _ in range(FINEST_POSES):
        rot = sol_mod.random_rotation(rng, d)
        pts, e = sol_mod.project(figure, rot, 1000, fill)
        extent = float(np.abs(pts - 500.0).max()) * 2.0 or 1.0
        lengths = np.linalg.norm(pts[e[:, 0]] - pts[e[:, 1]], axis=1)
        if lengths.size:
            fracs.extend((lengths / extent).tolist())
    if not fracs:
        got = 1.0
    else:
        # A FLOOR OF ONE PART IN A MILLION, so a degenerate view cannot make
        # the critical size infinite and stall the ladder. `max(x, 1e-6)` and
        # NOT `x or 1e-6` — the second reads 0.0 as falsy and quietly returns
        # the fallback, which is how the sphere came back as 1.000000 (no fine
        # structure at all) when its true value was zero.
        got = float(max(float(np.quantile(fracs, FINEST_QUANTILE)), 1e-6))
    _FINEST[ck] = got
    return got


_READABLE: dict = {}


def _readable_pose(figure: str, rot, side_px: float, fill: float) -> bool:
    """Whether `reform` can score the figure drawn at this size and pose: inside its own extent box it puts at least
    reform.MIN_PIXELS of stroke AND leaves at least that many pixels of hole (reform.read's presence gate). Drawn as
    the scene draws it - a hard stroke mask at the scene's stroke width for that size."""
    from spot.reform import MIN_PIXELS
    stroke = stroke_for(side_px)
    size = int(math.ceil(float(side_px) + 2.0 * stroke)) + 2
    pts, edges = sol_mod.project(figure, rot, float(side_px), fill)
    pts = np.asarray(pts, dtype=np.float64) + (size - float(side_px)) / 2.0
    ink = sol_mod.stroke_mask(pts, edges, size, stroke)
    ys, xs = np.nonzero(ink)
    if ys.size < MIN_PIXELS:
        return False
    box = ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return int(box.sum()) >= MIN_PIXELS and int(box.size - box.sum()) >= MIN_PIXELS


def _readable_side(figure: str, rot, fill: float) -> float:
    """The smallest size at which this pose is readable: doubled until it is, then halved in between until the
    interval is a hundredth of a pixel wide - the drawing decides, nothing is stepped by a chosen amount."""
    lo, hi = 0.0, 1.0
    while not _readable_pose(figure, rot, hi, fill):
        lo, hi = hi, hi * 2.0
        if hi > 1e6:                       # fault: ok no figure on the roster needs a million pixels; said, not looped
            return float("inf")
    while hi - lo > 0.01:                  # fault: ok a hundredth of a pixel - finer than any raster can show
        mid = (lo + hi) / 2.0
        if _readable_pose(figure, rot, mid, fill):
            hi = mid
        else:
            lo = mid
    return float(hi)


def readable_px(figure: str, fill: float = CURVE_FILL,
                seed: int = 271828) -> float:
    """The smallest size at which the measurement can score the figure at all - its second gate beside distinctness.

    A figure must put enough ink on the canvas for `reform` to score it (reform.MIN_PIXELS of stroke and of hole
    inside its own extent; config.py Version 19: the segment was training from 4 px, four pixels no probe could ever
    read). Measured over FINEST_POSES of the figure's own orientations, and the MEDIAN pose's size is the gate: a
    figure is readable when it is readable as it is usually drawn - one edge-on pose of a segment (a box that is all
    stroke, no hole) would otherwise make it never readable, though reform reads it at every other angle.

    REBUILT 2026-12-09 (BUILD_LOG 2843, closes 2832.6): the copy in git's first commit held a stand-in here (the
    critical size times the number of own poses) that said nothing about whether reform could read the figure.
    """
    ck = (figure, round(float(fill), 6), int(seed))
    if ck in _READABLE:
        return _READABLE[ck]
    sides = [_readable_side(figure, rot, fill) for rot in _rotations(figure, 0.0, FINEST_POSES, seed)]
    got = float(np.median(sides))
    _READABLE[ck] = got
    return got


def critical_px(figure: str, fill: float = CURVE_FILL,
                seed: int = 271828) -> float:
    """The size at which the figure's finest feature is ONE STROKE WIDE.

    Below this, two parts that are distinct in the geometry are one stroke in
    the picture, and the figure has lost a piece of what makes it itself. It is
    forced into the ladder as a rung — see `ladder`.
    """
    return float(CURVE_STROKE_PX / finest_feature(figure, fill, seed))


# ---------------------------------------------------------------------------
#  THE BOTTOM-UP ARM — measured, by rasterising, weighted by fine structure
# ---------------------------------------------------------------------------

def stroke_for(side_px: float) -> float:
    """The stroke width the scene ACTUALLY draws at this size: CURVE_STROKE_PX, never wider than side/6 and never
    under one pixel - exactly motion.stroke_px's cap, so the small end of this curve is the small end the scene
    really draws.

    REBUILT 2026-12-09 (BUILD_LOG 2843, closes 2832.6): the copy in git's first commit held a stand-in here that
    divided the side by the stroke - a ratio, not a width - so every figure was drawn with a stroke sixty times too
    wide at the large rungs and the floors came out wrong (floor_px('cube', 384) 40.7 where the study had 16).
    """
    return max(1.0, min(float(CURVE_STROKE_PX), max(1.0, float(side_px) / 6.0)))


_ROTS: dict = {}


def _rotations(figure: str, side_px: float, n: int, seed: int) -> list:
    """The figure's first `n` orientations - the same list at every size and for every count.

    THE SIZE IS NOT IN THE KEY, ON PURPOSE: the curve must measure size and nothing else, and drawing fresh
    orientations at each rung made it a fresh sample at every rung (`contain` came out rising). NOR IS THE COUNT:
    the own poses are the first OWN_POSES of the rival poses, so nothing is rasterised twice - a count in the key
    would make them two different lists. Cached, and grown only when more are asked for.
    """
    del side_px
    key = (str(figure), int(seed))
    have = _ROTS.get(key)
    if have is None or len(have[1]) < int(n):
        rng = counter_rng(int(seed), 7, f"rotations-{figure}") if have is None else have[0]
        rots = [] if have is None else have[1]
        d = sol_mod.orientation_dimension(figure)
        while len(rots) < int(n):
            rots.append(sol_mod.random_rotation(rng, d))
        _ROTS[key] = have = (rng, rots)
    return list(have[1][:int(n)])


def window_mask(figure: str, rot, side_px: float, frame_px: int,
                fill: float = CURVE_FILL, spin: float = 0.0) -> np.ndarray:
    """The figure drawn at `side_px`, CENTRED in a `frame_px` window, as anti-aliased coverage in [0, 1].

    The figure is fitted to a box of `side_px` exactly as the scene fits it (`solids.project`, its longest axis
    spanning `fill` of the box) and that box is centred on the window - past the frame the window holds the
    figure's middle, the same convention `contain_at` uses. The stroke is `stroke_for(side_px)`, the width the scene
    draws at that size. `spin` turns the drawing in the plane about the window's centre (exact; free when nought).
    What falls outside the window is not drawn, as a picture of that size would not hold it.
    """
    frame = int(frame_px)
    pts, edges = sol_mod.project(figure, rot, float(side_px), fill)
    pts = np.asarray(pts, dtype=np.float64) + (frame - float(side_px)) / 2.0
    if spin:
        c, s = math.cos(float(spin)), math.sin(float(spin))
        mid = frame / 2.0
        pts = (pts - mid) @ np.array([[c, s], [-s, c]]) + mid
    return np.asarray(sol_mod.stroke_coverage(pts, edges, frame, stroke_for(side_px)), dtype=np.float32)


def fine_weights(mask: np.ndarray, stroke_px: float) -> np.ndarray:
    """w(p) = 1 / (1 + ink within FINE_RADIUS_STROKES strokes of p), for every pixel of the window.

    "Weighted to the small deviations of its smallest parts": an isolated stroke is worth nearly 1 per pixel, a
    pixel buried in a tangle a fraction of that. The ink is counted inside a DISC of radius FINE_RADIUS_STROKES x
    the stroke (the pixel itself included), by one FFT convolution of the ink with the disc - the count is a whole
    number, rounded back from the transform. Returned as the window's own shape.
    """
    ink = np.asarray(mask, dtype=bool)
    if ink.size == 0:
        return np.zeros(ink.shape, dtype=np.float64)
    radius = float(FINE_RADIUS_STROKES) * float(stroke_px)
    r = int(math.floor(radius))
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    disc = ((yy * yy + xx * xx) <= radius * radius).astype(np.float64)
    H, W = ink.shape
    shape = (H + 2 * r + 1, W + 2 * r + 1)
    counted = np.fft.irfft2(np.fft.rfft2(ink.astype(np.float64), shape) * np.fft.rfft2(disc, shape), shape)
    near = np.rint(counted[r:r + H, r:r + W]).clip(min=0.0)
    return 1.0 / (1.0 + near)


def ink_record(mask: np.ndarray) -> dict:
    """A mask REGISTERED TO THE FRAME CENTRE by its own ink centroid.

    THE REGISTRATION IS THE SECOND HALF OF "WITH PERFECT KNOWLEDGE", and it is
    done once per mask rather than once per pair.

    THE DEFECT IT FIXES, MEASURED. With every figure pinned where it happened
    to land, express read ~0.99 at four times the frame while containment had
    fallen below 0.10 — the raster arm telling figures apart by where their ink
    sat rather than by its shape. Adding in-plane spins moved it by 0.003, so
    it was never angle: past the frame each figure's edges cross the centred
    window at their own OFFSETS, and two fragments that never touch score zero
    overlap however they are turned. Position is a nuisance field everywhere
    else in this experiment and it is one here.

    CENTRING EVERY MASK ONCE IS EXACTLY EQUIVALENT to aligning each pair by the
    difference of their centroids, and it turns an O(pairs) shift into an
    O(masks) one — 97 thousand shifts per rung become 1.4 thousand.

    AN INTEGER SHIFT, SO NOTHING IS RESAMPLED. Pixels move whole; what leaves
    the window is dropped, exactly as it would be had the figure been drawn
    there.

    BOOLEAN, NOT AN INDEX LIST. An index list intersects in time proportional
    to the ink, which is the right trade when the ink is sparse — and it is the
    wrong one here. The dense figures dominate the cost: cell24 and hypercube6
    put tens of thousands of pixels on a 384px frame, and `np.intersect1d` on
    two 40,000-element arrays runs about 4 ms against 150 us for a flat
    boolean AND over the whole 147,456. Measured, the index version stalled the
    full roster at the 347px rung.
    """
    cov = np.asarray(mask, dtype=np.float32)
    H, W = cov.shape
    ys, xs = np.nonzero(cov > 0.0)
    if ys.size == 0:
        return {"c": cov.ravel(), "n": 0.0}
    # centred on the COVERAGE-WEIGHTED centroid, so a half-lit pixel pulls half
    # as hard as a full one — the registration is as sub-pixel as the picture.
    wgt = cov[ys, xs]
    tot = float(wgt.sum())
    dy = int(round(H / 2.0 - float((ys * wgt).sum() / tot)))
    dx = int(round(W / 2.0 - float((xs * wgt).sum() / tot)))
    if dy or dx:
        out = np.zeros_like(cov)
        ys2, xs2 = ys + dy, xs + dx
        keep = (ys2 >= 0) & (ys2 < H) & (xs2 >= 0) & (xs2 < W)
        out[ys2[keep], xs2[keep]] = wgt[keep]
        return {"c": out.ravel(), "n": float(out.sum())}
    return {"c": cov.ravel(), "n": tot}


def fine_overlap(mine: dict, theirs: dict, wflat: np.ndarray) -> float:
    """Weighted intersection over weighted union, under the FIGURE'S OWN
    weights — see the module header for why this is deliberately asymmetric.

    TWO EMPTY WINDOWS ARE IDENTICAL — 1.0 — and that is the honest answer, not
    a special case bent to be convenient. Far out the centre of a wireframe is
    nothing, so both windows go empty, and an empty window genuinely cannot be
    told from another empty window. It reads as the total loss of distinctness
    that it is.
    """
    if mine["n"] <= 0.0 and theirs["n"] <= 0.0:
        return 1.0
    if mine["n"] <= 0.0 or theirs["n"] <= 0.0:
        return 0.0
    a, b = mine["c"], theirs["c"]
    # GREY OVERLAP, NOT A SET INTERSECTION. min/max is the continuous form of
    # and/or: two pixels at 0.5 and 0.4 coverage agree about 0.4 of a pixel's
    # worth, which a boolean AND would score as a full hit and a threshold at
    # 0.5 would score as a miss. Thresholding here would put the floor straight
    # back where the hard mask puts it — measured, 61 px against 21 — and the
    # renderer's sub-pixel information would be discarded one line after it was
    # computed. It was, for one build.
    inter = np.minimum(a, b)
    n_inter = float(inter.sum())
    if n_inter <= 0.0:
        return 0.0
    wi = float((wflat * inter).sum())
    # THE UNION IS WEIGHTED ON INK ONLY, AND THIS IS LOAD BEARING.
    #
    # `wflat[theirs].sum()` looks right and is wrong: the weight field is
    # 1/(1 + local ink), so a pixel FAR FROM MY INK scores nearly 1 while a
    # pixel ON my ink scores about 0.02. Measured, the off-ink mean was 0.94
    # against 0.021 on-ink — a factor of 45 — so every rival pixel that missed
    # me was charged forty-five times what one of my own was worth, and a plain
    # overlap of 0.079 came out as 0.004. That is not "weighted to the smallest
    # parts", it is a distance-to-my-ink penalty wearing a weighting's name.
    #
    # A rival pixel that misses me is charged at MY AVERAGE RATE. So the ratio
    # reduces to the plain overlap when my ink is uniformly fine, and departs
    # from it only where fineness varies WITHIN the ink — which is exactly and
    # only the thing the weighting was asked to express.
    wm = float((wflat * a).sum())
    rate = wm / max(1, mine["n"])
    wu = wm + (theirs["n"] - n_inter) * rate
    return 1.0 if wu <= 0.0 else wi / wu


def _masks_at(side_px: float, frame_px: int, roster, fill: float,
              seed: int) -> dict:
    """Every figure's pose masks at one size, centroid-registered.

    Built once per rung and shared between the own role and the rival role —
    the same drawing serves both, and rasterising it twice would be the same
    picture at twice the price. The own role takes the first OWN_POSES entries.
    """
    return {name: [ink_record(window_mask(name, r, side_px, frame_px, fill))
                   for r in _rotations(name, side_px, RIVAL_POSES, seed)]
            for name in roster}


def express_at(figure: str, side_px: float, frame_px: int, masks: dict,
               roster=None) -> float:
    """1 - (how well the best rival accounts for this figure's fine structure).

    `masks` comes from `_masks_at`, so the rivals are drawn exactly once per
    rung. See the module header for why this is a mean over own poses and a max
    over rival poses.
    """
    rivals = [g for g in (roster or masks) if g != figure]
    if not rivals:
        return 1.0
    stroke = stroke_for(side_px)
    frame = int(frame_px)
    per_pose = []
    for mine in masks[figure][:OWN_POSES]:
        wflat = fine_weights(mine["c"].reshape(frame, frame) >= 0.5,
                             stroke).ravel()
        best = 0.0
        for g in rivals:
            for theirs in masks[g]:
                v = fine_overlap(mine, theirs, wflat)
                if v > best:
                    best = v
            if best >= 1.0:
                break
        per_pose.append(best)
    return float(1.0 - sum(per_pose) / len(per_pose))


# ---------------------------------------------------------------------------
#  THE TOP-DOWN ARM — derived, in closed form, no raster
# ---------------------------------------------------------------------------

def contain_at(figure: str, side_px: float, frame_px: int,
               fill: float = CURVE_FILL, seed: int = 271828) -> float:
    """Fraction of the figure's projected VERTICES inside the CENTRED window.

    An upper bound on identifiability, and named as one: structure outside the
    frame cannot identify anything, so this is what could AT BEST still be
    there. 1.0 while the figure fits the frame.

    CENTRED, BECAUSE THE MEASURED ARM IS CENTRED. An earlier version integrated
    over a window placed uniformly on the figure's box, which is a perfectly
    good question and is NOT THE SAME QUESTION — and mixing the two showed up
    immediately as a false violation of the bound: at 1.34x the frame the
    measured arm read 0.917 against a bound of 0.637, not because a figure was
    remarkable but because one arm was looking at the middle of it and the
    other at a random part of it. The scene draws its measurement figures
    centred (`overhang=0.0`), so centred is also the convention that matches
    what this experiment actually renders.

    NO PLACEMENT INTEGRAL AND NO SAMPLING OVER PLACEMENT — a vertex is in or it
    is out. This arm therefore carries no Monte-Carlo noise from placement at
    all, and the only average left is over ORIENTATION, which is a property of
    the figure rather than of the measurement.

    THE CLIFF IS REAL AND IS NOT AN ARTEFACT. Every regular polytope's vertices
    lie on one circumsphere, so they all leave the frame at nearly the same
    size — the fall is steep by geometry, softened only by projection pulling
    some vertices toward the centre. A figure whose fall is NOT steep is
    telling you something, which is why this is measured per figure rather than
    assumed to be one curve.
    """
    side = float(side_px)
    frame = float(frame_px)
    if side <= frame:
        return 1.0
    ref = 4096
    k = side / ref
    half = frame / 2.0
    vals = []
    for rot in _rotations(figure, side, CONTAIN_POSES, seed):
        pts, _e = sol_mod.project(figure, rot, ref, fill)
        p = (pts - ref / 2.0) * k          # centred on the window's centre
        inside = ((np.abs(p[:, 0]) <= half) & (np.abs(p[:, 1]) <= half))
        vals.append(float(inside.mean()))
    return float(np.mean(vals))


# ---------------------------------------------------------------------------
#  THE LADDER AND THE CURVE
# ---------------------------------------------------------------------------

def near_rungs(frame_px: int, roster=None, fill: float = CURVE_FILL,
               seed: int = 271828) -> list:
    """The dense deterministic stretch, plus every figure's critical size.

    Critical sizes are folded in and the whole list de-duplicated in LOG space
    at 2%: two rungs a fiftieth of an octave apart measure the same thing at
    twice the price, and the roster's critical sizes cluster.
    """
    roster = tuple(roster or sol_mod.ALL_FIGURES)
    top = float(frame_px) * NEAR_TOP_FRAMES
    lo, hi = math.log(LADDER_MIN_PX), math.log(top)
    out = [math.exp(lo + (hi - lo) * i / (NEAR_RUNGS - 1))
           for i in range(NEAR_RUNGS)]
    # THE CRITICAL SIZES ARE REPORTED, NOT ALL RASTERISED.
    #
    # Every figure's critical size was forced into the ladder as a rung. On this
    # roster that is 19 extra rungs, all between 3.5 and 26 px — BELOW every
    # floor the curve finds (16 to 279 px), in the stretch where the curve is
    # flat and nothing crosses. They more than doubled the ladder, 16 rungs to
    # 35, and the table is ~2.2 s a rung whatever the size, so they were most of
    # the cost and none of the answer. Slow enough that the tests stopped
    # finishing, which is how it surfaced.
    #
    # The number itself still matters and is still MEASURED and PRINTED for
    # every figure — `critical_px` in the table, its own column in the report.
    # What changed is that a rung is only spent there when the crossing could
    # plausibly be nearby, and the survivors are deduped coarsely, because two
    # rungs 2% apart resolve nothing the ladder does not already have.
    for f in roster:
        c = critical_px(f, fill, seed)
        if CRITICAL_RUNG_MIN_PX <= c <= top:
            out.append(c)
    return _dedupe(out, rel=CRITICAL_DEDUPE)


def _dedupe(vals, rel: float = 0.02) -> list:
    out = []
    for v in sorted(float(x) for x in vals):
        if not out or math.log(v) - math.log(out[-1]) > rel:
            out.append(v)
    return out


def _fill_points(lo: float, hi: float, n: int, seed: int, k: int) -> list:
    """`n` log-uniform Monte-Carlo points in (lo, hi). Deterministic in the
    seed and the decade index, so a re-run draws the same fill."""
    if n <= 0:
        return []
    rng = counter_rng(int(seed), 1_000_003 + int(k), "expressible-fill")
    return sorted(float(math.exp(rng.uniform(math.log(lo), math.log(hi))))
                  for _ in range(int(n)))


def curve(frame_px: int, roster=None, fill: float = CURVE_FILL,
          seed: int = 271828, sides=None, progress=None) -> dict:
    """BOTH ARMS across the whole faded search. Self-terminating.

    Returns {figure: [{"px", "express", "contain", "capable", "ink", "rung"},
    ...]} where "rung" names why the size is on the ladder — near / critical /
    anchor / fill — so a reader can tell a measured decade boundary from a
    Monte-Carlo draw without recomputing anything.
    """
    roster = tuple(roster or sol_mod.ALL_FIGURES)
    out = {f: [] for f in roster}

    crit = {}
    if sides is None:
        for f in roster:
            crit[round(critical_px(f, fill, seed), 6)] = "critical"

    # THE LAST EXPRESS EACH FIGURE ACTUALLY REACHED. Past EXPRESS_TOP_FRAMES
    # the measured arm is not claimed, so capability carries the last value the
    # grid was shown to hold and lets containment discount it from there. That
    # is the honest composition: a fragment cannot be MORE distinguishable than
    # the whole picture it was cut from.
    held = {f: 0.0 for f in roster}

    def _rung(side, kind):
        measured = side <= frame_px * EXPRESS_TOP_FRAMES
        masks = _masks_at(side, frame_px, roster, fill, seed) if measured else {}
        best = 0.0
        for f in roster:
            e = express_at(f, side, frame_px, masks, roster) if measured else None
            if e is not None:
                held[f] = e
            c = contain_at(f, side, frame_px, fill, seed)
            # WHICHEVER BINDS. The grid has to carry it and the frame has to
            # contain it; capability is the smaller of the two, and which one
            # is smaller is what the crossing names.
            cap = min(held[f], c)
            best = max(best, cap)
            out[f].append({
                "px": float(f"{side:.6g}"),
                "express": None if e is None else round(e, 5),
                "contain": round(c, 5),
                "capable": round(cap, 5), "rung": kind,
                "ink": (round(float(np.mean(
                    [m["n"] for m in masks[f][:OWN_POSES]])), 1)
                    if measured else None),
            })
        if progress is not None:
            progress(side, kind, best)
        return best

    if sides is not None:
        for s in sides:
            _rung(float(s), "given")
        return out

    for s in near_rungs(frame_px, roster, fill, seed):
        _rung(s, crit.get(round(s, 6), "near"))

    # ---- the faded search outward ------------------------------------
    edge = float(frame_px) * NEAR_TOP_FRAMES
    settled = 0
    k = 0
    while edge < HORIZON_PX and settled < SETTLE_BANDS:
        nxt = edge * 10.0
        n = int(round(FILL_BASE * (FILL_FADE ** k)))
        peak = 0.0
        for s in _fill_points(edge, nxt, n, seed, k):
            peak = max(peak, _rung(s, "fill"))
        peak = max(peak, _rung(min(nxt, HORIZON_PX), "anchor"))
        settled = settled + 1 if peak <= SETTLE_LEVEL else 0
        edge, k = nxt, k + 1
    return out


# ---------------------------------------------------------------------------
#  READING THE CURVE — where the arms cross
# ---------------------------------------------------------------------------

def _cross_log(x0, y0, x1, y1, level):
    """Where a segment crosses `level`, interpolated in LOG SIZE.

    Log, because the ladder is log-spaced and the quantity is a ratio. Linear
    interpolation between rungs an octave apart would put the crossing in the
    wrong place by up to a fifth and report it to two decimals while doing so.
    """
    if y1 == y0:
        return float(x0)
    t = (level - y0) / (y1 - y0)
    return float(math.exp(math.log(x0) + t * (math.log(x1) - math.log(x0))))


def crossing(points, level: float = DISTINCT_FLOOR, key: str = "capable"
             ) -> dict:
    """The band where capability has cleared `level`, and which arm bounds it.

    floor_px and ceiling_px are None where the curve never clears the level at
    any size, which is a real answer about a figure and must not be filled in
    with a number.

    THE FLOOR IS THE BOTTOM-UP CROSSING and the CEILING IS THE TOP-DOWN ONE,
    taken outward from the peak so a figure that dips in the middle is not cut
    short by the dip. The peak is the widest brush that is still unmistakably
    the thing — Andrew: "the widest brush of said thing that can be defined as
    said thing."
    """
    xs = [p["px"] for p in points]
    ys = [p[key] for p in points]
    pk = int(max(range(len(ys)), key=lambda i: ys[i]))
    out = {"peak_px": float(f"{xs[pk]:.6g}"), "peak": round(ys[pk], 4),
           "floor_px": None, "ceiling_px": None,
           "binds_below": "express", "binds_above": "contain"}
    if ys[pk] < level:
        return out
    for i in range(pk, 0, -1):
        if ys[i - 1] < level <= ys[i]:
            out["floor_px"] = round(
                _cross_log(xs[i - 1], ys[i - 1], xs[i], ys[i], level), 3)
            break
    else:
        out["floor_px"] = round(xs[0], 3)     # clear from the very first rung
    for i in range(pk, len(ys) - 1):
        if ys[i + 1] < level <= ys[i]:
            out["ceiling_px"] = float(f"{_cross_log(xs[i], ys[i], xs[i+1], ys[i+1], level):.6g}")
            break
    else:
        out["ceiling_px"] = float(f"{xs[-1]:.6g}")   # still clear at the top
    return out


def bands(floor_px: float, ceiling_px=None, frame_px=None,
          decades: int = 1) -> dict:
    """Every band for one figure, in pixels.

    `near` is the TRAINED band: the figure's own readable interval, floor to
    ceiling, capped at the frame. `far` is the measured sequence outward from
    where training stops. See the note at the top of this file for why the
    trained band is a measurement rather than a ratio.
    """
    lo = float(floor_px)
    hi = (lo * FALLBACK_BAND_RATIO if ceiling_px is None
          else float(ceiling_px))
    if frame_px is not None:
        # THE CANVAS IS THE ONE REAL LIMIT. Past it the picture is a fragment.
        hi = min(hi, float(frame_px))
    hi = max(hi, lo)
    return {"near": (lo, hi), "far": measured_bands(hi, decades)}


def read_at(points, side_px: float, key: str = "capable"):
    """The curve's value at an arbitrary size, interpolated in log size.

    None outside the ladder rather than clamped to an endpoint: a value quoted
    beyond either end would be an extrapolation wearing a measurement's
    clothes.
    """
    xs = [p["px"] for p in points]
    ys = [p[key] for p in points]
    if side_px < xs[0] or side_px > xs[-1]:
        return None
    for i in range(len(xs) - 1):
        if xs[i] <= side_px <= xs[i + 1]:
            if xs[i + 1] == xs[i]:
                return float(ys[i])
            t = ((math.log(side_px) - math.log(xs[i]))
                 / (math.log(xs[i + 1]) - math.log(xs[i])))
            return float(ys[i] + t * (ys[i + 1] - ys[i]))
    return float(ys[-1])


# ---------------------------------------------------------------------------
#  "IF SOMETHING FALLS OUTSIDE OF EXPECTED ACCOUNT FOR"
# ---------------------------------------------------------------------------

def anomalies(table_curve: dict, level: float = DISTINCT_FLOOR,
              frame_px=None) -> list:
    """Every figure that does NOT do what the expectation says it must.

    THE EXPECTATIONS, STATED BEFORE THEY ARE READ.

      1. Past 20x its own floor a figure is several times the frame, so the
         window holds a fragment — and far enough out every polytope edge is a
         straight line, so every fragment is the same fragment. Capability must
         decay toward zero across the measured bands.
      2. `contain` must never rise with size. A larger figure cannot put more
         of itself inside a fixed window. This is geometry, not a hope, so a
         rise means the measurement is broken.

    THERE IS NO INEQUALITY BETWEEN THE TWO ARMS, and an earlier version of this
    file wrongly asserted one. `contain` was called an upper bound on `express`
    — but it bounds how much of the VERTEX STRUCTURE is present, not how
    identifiable the figure is, and those come apart immediately: a cube
    missing three of its eight corners is still obviously a cube, because the
    remaining edges and the angles between them carry it. That is redundancy,
    which is exactly what a symmetric figure has. The check fired on all four
    test figures and the figures were right; the claim was wrong. Removed
    rather than tuned until it stopped complaining.

    THE VIOLATIONS, AND WHAT EACH ONE MEANS:

      stays_capable     still above the line somewhere in the measured bands.
                        Something about this figure survives being cropped to a
                        fragment. A claim about the FIGURE, and the interesting
                        outcome — this is the thing the far search exists to
                        find.
      rises             capability climbs across a measured band. Nothing in
                        the geometry produces that; look at it before believing
                        it.
      contain_rises     the derived arm went UP with size. Impossible by
                        geometry, so it is a defect in this file — the check
                        that replaced the false bound, and the one that caught
                        per-rung orientation redraw.
      no_readable_size  never clears the floor at any size on the ladder. There
                        is no size at which this figure is unmistakably itself
                        against this roster.
      far_band_off_ladder  the figure's measured bands lie past where the
                        search stopped, so the expectation cannot be tested for
                        it at all. Named rather than passed over in silence.

    Returns a list of dicts. An anomaly is a finding and belongs in the record
    next to everything else, not in an exception.
    """
    out = []
    for fig, points in sorted(table_curve.items()):
        for a, b in zip(points, points[1:]):
            if b["contain"] > a["contain"] + 1e-9:
                out.append({"figure": fig, "kind": "contain_rises",
                            "detail": f"contain {a['contain']:.3f} at "
                                      f"{a['px']:.6g}px -> {b['contain']:.3f} "
                                      f"at {b['px']:.6g}px",
                            "value": round(b["contain"] - a["contain"], 4)})
                break
        cr = crossing(points)
        if cr["floor_px"] is None:
            out.append({"figure": fig, "kind": "no_readable_size",
                        "detail": "never clears the capability floor at any "
                                  "size on the ladder"})
            continue
        top_px = points[-1]["px"]
        decades = max(1, int(math.floor(math.log10(
            max(top_px / cr["floor_px"], 10.0)))))
        tested = False
        for lo, hi in bands(cr["floor_px"], cr["ceiling_px"],
                            frame_px, decades)["far"]:
            far = [p for p in points if lo <= p["px"] <= hi]
            if len(far) < 1:
                continue
            tested = True
            top = max(p["capable"] for p in far)
            if top >= level:
                out.append({"figure": fig, "kind": "stays_capable",
                            "detail": f"band {lo:.6g}-{hi:.6g}px max {top:.3f}"
                                      f" >= {level:.2f}",
                            "value": round(top, 4)})
            if len(far) >= 2 and far[-1]["capable"] > far[0]["capable"] + 0.05:
                out.append({"figure": fig, "kind": "rises",
                            "detail": f"band {lo:.6g}-{hi:.6g}px climbs "
                                      f"{far[0]['capable']:.3f} -> "
                                      f"{far[-1]['capable']:.3f}",
                            "value": round(far[-1]["capable"]
                                           - far[0]["capable"], 4)})
        if not tested:
            out.append({"figure": fig, "kind": "far_band_off_ladder",
                        "detail": f"no rung inside any measured band; search "
                                  f"stopped at {top_px:.6g}px"})
    return out


# ---------------------------------------------------------------------------
#  THE TABLE — computed once, cached, because it is not about any run
# ---------------------------------------------------------------------------

_MEM: dict = {}
_FLOOR: dict = {}


def _cache_name(key: str) -> str:
    """THE CURVE VERSION IS IN THE FILENAME, not only inside the file.

    It is what lets the sweep tell a SUPERSEDED table from a table that simply
    answers a different question. Two tables can legitimately coexist — the
    384 px canvas and a test's 128 px one are different frames, not stale
    copies of each other — and the key alone cannot distinguish "old
    definition" from "other frame", because it is a hash of both.
    """
    return f"expressible_v{CURVE_VERSION}_{key}.json"


def _sweep_superseded(_current_key: str) -> None:
    """DELETE EVERY CACHED TABLE BUILT BY AN OLDER DEFINITION.

    Andrew, standing rule: "no data in programs will be left to interfere with
    new data or bloat inputs", and 2026-08-02: "The data has changed and none
    of that means shit all of that data should be arcived or reset." This
    session moved the band definition three times and left five tables on disk,
    each with plausible numbers in it and nothing to say which run used which.

    A superseded table is already inert — its key will not match, so nothing
    loads it — but an inert file with real numbers in a run directory is
    exactly the kind of orphan this project keeps having to chase.

    IT SWEEPS BY VERSION, NOT BY KEY. Deleting everything but the current key
    was the first attempt and it was wrong: it evicted the tables for other
    FRAMES, which are different questions rather than stale answers, so a test
    at 128 px and the run at 384 px deleted each other's work and rebuilt it on
    every call — measured, one test file went from under a second to 37.
    """
    try:
        from spot.paths import resolve_run_dir
        d = resolve_run_dir(True)
    except OSError:
        return
    keep = f"_v{CURVE_VERSION}_"
    for p in d.glob("expressible_*.json"):
        if keep not in p.name:
            try:
                p.unlink()
            except OSError:
                pass


def _key(frame_px: int, roster, fill: float, seed: int) -> str:
    raw = json.dumps({"v": CURVE_VERSION, "frame": int(frame_px),
                      "roster": list(roster), "fill": round(float(fill), 4),
                      "seed": int(seed), "floor": DISTINCT_FLOOR,
                      "near": [LADDER_MIN_PX, NEAR_TOP_FRAMES, NEAR_RUNGS],
                      "fade": [FILL_BASE, FILL_FADE],
                      "settle": [SETTLE_LEVEL, SETTLE_BANDS],
                      "poses": [OWN_POSES, RIVAL_POSES, CONTAIN_POSES,
                                FINEST_POSES],
                      # the readability gate is part of what the floor MEANS
                      "readable_gate": True,
                      "bands": [BAND_SEAM, FALLBACK_BAND_RATIO],
                      "fine": FINE_RADIUS_STROKES,
                      "stroke": CURVE_STROKE_PX}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def table(frame_px: int, roster=None, fill: float = CURVE_FILL,
          seed: int = 271828, use_cache: bool = True, progress=None) -> dict:
    """{"curve", "figures", "anomalies", "frame_px", "key"} — the whole answer.

    CACHED TO DISK AND KEYED BY EVERYTHING THAT DEFINES IT. This is a property
    of the figures and the raster, not of a run, so it is the same for every
    cell in the grid and computing it once per cell would be 132 identical
    answers. The key covers the roster, the frame, the pose counts, the fade,
    the bands and CURVE_VERSION, so a cache can never outlive the definition
    that produced it — the stale-checkpoint failure this project has had once.
    """
    roster = tuple(roster or sol_mod.ALL_FIGURES)
    k = _key(frame_px, roster, fill, seed)
    if use_cache:
        _sweep_superseded(k)
    if use_cache and k in _MEM:
        return _MEM[k]
    path = None
    if use_cache:
        try:
            from spot.paths import resolve_run_dir
            path = resolve_run_dir(True) / _cache_name(k)
            if path.exists():
                got = json.loads(path.read_text())
                _MEM[k] = got
                return got
        except (OSError, ValueError):
            path = None
    cur = curve(frame_px, roster, fill, seed, progress=progress)
    figs = {}
    for f, pts in cur.items():
        cr = crossing(pts)
        decades = 1
        if cr["floor_px"]:
            decades = max(1, int(math.floor(math.log10(
                max(pts[-1]["px"] / cr["floor_px"], 10.0)))))
        # THE TRAINED FLOOR IS THE HIGHER OF THE TWO GATES, and the table
        # records both so a reader can see which one bound each figure.
        rd = readable_px(f, fill, seed)
        if cr["floor_px"] is not None:
            cr = {**cr, "distinct_floor_px": cr["floor_px"],
                  "readable_px": rd,
                  "floor_px": max(cr["floor_px"], rd),
                  "floor_bound_by": ("readable" if rd > cr["floor_px"]
                                     else "distinct")}
        figs[f] = {**cr,
                   "finest_feature": round(finest_feature(f, fill, seed), 6),
                   "critical_px": round(critical_px(f, fill, seed), 3),
                   "bands": (bands(cr["floor_px"], cr["ceiling_px"],
                                   frame_px, decades)
                             if cr["floor_px"] is not None else None),
                   "counts": sol_mod.counts(f)}
    got = {"key": k, "frame_px": int(frame_px), "version": CURVE_VERSION,
           "distinct_floor": DISTINCT_FLOOR,
           "band_seam": BAND_SEAM,
           "horizon_px": HORIZON_PX,
           "curve": cur, "figures": figs,
           "anomalies": anomalies(cur, frame_px=frame_px)}
    _MEM[k] = got
    if path is not None:
        try:
            path.write_text(json.dumps(got, indent=1))
        except OSError:
            pass
    return got


def floor_px(figure: str, frame_px: int, fallback: float = 16.0) -> float:
    """The smallest size at which `figure` is unmistakably itself.

    ALWAYS AGAINST THE FULL ROSTER, AND THERE IS NO ROSTER ARGUMENT ON PURPOSE.
    "Could this be argued to be another thing" means any other figure this
    experiment draws — a floor computed against a subset is a weaker claim
    wearing the same name, and it is the wrong claim for the training path,
    which has to hold against everything the grid contains.

    It also stops a real cost. `table` is keyed on its roster, so a caller
    passing a subset silently commissioned a whole new thirty-second curve;
    measured, one test run built five separate tables. `curve` and `table` keep
    their roster argument for analysis, where asking about a subset is a
    legitimate question that somebody has typed on purpose.

    THE FALLBACK IS NOT A SECOND ANSWER. It is used only where the curve never
    clears the capability floor at any size, which is a figure that cannot be
    told from the roster at all — and refusing to run does not make training it
    at some size better. The condition is reported by `anomalies` under
    "no_readable_size", so it is visible rather than silently absorbed.

    MEMOISED, BECAUSE THIS IS ON THE PER-SCENE PATH. Every canvas the training
    loop builds draws a size, and every size draw asks for its figure's floor.
    `table` is already cached, but reaching it means json-serialising the whole
    roster and taking a sha256 to build the key — microseconds, against a batch
    rate measured in thousands of canvases. The answer is a constant of
    (figure, frame); look it up once.
    """
    mk = (figure, int(frame_px), float(fallback))
    if mk in _FLOOR:
        return _FLOOR[mk]
    t = table(frame_px)
    got = t["figures"].get(figure, {}).get("floor_px")
    got = float(fallback if got is None else got)
    # TWO GATES, AND THE FIGURE MUST CLEAR BOTH.
    #
    #   distinguishable — no other figure accounts for its fine structure
    #   readable        — the measurement can score it at all
    #
    # They are different questions and only the first was being asked. See
    # `readable_px` for the four-pixel segment that came of that.
    _FLOOR[mk] = max(got, readable_px(figure))
    return _FLOOR[mk]


def render(t: dict) -> str:
    """The table as text, for REPORT.txt and for the preflight print.

    ONE LINE PER FIGURE, and every column is something a reader has to be able
    to check: the two arms' crossings, which arm bound each, the band that will
    actually be trained, and whether that band fits the canvas. The anomalies
    follow, in full, because a finding that is only in a JSON file is a finding
    nobody reads.
    """
    F = int(t["frame_px"])
    out = [f"SCALE — the dual, frame {F}px, floor {t['distinct_floor']:.2f}, "
           f"key {t['key']}",
           "  TRAINED = the figure's own readable band, floor..min(ceil, frame)"
           " — measured, not a ratio",
           "  MEASURED ONLY = 2x..10x the trained top, then decades outward to "
           "the horizon",
           f"  {'figure':>13} {'E':>4} {'crit':>7} {'floor':>8} {'ceil':>9}"
           f" {'peak':>6} {'TRAINED px':>16} {'oct':>5} {'bound by':>9}"]
    for f in sorted(t["figures"], key=lambda k: (t["figures"][k]["floor_px"]
                                                 or 1e18)):
        d = t["figures"][f]
        fl, ce = d["floor_px"], d["ceiling_px"]
        if fl is None:
            out.append(f"  {f:>13} {d['counts']['edges']:>4} "
                       f"{d['critical_px']:>7.1f}   NO READABLE SIZE")
            continue
        lo, hi = (d.get("bands") or {}).get("near", (fl, fl))
        # HOW WIDE THE TRAINED BAND ACTUALLY IS, in octaves, and WHICH LIMIT
        # closed it. The widths are unequal by construction now — that is the
        # finding, so it is a column rather than something to work out from
        # two other columns.
        oct_ = math.log2(hi / lo) if lo > 0 and hi > lo else 0.0
        why = "frame" if ce is not None and ce > F else "figure"
        out.append(
            f"  {f:>13} {d['counts']['edges']:>4} {d['critical_px']:>7.1f}"
            f" {fl:>8.1f} {ce:>9.6g} {d['peak']:>6.3f}"
            f" {lo:>6.1f}..{hi:<8.1f} {oct_:>5.2f} {why:>9}")
    an = t.get("anomalies") or []
    out.append(f"  anomalies: {len(an)}")
    for a in an:
        out.append(f"    {a['kind']:<20} {a['figure']:<14} {a['detail']}")
    return "\n".join(out)


def trained_band(figure: str, frame_px: int, fallback: float = 16.0) -> tuple:
    """(lo_px, hi_px) — BAND A, the sizes this figure is actually trained at.

    THE ONLY FUNCTION IN THIS FILE THE TRAINING PATH IS ALLOWED TO CALL. Every
    band past A is measurement, and keeping them unreachable from here is what
    makes "measured, never trained" a property of the code rather than a note
    in a document.
    """
    t = table(frame_px)["figures"].get(figure, {})
    lo = t.get("floor_px")
    if lo is None:
        lo = float(fallback)
    b = bands(lo, t.get("ceiling_px"), frame_px)
    return b["near"]
