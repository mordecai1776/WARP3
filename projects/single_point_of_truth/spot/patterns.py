# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/patterns.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/patterns.py
#  Used by   : scene.py (the MATERIAL zone), gui.py, tests.
#  Uses      : numpy.
#  Description:
#    THE SET PATTERNS — what replaced the photographed materials.
#
#    A pattern is a surface with an EXACTLY KNOWN spatial frequency and no
#    content: stripes, a grid, a checker, rings, dots. It is the ground the
#    partner solid is drawn on, and together they are the MATERIAL zone, which
#    the target scores -1.
#
#    WHY PATTERNS AND NOT PHOTOGRAPHS. The photographed materials were meant to
#    be featureless surfaces and were not: all forty files came back as
#    repeating weaves — braided, knitted, interlaced, honeycombed — measuring
#    0.60 to 0.89 on periodicity, with folds and strands that are exactly the
#    short oriented segments a first layer responds to. They fed the model the
#    same simple features the target is made of, scattered in places that mean
#    nothing. A generated pattern has that property too, but now it is a
#    DECLARED number instead of an accident: the frequency is a parameter, it
#    is in the config, and it can be swept.
#
#    EVERY FAMILY IS PERIODIC AND ORIENTED, DELIBERATELY. The pattern is the
#    thing that makes "is there structure here" a wrong answer. If the material
#    zone were smooth, structure alone would find the truth outline and the run
#    would measure an edge detector again.
#
#    TWO LEVELS, ONE COLOUR DISTRIBUTION. Both levels of a pattern are drawn
#    from the same distribution the void's colours come from, so the pattern
#    cannot be found — or avoided — by being the brightly coloured region.
#  User intention (Andrew 2026-07-26):
#    "instead of material we will use set patterns with a different platonic
#    solid projection on it. Both with the random background as before."
# ============================================================================
from __future__ import annotations

import numpy as np

# Each family is a different way for a surface to be regular. The names are
# stable and are written into the run record, so a report can be read back by
# which surface a figure was standing on.
FAMILIES = ("stripes", "grid", "checker", "rings", "dots",
            "waves", "spokes", "hexdots", "zigzag", "plaid")

# Frequency alone is hard to read after the fact.  These named bands make
# material fineness a controlled experimental axis.  Frequency is cycles
# across the tile; period_px below records the actual on-canvas spacing, which
# also accounts for the randomly drawn tile size.
SCALE_BANDS = {
    "coarse": (4.0, 8.0),
    "medium": (8.0, 16.0),
    "fine": (16.0, 32.0),
}
SCALE_NAMES = tuple(SCALE_BANDS)

# ---------------------------------------------------------------------------
#  THE SWEPT SURFACE AXIS — periods in PIXELS, because pixels are what the
#  effect turned out to depend on.
#
#  WHAT THE v8 DATA SAID. The shape ruler was reported as null. It was not
#  null; it was POOLED. Across 96 independent cells at 10,000 positive
#  examples, one row each:
#
#      grade_coarse   mean -0.050   t -3.3    1 of 96 cells p<0.05
#      grade_medium   mean +0.113   t +5.9   14 of 96
#      grade_fine     mean -0.103   t -6.2    1 of 96
#      grade pooled   mean -0.009   t -1.0    2 of 96   <- the average of the
#                                                          three, and it says
#                                                          nothing
#
#  The model orders by shape difference on a MEDIUM surface and orders
#  BACKWARDS on a fine one, and averaging the two reports no ruler at all. Both
#  halves grow monotonically with depth (medium +0.029 -> +0.113, fine -0.036
#  -> -0.103 from rung 147 to 10,000) and the sign is consistent across all six
#  figures. There is a real, depth-driven effect here and a destructive average
#  hid it for the whole of v8.
#
#  WHY PIXELS AND NOT CYCLES. Those bands are declared in cycles across the
#  tile, and the tile is the figure's sub-frame, whose size is redrawn every
#  scene from the figure-scale field. So the RENDERED period in pixels — the
#  thing the convolution actually sees, against a stroke that is 2 to 4 px
#  wide — drifted with figure scale and was never controlled. The measured
#  means came out at 34.0, 19.9 and 9.4 px, and the sign flip sits somewhere
#  between the last two. That is the quantity to sweep, so this axis is
#  declared in pixels and the frequency is derived per scene from the tile it
#  is being drawn into.
#
#  THE RANGE. Log-spaced from 6 to 48 px. Three of the five points sit inside
#  and around the bracket (6, 10.3, 17.7) so the crossing is resolved rather
#  than merely contained, and the two wings establish that the curve really
#  does have opposite signs at its ends rather than wandering.
#
#  Strokes are 2-4 px, so in stroke-relative terms this sweeps roughly 2x to
#  16x the stroke width, and the crossing is expected near 3-7x.
# ---------------------------------------------------------------------------
SURFACE_PERIOD_MIN_PX = 6.0
SURFACE_PERIOD_MAX_PX = 48.0
SURFACE_PERIOD_RUNGS = 5


