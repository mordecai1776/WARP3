# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/motion.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/motion.py
#  Used by   : scene.py (draws and renders every figure through this),
#              complexity.py (per-field bits), train.py (per-field
#              sensitivity), report.py, gui.py, tests.
#  Uses      : numpy; spot/{solids,determinism}.
#  Description:
#    EVERY VARIATION OF MOVEMENT IS ITS OWN FIELD.
#
#    Movement used to be one lump called "augmentation" — one entropy number,
#    one thing the model was supposed to be invariant to, and no way to ask
#    WHICH movement it was failing on. That made a whole domain unanalysable:
#    when a cell struggled, "the augmentation" was the answer, and it named
#    five different things at once.
#
#    So each variation is now a FIELD, and a field is three things together:
#
#      1. A COORDINATE. It has a value in every draw, stored by name, so a
#         scene is a record rather than a side effect of an rng.
#      2. A COST. It has its own bit count, and those costs are not equal.
#         Orientation is one canvas angle for the segment and the full SO(d)
#         freedom for every higher-dimensional figure.
#      3. A MEASUREMENT. Because a scene is a record, one field can be varied
#         with every other field held EXACTLY fixed. That is the thing none of
#         this could do before: the model's response to orientation alone,
#         separable from its response to placement alone.
#
#    WHY HOLDING THE REST FIXED IS THE WHOLE POINT. Varying everything and
#    watching the score move tells you the model is not perfectly invariant. It
#    cannot tell you to what. A field study answers that directly: build k
#    scenes that differ in ONE coordinate and nothing else — the same void, the
#    same figure, the same colour, the same placement — and the spread of the
#    model's answers across them belongs to that coordinate alone.
#
#    NO SWITCHES. A field cannot be turned off. Every field is always drawn and
#    always measured; the study is in the measurement, not in a configuration
#    that could differ between runs and quietly make two runs incomparable.
#
#    THE DRAW ORDER IS PART OF THE CONTRACT. Fields consume the rng in the
#    order given by FIELDS, so a scene remains a pure function of its counter
#    and adding a field at the END leaves every earlier field's draw unchanged.
#    Inserting one in the middle changes every scene, which is correct — it is
#    a different experiment — and the config version is what records that.
#  User intention (Andrew 2026-07-26):
#    "lets just have every varation of movement be a field to study."
#    Following: "make sure all shapes rotate in only there dimensions." Every
#    figure keeps its intrinsic dimension. The 1D segment has one necessary
#    exception at projection: its axis is embedded at an angle in the 2D
#    canvas, otherwise it is permanently horizontal and the lowest-complexity
#    cell silently lacks an orientation field.
# ============================================================================
from __future__ import annotations

import dataclasses
import math

import numpy as np

from spot import solids as sol_mod

# THE FIELDS, IN DRAW ORDER. This tuple is the registry: bits, variation and
# reporting all iterate it, so a new movement is added here and in Motion and
# nowhere else.
FIELDS = ("size", "placement", "orientation", "colour", "width")

# How many alternatives a field study builds per base scene, and how many base
# scenes it averages over. Constants rather than arguments: every cell must
# measure this the same way or the numbers across the grid are not comparable.
#
# REDUCED FROM 5x3 TO 3x2 TO PAY FOR ANGLE_BASES, and the trade is deliberate.
# The field study was 33% of every evaluation — 75 of 225 scenes — and what it
# has to resolve is not subtle. Across all 96 v8 cells at 10,000 positive
# examples it read colour 0.135 against width 0.019, orientation 0.014, size
# 0.011 and placement 0.005: a 7-to-27-fold separation. Halving the samples
# raises its noise by about 1.6x, which is nowhere near enough to blur a gap
# that size, and the comparison it now has to support in v9 is the same one —
# does colour fall and do the shape fields rise once colour twins are training.
#
# The angle ruler could not afford to stay where it was. Its own control
# spread, recovered from the v8 rows as excess/sigma, is 0.186 — LARGER than
# the whole spread across trained cells (0.155) and larger than the
# cube-octahedron gap it exists to test (0.182). That is a measurement that
# cannot see its own target effect, and no number of seeds fixes it, because
# seeds divide by sqrt(k) against a floor the protocol sets.
STUDY_VARIANTS = 3
STUDY_BASES = 2

# Ordered checkpoints from the reference orientation to a half-turn.  A
# half-turn is the longest unique displacement in one rotation plane; beyond
# it the same path comes back from the other direction.  Several base scenes
# use different coordinate planes, so SO(3), SO(4), and SO(5) are not reduced
# to one privileged axis.
ANGLE_FRACTIONS = (0.0, 0.125, 0.25, 0.375, 0.5, 0.75, 1.0)