def surface_periods_px(rungs: int = SURFACE_PERIOD_RUNGS) -> tuple:
    """The swept axis: log-spaced rendered periods, in pixels."""
    n = max(2, int(rungs))
    ratio = SURFACE_PERIOD_MAX_PX / SURFACE_PERIOD_MIN_PX
    return tuple(round(SURFACE_PERIOD_MIN_PX * ratio ** (i / (n - 1)), 3)
                 for i in range(n))


SURFACE_PERIODS_PX = surface_periods_px()


def freq_for_period(period_px: float, tile_px: int) -> float:
    """Cycles across a tile that render at `period_px` pixels.

    This is the whole point of declaring the axis in pixels: the caller says
    what the surface should LOOK like at the pixel scale, and the frequency
    follows from whatever tile that scene happened to draw.
    """
    p = max(1e-6, float(period_px))
    return float(tile_px) / p


def scale_for_frequency(freq: float) -> str:
    """Name the scale band containing `freq` (including explicit probes)."""
    f = float(freq)
    for name, (lo, hi) in SCALE_BANDS.items():
        if lo <= f < hi or (name == SCALE_NAMES[-1] and f == hi):
            return name
    return "below_coarse" if f < SCALE_BANDS["coarse"][0] else "above_fine"


def _two_colours(rng, c: int):
    """The pattern's two levels: an EVEN colour, and a second one a random
    distance away from it.

    THE CENTRE IS DRAWN FIRST. Drawing two endpoints independently and then
    pushing them apart — the first version — makes the tile's mean colour the
    average of two uniforms, which is TRIANGULAR: measured, per-channel spread
    0.419/0.445/0.415 against 0.577 for an even draw. Muted surfaces came up
    far more often than saturated ones, so the patterns had a house style. This
    is the same defect, and the same fix, as the void's colour draw; see
    noise._even_colour.

    The MINIMUM separation stays. Two colours drawn freely are sometimes nearly
    identical, and such a tile is a flat patch with the declared frequency in
    name only — a run whose surface is occasionally featureless is one whose
    shortcut audit passes on average and leaks on individual canvases.
    """
    m = rng.uniform(-1.0, 1.0, size=c).astype(np.float32)
    d = rng.normal(size=c).astype(np.float32)
    n = float(np.linalg.norm(d)) or 1.0
    d = d / n
    # how far apart the two levels sit, and how the gap straddles the centre
    gap = float(rng.uniform(0.6, 1.4))
    t = float(rng.uniform(0.0, 1.0))
    a = np.clip(m - d * gap * t, -1.0, 1.0).astype(np.float32)
    b = np.clip(m + d * gap * (1.0 - t), -1.0, 1.0).astype(np.float32)
    return a, b


def _aa(signed: np.ndarray, grad_per_px: float) -> np.ndarray:
    """A hard sign test turned into ONE-PIXEL COVERAGE, analytically.

    THE SURFACE WAS ALIASED AND THE FIGURES ARE NOT ANY MORE. Every family
    below used to end in a `floor`, a `%` or a `<` — a hard step — so the
    background carried jagged edges whose exact position was quantised to the
    pixel grid, which is the same defect that was holding the figures' minimum
    size three times higher than it needed to be. A surface the model can
    localise to a pixel and a figure it can localise to a third of one is not
    a fair comparison between the two.

    `signed` is any smooth function whose ZERO CROSSING is the boundary and
    which is positive on the inked side. `grad_per_px` is how fast that
    function moves per pixel near the crossing, so `signed / grad_per_px` is a
    distance in pixels and the ramp is the same one the strokes use.

    Andrew 2026-08-02: "The background should also do all of this."
    """
    # THE GRADIENT MAY VARY ACROSS THE TILE. `spokes` is angular, so its
    # period in pixels grows with distance from the centre and the ramp has to
    # widen with it — a single scalar would leave the middle aliased and the
    # rim a smear. Accepts either.
    # HARD, NOT RAMPED. The surface is an image the experiment tests on and
    # images are not altered — the same rule that took the anti-aliasing back
    # out of the figures. Andrew 2026-08-02: "no alterations should be made to
    # images that are tested on."
    #
    # The signed form each family is written in is KEPT, because it is a better
    # description of the pattern than the `floor`/`%`/`<` expressions it
    # replaced, and because the ramp is one line away if it is ever wanted.
    del grad_per_px
    return (np.asarray(signed, dtype=np.float32) > 0.0).astype(np.float32)


def _field(rng, family: str, h: int, w: int, freq: float) -> np.ndarray:
    """A [h,w] COVERAGE field in [0,1] — how much of each pixel takes level 1.

    It used to return a hard {0,1} choice. See `_aa` for why that had to go.

    `freq` is cycles across the tile, so it is comparable across families —
    "eight stripes" and "eight rings" put the same amount of edge in the frame,
    which they would not if each family measured frequency its own way.

    THE ORIENTATION IS CONTINUOUS, drawn from the full half-turn, which is the
    complete set of distinct axes for a pattern with no head or tail. Nothing
    here snaps to a grid of angles.
    """
    ys, xs = np.mgrid[0:h, 0:w]
    side = max(1, min(int(h), int(w)))
    u = xs.astype(np.float32) / max(1, w)
    v = ys.astype(np.float32) / max(1, h)
    ang = float(rng.uniform(0.0, np.pi))
    ph = float(rng.uniform(0.0, 1.0))
    ca, sa = np.cos(ang), np.sin(ang)
    p = u * ca + v * sa                       # along the pattern's axis
    q = -u * sa + v * ca                      # across it

    # cycles per pixel, and the gradient of a unit-amplitude cosine at its
    # zero crossing, both in pixel units
    cpp = float(freq) / side
    gcos = 2.0 * np.pi * cpp

    if family == "stripes":
        return _aa(np.cos(2 * np.pi * (p * freq + ph)), gcos)
    if family == "waves":
        # THE AXIS ITSELF UNDULATES, so the edge is curved everywhere rather
        # than straight everywhere — the one thing every other family shares.
        wob = 0.15 * np.sin(2 * np.pi * (q * freq * 0.5 + ph))
        return _aa(np.cos(2 * np.pi * (p * freq + wob + ph)), gcos * 1.2)
    if family == "grid":
        # Lines, not blocks: a thin cross-hatch, so the material zone carries
        # STROKES like the figures do. Duty cycle fixed at 1/5 of a period.
        da = 0.2 - np.abs(((p * freq + ph) % 1.0) - 0.5) * 2.0 * 0.5
        db = 0.2 - np.abs(((q * freq + ph) % 1.0) - 0.5) * 2.0 * 0.5
        return _aa(np.maximum(da, db), cpp)
    if family == "plaid":
        # TWO FREQUENCIES CROSSED, an octave apart, so the surface has
        # structure at two scales at once — the only family that does.
        da = 0.18 - np.abs(((p * freq + ph) % 1.0) - 0.5)
        db = 0.18 - np.abs(((q * freq * 0.5 + ph) % 1.0) - 0.5)
        return _aa(np.maximum(da, db), cpp)
    if family == "checker":
        return _aa(np.cos(2 * np.pi * (p * freq + ph))
                   * np.cos(2 * np.pi * (q * freq + ph)), gcos * 0.7)
    if family == "rings":
        cy = float(rng.uniform(0.25, 0.75))
        cx = float(rng.uniform(0.25, 0.75))
        r = np.sqrt((u - cx) ** 2 + (v - cy) ** 2)
        return _aa(np.cos(2 * np.pi * (r * freq + ph)), gcos)
    if family == "spokes":
        # ANGULAR rather than radial: the period varies with distance from the
        # centre, so one tile carries every rendered period at once. Nothing
        # else here does that, and it is the surface a rotation ruler should be
        # read against.
        cy = float(rng.uniform(0.3, 0.7))
        cx = float(rng.uniform(0.3, 0.7))
        th = np.arctan2(v - cy, u - cx)
        rad = np.maximum(np.sqrt((u - cx) ** 2 + (v - cy) ** 2), 1e-3)
        n = max(2.0, np.round(freq))
        return _aa(np.cos(n * th + 2 * np.pi * ph),
                   np.maximum(n / (side * rad), 1e-6) * 2.0)
    if family == "dots":
        a = (p * freq + ph) % 1.0 - 0.5
        b = (q * freq + ph) % 1.0 - 0.5
        return _aa(0.3 - np.sqrt(a * a + b * b), cpp)
    if family == "hexdots":
        # A HEXAGONAL lattice, which is the other regular packing of the plane
        # and is not reachable by any square-grid family here.
        rowa = (q * freq * 0.866 + ph)
        shift = 0.5 * (np.floor(rowa) % 2)
        a = (p * freq + ph + shift) % 1.0 - 0.5
        b = rowa % 1.0 - 0.5
        return _aa(0.3 - np.sqrt(a * a + b * b), cpp)
    if family == "zigzag":
        # A TRIANGLE wave: straight edges that reverse direction, so the
        # surface has corners without having a lattice.
        tri = np.abs(((q * freq * 0.5 + ph) % 1.0) - 0.5) * 2.0
        return _aa(np.cos(2 * np.pi * (p * freq + tri * 0.5 + ph)), gcos * 1.3)
    raise ValueError(f"unknown pattern family {family!r}")