# NINE BASES, NOT THREE. Noise on the grade falls as 1/sqrt(bases), so this
# takes the control spread from 0.186 to about 0.107 and brings the effect the
# angle arm was built for (0.182) inside what the measurement can resolve.
# 9 x 7 = 63 points per evaluation, up from 21, paid for out of the field
# study above. More bases also means more distinct rotation PLANES sampled,
# which matters increasingly at SO(4) and SO(5) where three bases could not
# cover the plane structure at all.
ANGLE_BASES = 9


@dataclasses.dataclass(frozen=True)
class Motion:
    """One complete movement record — every field's coordinate for one draw.

    Stored in UNITS THAT DO NOT DEPEND ON CANVAS SIZE where it is possible, so
    the same record can be replayed at a different resolution and mean the same
    thing. `size` and `placement` are fractions; `width` is in pixels because
    a stroke's width is a property of the raster and does not scale with the
    frame.
    """
    size: float                  # sub-frame extent as a fraction of the canvas
    placement: tuple             # (y, x) top-left as fractions of free room
    orientation: np.ndarray      # intrinsic SO(d), or SO(2) canvas embedding for 1D
    colour: np.ndarray           # (C,) stroke colour in [-1, 1]
    width: float                 # stroke width in pixels

    def replace(self, **kw) -> "Motion":
        """A copy with one field changed. This is what makes a field separable:
        every other coordinate is carried across BY VALUE, not redrawn."""
        return dataclasses.replace(self, **kw)


# ---------------------------------------------------------------------------
#  DRAWING — each field, one function, in one place
# ---------------------------------------------------------------------------

def canvas_side(cfg) -> int:
    """The full canvas edge in pixels. One definition, used by both fields."""
    return int(cfg.image_size) * int(cfg.aug_context_canvas_multiplier)


def size_bounds(cfg, size_range=None, figure: str | None = None) -> tuple:
    """(lo, hi) as fractions of the canvas. `size_range` overrides everything.

    The override is how the MEASUREMENT PROBES stay in a readable band while
    training spans its own — see cfg.probe_size_min_scale.

    OTHERWISE THIS IS BAND A, AND BAND A IS THE FIGURE'S MEASURED READABLE
    RANGE. The floor is the smallest size at which this figure is unmistakably
    itself against the rest of the roster, the ceiling is where it stops being
    so, and both come from the dual in spot/expressible.py. It was a fixed
    decade above the floor — a ratio I chose — and that ran past the ceiling
    for 21 of the 23 figures. Andrew 2026-08-02: "Then change the band."

    IT USED TO BE ONE NUMBER FOR TWENTY-THREE FIGURES: 16 px to the whole
    canvas, for a triangle and a hypercube6 alike. That trained one figure well
    inside its readable range and the other well below it, so a ladder read
    across those cells was comparing rungs that did not mean the same thing.

    THE CEILING IS CLAMPED TO THE CANVAS, which is the one limit that is real
    rather than chosen: past the frame the picture holds a fragment. The bands
    therefore come out at DIFFERENT WIDTHS per figure — six octaves for a
    segment, about one for a hypercube6 — and that is the finding, not a
    defect. The SCALE table prints each width in octaves.

    NO FIGURE, NO PER-FIGURE FLOOR. Callers that genuinely have no figure in
    hand (a bare pattern negative has none) fall back to cfg.aug_size_min_px,
    which is what the whole roster used before this.
    """
    if size_range is not None:
        return float(size_range[0]), float(size_range[1])
    H = canvas_side(cfg)
    hi_cap = float(getattr(cfg, "aug_context_max_scale", 1.0))
    if figure is not None and bool(getattr(cfg, "size_floor_per_figure", True)):
        lo_px, hi_px = _band_a_px(cfg, figure, H)
        return min(lo_px / H, hi_cap), min(hi_px / H, hi_cap)
    lo = float(getattr(cfg, "aug_size_min_px", 1.0)) / max(1, H)
    return min(lo, hi_cap), hi_cap


def _band_a_px(cfg, figure: str, H: int) -> tuple:
    """(lo, hi) in pixels — THE FIGURE'S MEASURED READABLE BAND.

    NOT A RATIO ANY MORE. It was floor x cfg.size_band_ratio, and that decade
    ran past the ceiling for 21 of the 23 figures — asking for training at
    sizes the dual had just proved unusable. The band is now the interval the
    dual measures, floor to ceiling, capped at the canvas.

    IMPORTED HERE RATHER THAN AT MODULE LEVEL. spot/expressible.py imports
    solids, and motion is imported by scene which is imported by nearly
    everything; a top-level import would make the dependency cycle real. It is
    also the honest shape of the dependency — the size range needs the table
    only at the moment a size is drawn, and the table is cached after its first
    build.
    """
    from spot import expressible as ex
    return ex.trained_band(figure, H,
                           float(getattr(cfg, "aug_size_min_px", 16.0)))