def build(rng, h: int, w: int, family: str | None = None,
          freq: float | None = None, scale: str | None = None,
          channels: int = 3, period_px: float | None = None):
    """One pattern tile [C,h,w] in [-1,1], plus the parameters it used.

    Returns (tile, info). `info` carries family, named scale, exact frequency,
    and the physical period in pixels.  If scale is omitted, coarse, medium,
    and fine are sampled with equal probability rather than letting the wider
    numeric band dominate.

    `period_px` names the RENDERED period directly and derives the frequency
    from this tile's size. It is the swept axis (see SURFACE_PERIODS_PX); the
    named bands remain for the training mixture and for reading v8 rows.
    """
    if family is None:
        family = str(rng.choice(np.array(FAMILIES, dtype=object)))
    if period_px is not None:
        if freq is not None:
            raise ValueError("give period_px or freq, not both — they are the "
                             "same quantity and disagreeing is not meaningful")
        freq = freq_for_period(period_px, min(int(h), int(w)))
    if freq is None:
        if scale is None:
            scale = str(rng.choice(np.array(SCALE_NAMES, dtype=object)))
        if scale not in SCALE_BANDS:
            raise ValueError(f"unknown pattern scale {scale!r}")
        lo, hi = SCALE_BANDS[scale]
        freq = float(rng.uniform(lo, hi))
    elif scale is None:
        scale = scale_for_frequency(freq)
    elif scale not in SCALE_BANDS:
        raise ValueError(f"unknown pattern scale {scale!r}")
    f = _field(rng, family, h, w, freq).astype(np.float32)
    c0, c1 = _two_colours(rng, channels)
    tile = (c0[:, None, None] * (1.0 - f)[None]
            + c1[:, None, None] * f[None]).astype(np.float32)
    period_px = float(min(h, w)) / float(freq)
    return np.clip(tile, -1.0, 1.0), {
        "family": family,
        "scale": scale,
        "freq": round(float(freq), 3),
        "period_px": round(period_px, 3),
    }