def draw_size(cfg, rng, size_range=None, figure: str | None = None) -> float:
    """LOG-UNIFORM over the size range, so every octave is equally likely.

    Band A is a decade wide. Drawn uniformly in pixels, more than half of all
    samples would land in the top octave of it and barely a twentieth in the
    bottom one — so "from x to ten times x" would be true of the config and
    false of the data. Equal weight per octave is what varying a scale has to
    mean when the range is a ratio.
    """
    lo, hi = size_bounds(cfg, size_range, figure)
    if not getattr(cfg, "aug_size_log_uniform", True) or lo <= 0:
        return float(rng.uniform(lo, hi))
    if hi <= lo:
        return float(lo)
    return float(np.exp(rng.uniform(np.log(lo), np.log(hi))))


def draw_placement(cfg, rng) -> tuple:
    """THE FIGURE'S CENTRE, as a fraction of the whole canvas.

    IT USED TO BE A FRACTION OF THE FREE ROOM, which kept the figure wholly
    inside: a corner pixel was unreachable by construction and a figure at 0.75
    scale had almost no positional freedom at all. Andrew 2026-08-02: "It should
    also be able to reach all of the image."

    So 0.5 is still the centre of the canvas whatever the size, but 0.0 now puts
    the figure's CENTRE on the top-left pixel with half of it hanging off. The
    conversion and the clipping live in `geometry_of` and `scene.render`.
    """
    return (float(rng.random()), float(rng.random()))


def draw_orientation(cfg, rng, figure: str) -> np.ndarray:
    """Intrinsic SO(d), with the 1D axis embedded through SO(2) on the canvas."""
    return sol_mod.random_rotation(rng, sol_mod.orientation_dimension(figure))


def orientation_planes(dim: int) -> tuple:
    """Every independent coordinate plane in SO(dim)."""
    return tuple((i, j) for i in range(int(dim))
                 for j in range(i + 1, int(dim)))


def offset_orientation(base: np.ndarray, angle: float,
                       plane_index: int = 0) -> np.ndarray:
    """Move ``base`` by an exact Givens angle without changing dimension.

    The returned matrix remains a proper rotation.  This gives the angle study
    a known geodesic coordinate instead of comparing unrelated random draws.
    """
    base = np.asarray(base, dtype=float)
    if base.ndim != 2 or base.shape[0] != base.shape[1]:
        raise ValueError("orientation must be a square matrix")
    planes = orientation_planes(base.shape[0])
    if not planes:
        return base.copy()
    i, j = planes[int(plane_index) % len(planes)]
    c, s = math.cos(float(angle)), math.sin(float(angle))
    delta = np.eye(base.shape[0], dtype=float)
    delta[i, i], delta[j, j] = c, c
    delta[i, j], delta[j, i] = -s, s
    return base @ delta


def draw_colour(cfg, rng, region, channels: int) -> np.ndarray:
    """Evenly drawn, then pushed clear of what it sits on.

    THE CONTRAST FLOOR IS PART OF THE FIELD, not a correction applied after.
    A colour drawn freely is sometimes nearly the background's, and a figure
    that is invisible on some canvases is a target the model is asked to find
    and cannot — noise in the objective dressed up as difficulty. Because the
    floor depends on the region, this field's draw is the one that reads the
    canvas, and a colour study must re-apply it against the SAME region.
    """
    floor = float(getattr(cfg, "stroke_contrast_floor", 0.75))
    bg = region.reshape(channels, -1).mean(axis=1)
    col = rng.uniform(-1.0, 1.0, size=channels).astype(np.float32)
    d = col - bg
    n = float(np.linalg.norm(d))
    if n < floor:
        if n < 1e-6:
            d = rng.normal(size=channels).astype(np.float32)
            n = float(np.linalg.norm(d)) or 1.0
        col = np.clip(bg + d / n * floor, -1.0, 1.0).astype(np.float32)
    return col.astype(np.float32)


def draw_width(cfg, rng) -> float:
    return float(rng.uniform(float(getattr(cfg, "stroke_width_min", 2.0)),
                             float(getattr(cfg, "stroke_width_max", 4.0))))


def draw(cfg, rng, figure: str, region_fn, size_range=None) -> Motion:
    """One complete movement record, fields consumed in FIELDS order.

    `region_fn(size_fraction, placement) -> array` hands back the patch the figure
    will sit on, because the colour field needs it and it is not known until
    size and placement have been drawn. Passing a function rather than an array
    keeps the ORDER honest: colour genuinely comes after the two fields it
    depends on, instead of the caller pre-computing a region from values it had
    to draw early.
    """
    size = draw_size(cfg, rng, size_range, figure)
    placement = draw_placement(cfg, rng)
    orientation = draw_orientation(cfg, rng, figure)
    colour = draw_colour(cfg, rng, region_fn(size, placement),
                         int(cfg.channels))
    width = draw_width(cfg, rng)
    return Motion(size=size, placement=placement, orientation=orientation,
                  colour=colour, width=width)


# ---------------------------------------------------------------------------
#  COST — what each field costs in bits, per figure
# ---------------------------------------------------------------------------

def bits(cfg, figure: str = "cube") -> dict:
    """Entropy of each field's draw, in bits, at canvas precision.

    ANALYTIC, not compressed. A field is a CHOICE, not a picture: the question
    is how many bits it takes to say which movement was used. Compressing the
    resulting canvas would measure the picture a second time.

    Every term is quantised to what the canvas can actually express — a
    rotation finer than one pixel of arc at the figure's rim is a distinction
    the raster cannot hold, and counting it would inflate the number with
    choices that make no difference to anything.
    """
    canvas = int(cfg.image_size) * int(cfg.aug_context_canvas_multiplier)
    d = sol_mod.orientation_dimension(figure)
    out = {}

    lo = float(getattr(cfg, "aug_context_min_scale", 0.25)) * canvas
    hi = float(getattr(cfg, "aug_context_max_scale", 0.75)) * canvas
    out["size"] = math.log2(max(1.0, hi - lo))

    # both axes, in whole pixels of the free room
    out["placement"] = 2.0 * math.log2(max(1.0, canvas - lo))

    # SO(d) HAS d(d-1)/2 FREE ANGLES: 1, 1, 3, 6, 10, 15 for the displayed
    # 1D-through-6D ladder. The first 1 is the segment's SO(2) canvas embedding,
    # not a claim that its geometry is 2D.
    fig_px = canvas * 0.5 * float(getattr(cfg, "solid_fill", 0.80))
    ang_steps = max(1.0, 2.0 * math.pi * max(fig_px, 1.0))
    out["orientation"] = (d * (d - 1) / 2.0) * math.log2(ang_steps)

    # three channels at 8 bits, less what the contrast floor forbids: the floor
    # removes a ball around the background colour, a small fraction of the cube
    out["colour"] = int(cfg.channels) * 8.0 + math.log2(max(1e-9, 1.0 - 0.02))

    out["width"] = math.log2(
        max(1.0, (float(getattr(cfg, "stroke_width_max", 4.0))
                  - float(getattr(cfg, "stroke_width_min", 2.0))) * 10.0))

    return {k: round(float(out[k]), 1) for k in FIELDS}


def total_bits(cfg, figure: str = "cube") -> float:
    return round(float(sum(bits(cfg, figure).values())), 1)


# ---------------------------------------------------------------------------
#  VARIATION — one field moves, every other coordinate is carried by value
# ---------------------------------------------------------------------------

def vary(cfg, base: Motion, field: str, n: int, rng, figure: str,
         region_fn) -> list:
    """`n` motions differing from `base` in `field` ALONE.

    Every field has freedom for every current figure. The segment's orientation
    is its one canvas-embedding angle, while its geometry remains 1D.
    """
    if field not in FIELDS:
        raise ValueError(f"{field!r} is not a movement field: {FIELDS}")
    out = []
    for _ in range(n):
        if field == "size":
            # THE SIZE STUDY STAYS INSIDE THIS FIGURE'S OWN BAND. Varying size
            # across the whole canvas would compare the figure against sizes it
            # is never trained at, so the spread would be the band's and not
            # the field's — the exact leak `vary` exists to prevent.
            m = base.replace(size=draw_size(cfg, rng, None, figure))
        elif field == "placement":
            m = base.replace(placement=draw_placement(cfg, rng))
        elif field == "orientation":
            m = base.replace(orientation=draw_orientation(cfg, rng, figure))
        elif field == "colour":
            # AGAINST THE SAME REGION as the base, so the contrast floor is
            # applied identically. Re-deriving the region from the varied
            # motion would let placement leak into a colour study.
            m = base.replace(colour=draw_colour(
                cfg, rng, region_fn(base.size, base.placement),
                int(cfg.channels)))
        else:
            m = base.replace(width=draw_width(cfg, rng))
        out.append(m)
    return out


def stroke_px(cfg, motion: Motion, side: int) -> float:
    """The stroke width ACTUALLY drawn, never wider than the figure allows.

    MEASURED: with the width drawn from its usual 2-4 px, a cube and its
    partner octahedron are IDENTICAL PIXEL FOR PIXEL at 4 px and below —
    IoU 1.000, 12 of 12 draws — because the stroke fills the figure and every
    solid becomes the same filled square. Training then handed the model one
    blob as +1 (its own figure) and the same blob as -1 (the partner negative),
    on roughly 23% of samples under a log-uniform size draw. That is not label
    noise around an effect; it is a direct contradiction, and no amount of depth
    resolves it.

    Capping the stroke at side/6 restores the difference: at 6 px the IoU falls
    to 0.67 and at 3-4 px to ~0.57 with a 1 px stroke.

    IT DOES NOT TOUCH THE FIGURES THE OLD RANGE COVERED. side/6 exceeds the
    4 px maximum for any figure of 24 px or more, so every size the previous
    protocol could draw renders exactly as before; this only bites where the
    old clamp made the range unreachable anyway.

    BELOW ABOUT 3 px NOTHING FIXES IT. A 2 px figure is four pixels and carries
    no arrangement to tell solids apart. That floor is a property of the raster,
    not of this code, and it is declared rather than hidden — see
    cfg.aug_size_min_px and the note in ANALYSIS_PLAN.
    """
    w = float(motion.width)
    return max(1.0, min(w, max(1.0, float(side) / 6.0)))


def side_exact(cfg, motion: Motion) -> float:
    """The figure's extent in pixels WITHOUT rounding.

    `geometry_of` returns a whole-pixel BOX because a raster has whole pixels.
    The figure fitted inside it is a continuous size, and with an anti-aliased
    stroke that difference is visible — which is the point of drawing coverage
    rather than a mask. Every caller that rasterises passes this to
    `solids.project`, so a size of 40.3 px is a different picture from 40.0.
    """
    H = canvas_side(cfg)
    return max(1.0, min(float(H) * float(motion.size), float(H)))


def geometry_of(cfg, figure: str, motion: Motion, partner: str | None = None,
                overhang=None):
    """Where the figure lands, in pixels, for one motion.

    Separated from rendering so a test can check placement and size without
    rasterising anything, and so scene.py has exactly one source for the
    fraction-to-pixel conversion.
    """
    H = canvas_side(cfg)
    # FLOOR OF 1 PX, NOT 24. The old clamp `max(24, ...)` meant sizes of 0.003,
    # 0.01 and 0.05 all rendered the SAME 22x22 figure — the registered range's
    # bottom half did not exist in the data, and no run ever saw a figure
    # smaller than 24 px however the config was set.
    # THE SIZE IS CONTINUOUS. It used to be rounded to whole pixels, so the
    # scale axis had ~380 reachable values and two draws a third of a pixel
    # apart produced the IDENTICAL picture. With an anti-aliased stroke a
    # third of a pixel is visible — that is the whole point of coverage — so
    # rounding it away was throwing back the resolution the renderer just
    # bought. Andrew 2026-08-02: "as random and done in as fine of a measure
    # we can make it."
    #
    # The BOX is still whole pixels, because a raster has whole pixels; the
    # FIGURE inside it is fitted at the exact fractional size, which is what
    # `geometry_of` hands to `solids.project` through `side_exact`.
    side_f = min(float(H) * float(motion.size), float(H))
    side = max(1, int(np.ceil(side_f)))
    # THE CENTRE LANDS ANYWHERE ON THE CANVAS, so up to `aug_placement_overhang`
    # of the figure may leave the frame and be clipped. Previously this was a
    # fraction of (H - side), which pinned the figure wholly inside and made the
    # corners unreachable. `scene.render` does the clipping explicitly, because
    # a negative index in numpy WRAPS — pasting at top=-5 without a guard puts
    # the figure's top edge along the canvas's bottom and trains on it.
    # `overhang=0.0` keeps the figure WHOLLY INSIDE, which is what the
    # measurement probes use. reform compares a map against the figure's own
    # extent and the registration search re-renders it at other scales; both
    # assume the whole figure is present, so a clipped probe would measure a
    # re-formation of something that was never fully shown.
    over = (float(getattr(cfg, "aug_placement_overhang", 0.5))
            if overhang is None else float(overhang))
    reach = int(round(side * over))
    top = int(round(motion.placement[0] * (H + 2 * reach - side))) - reach
    left = int(round(motion.placement[1] * (H + 2 * reach - side))) - reach
    return top, left, side
