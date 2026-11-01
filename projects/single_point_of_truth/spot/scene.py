# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/scene.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/scene.py
#  Used by   : train.py (batches), zones.py (evaluation), gui.py, tests.
#  Uses      : numpy; spot/{noise,solids,patterns,determinism}.
#  Description:
#    THE FOUR-ZONE SCENE. Every canvas is built from named regions and the
#    region of every pixel is known exactly — not estimated, not eroded from a
#    damaged mask, but generated:
#
#      VOID     the random field. Isotropic, evenly coloured, NO LINES.
#      PATTERN  a set pattern of declared frequency: the surface.
#      PARTNER  the outline of a DIFFERENT generated figure. It is a training
#               negative on void and an unseen figure on the test surface.
#      LABEL    the outline of the TRAINING figure. The only +1 in training.
#
#    WHY A FOURTH ZONE. Andrew asked for three levels — void, material, label.
#    PARTNER is split out of the material because it is the level that decides
#    the question. A model that has learned "there is a line here" scores the
#    partner's strokes exactly like the label's. A model that has learned the
#    FIGURE scores them like the pattern. Rolled into one material number those
#    two are indistinguishable, and that is the failure that has recurred in
#    every previous form of this experiment. label_minus_partner is the finding.
#
#    THE SECOND FIGURE IS NOT A COUNTERPART. It used to be the closest
#    edge-count match, a declared pairing. Andrew 2026-08-02: "one solid is
#    never the opposite of another they all have parts of each other and it
#    creates a unwanted seperation point that fucks the rest of the data."
#    The test scene now takes some other figure from its own counter, so across
#    a run the truth is seen beside every figure on the roster in turn and none
#    of them is named its opposite. See solids.other_figure.
#
#    WHERE EACH FORM IS USED — the material got reversed twice in the previous
#    design, so it stays written down:
#      TRAINING          no_pattern=True. The truth solid on the random void,
#                        full stop. No surface, no partner.
#      TRAINING NEGATIVE no_pattern=True with the PARTNER as the figure, and
#                        every pixel -1. This is what stops "a line is truth".
#      MEMORIZATION EVAL no_pattern=True, same as training.
#      TEST              pattern + a figure met in NEITHER training role. The
#                        trained figure is absent; nothing should score +1.
#      PATTERN NEGATIVE  the bare pattern in void, every pixel -1.
#
#    NOTHING IS EVER RESAMPLED. Figures are rasterised at the size they are
#    drawn, so there is no interpolation, no blur, and no resolution to lose.
#    The whole class of defect that came from storing a picture at one size and
#    drawing it at another cannot occur here.
#  User intention (Andrew 2026-07-26):
#    "For the training target we are going to use a outline of a platonic solid
#    against the background to where the pixels of the solid outline are the
#    positive ... Then instead of material we will use set patterns with a
#    different platonic solid projection on it. Both with the random background
#    as before."
# ============================================================================
from __future__ import annotations

import numpy as np

from spot.determinism import counter_rng
from spot import patterns as pat_mod
from spot import solids as sol_mod
from spot import motion as motion_mod

VOID, PATTERN, PARTNER, LABEL = 0, 1, 2, 3      # zone ids, in depth order

# Back-compat alias: the surface used to be called MATERIAL.
MATERIAL = PATTERN

_INK: dict = {}


_INK_STEP = 16


def _ink_target(a: str, b: str, size: int, fill: float):
    """Cached common line-length target for a solid and its partner.

    THE KEY IS QUANTISED and that is the point. The figure size is drawn from a
    continuous range, so keying the cache on the exact size meant ~190 distinct
    keys and a miss on nearly every canvas — measured, 29 entries after 30
    canvases, at 1.3 ms of pointless projection each. A cache that never hits
    is just a slower function with a memory leak attached.

    Quantising to 16px is safe because of what the target is FOR: both figures
    in a canvas must get the SAME target so neither can be found by line
    density. They are looked up with the same key, so they still do. The target
    being computed for a size 15px away changes both figures identically, which
    is no difference at all.
    """
    key = (a, b, int(size) // _INK_STEP, round(fill, 4))
    if key not in _INK:
        _INK[key] = sol_mod.pair_ink_px(
            a, b, max(_INK_STEP, (int(size) // _INK_STEP) * _INK_STEP), fill)
    # scale the cached target to the size actually asked for, so the two
    # figures stay matched AND the figure does not change size with the bucket
    bucket = max(_INK_STEP, (int(size) // _INK_STEP) * _INK_STEP)
    return _INK[key] * (float(size) / bucket)


def _canvas_hw(cfg):
    m = max(1, int(cfg.aug_context_canvas_multiplier))
    return cfg.image_size * m, cfg.image_size * m


def _void_field(cfg, counter, stream):
    from spot.noise import void as _void
    C = cfg.channels
    H, W = _canvas_hw(cfg)
    return _void(cfg, counter, stream + "-bg", (C, H, W))


def _stroke_colour(cfg, rng, region, channels: int):
    """THE COLOUR FIELD. Defined once, in spot/motion.py, and used from here.

    Both figures use THIS function, so neither can be found by being the
    higher-contrast one. Kept as a named wrapper rather than inlined because
    the test scene calls it twice against a shared reference and that pairing
    is load-bearing — see the chroma-leak note below.
    """
    return motion_mod.draw_colour(cfg, rng, region, channels)


def clip_window(top: int, left: int, side: int, H: int, W: int):
    """The on-canvas part of a figure's box: (y0, y1, x0, x1) or None.

    ONE DEFINITION, USED BY EVERY PLACE THAT INDEXES BY A FIGURE'S BOX. Since
    scene_version 11 the figure's centre can land on any pixel, so `top` and
    `left` are routinely negative — and numpy does not raise on a negative
    index, it WRAPS. `canvas[:, -30:-10]` is a real patch from the BOTTOM of the
    canvas, and `canvas[:, -5:19]` is empty. Three call sites index by this box:
    the ink paste, the zone paste, and the colour field's background region.
    Each got it wrong differently — the pastes would have drawn the figure at
    the far edge, and the colour field would have measured the contrast floor
    against a background the figure is not sitting on, or against nothing at
    all and skipped the floor entirely because `NaN < floor` is False.
    """
    y0, x0 = max(0, top), max(0, left)
    y1, x1 = min(H, top + side), min(W, left + side)
    if y1 <= y0 or x1 <= x0:
        return None
    return y0, y1, x0, x1


def _place(rng, outer: int, inner: int):
    """Top-left for an `inner` square inside an `outer` one."""
    if inner >= outer:
        return 0, 0
    return (int(rng.integers(0, outer - inner + 1)),
            int(rng.integers(0, outer - inner + 1)))


# NO TILE RESAMPLER. There was one — nearest-neighbour, to resize a pinned
# tile to each scene's figure size. With the surface drawn fresh at the size it
# is needed, nothing is ever resampled, which is the same property the figures
# have and one less place for a blur cue to enter.


def render(cfg, figure: str, counter: int, stream: str, *,
           motion=None, partner: str | None = None, zone: int = LABEL,
           size_range=None, overhang=None):
    """ONE FIGURE ON THE VOID, FROM AN EXPLICIT MOVEMENT RECORD.

    Returns (canvas, zones, motion) — the motion is handed back so a caller can
    vary ONE of its fields and rebuild, which is the whole mechanism behind the
    field study in spot/motion.py.

    THE VOID COMES FROM THE COUNTER AND THE FIGURE COMES FROM THE MOTION, and
    keeping those separate is the point. A field study needs the SAME
    background under every variant — if the void moved too, the spread being
    measured would be the void's and not the field's. Passing `motion=None`
    draws one from the counter, so an ordinary scene is still a pure function
    of its counter and nothing about determinism changes.
    """
    C = int(cfg.channels)
    H, W = _canvas_hw(cfg)
    # `partner` IS ACCEPTED AND IGNORED. There is no partner any more — see the
    # note in solids.py. This function draws ONE figure alone, and the only
    # thing the pairing was still doing here was shrinking it to an absent
    # figure's ink. The keyword survives so existing callers and stored scene
    # specs do not have to be rewritten to say nothing.
    del partner
    canvas, _fams = _void_field(cfg, counter, stream)
    zones = np.zeros((H, W), dtype=np.int64)

    def region_fn(size, placement):
        """The patch the figure will sit on. The colour field needs it, and it
        is not known until size and placement are drawn — so it is computed from
        those two coordinates rather than passed in."""
        probe = motion_mod.Motion(size=size, placement=placement,
                                  orientation=np.eye(1), colour=np.zeros(C),
                                  width=1.0)
        t0, l0, s0 = motion_mod.geometry_of(cfg, figure, probe,
                                            overhang=overhang)
        # Taken from the ARRAY being indexed rather than from names in scope:
        # this helper is defined in two functions and only one of them has
        # H, W bound. It also cannot disagree with what it is slicing.
        win = clip_window(t0, l0, s0, *canvas.shape[-2:])
        if win is None:
            # Nothing of the figure is on screen. The whole canvas is the only
            # honest background to judge contrast against — an empty patch
            # gives a NaN mean, and `NaN < floor` is False, so the contrast
            # floor would be SKIPPED without a word and the figure could come
            # out invisible against the void.
            return canvas
        y0, y1, x0, x1 = win
        return canvas[:, y0:y1, x0:x1]

    if motion is None:
        rng = counter_rng(cfg.seed, counter, stream + "-motion")
        motion = motion_mod.draw(cfg, rng, figure, region_fn,
                                 size_range=size_range)

    top, left, side = motion_mod.geometry_of(cfg, figure, motion,
                                             overhang=overhang)
    fill = float(getattr(cfg, "solid_fill", 0.80))
    # THE FIGURE IS DRAWN AS ITSELF. NO PARTNER INK TARGET HERE.
    #
    # Andrew 2026-08-02: "They should not need partners they need to be able to
    # stand on their own. Get rid of that", and again: "It needs to be its own
    # thing the same as every other platonic solid."
    #
    # This function draws ONE FIGURE ALONE ON THE VOID — it is the training
    # positive, the colour twin and the memorization probe. There is no second
    # figure in the picture. Matching total line length to an ABSENT figure
    # cannot remove a density cue, because there is nothing to be told apart
    # from; all it does is shrink the figure. Measured: a dodecahedron was
    # scaled to the icosahedron's ink and drawn at a smaller extent than every
    # other figure at the same nominal size, so "size" meant something
    # different for it than for its neighbours on the complexity ladder.
    #
    # It also contradicted the scale table outright. spot/expressible.py
    # derives each figure's floor with the figure at ITS OWN EXTENT, so the
    # per-figure trained band was computed for one drawing and applied to
    # another.
    #
    # THE INK MATCH SURVIVES WHERE IT EARNS ITS PLACE — `build`'s test scene,
    # which puts TWO figures on ONE tile. There, density really would identify
    # which is which, and both are present to be matched. That is the case
    # Andrew left standing with "I will let you keep your partners for now".
    # ROTATED IN ITS OWN DIMENSION. A 4D polytope turned by a 3D rotation would
    # only ever be seen from one slice of its orientations; a 2D polygon turned
    # by one would stop being equilateral in the picture.
    # THE FIGURE IS FITTED AT ITS EXACT FRACTIONAL SIZE, into a whole-pixel box.
    exact = motion_mod.side_exact(cfg, motion)
    pts, edges = sol_mod.project(figure, motion.orientation, exact, fill)
    # centre the fractional figure inside the integer box
    pts = pts + (side - exact) / 2.0
    # THE MASK IS EXACTLY THE PIXELS THAT WERE DRAWN. NOTHING IS BLENDED.
    #
    # This was briefly an anti-aliased coverage blend, on the reasoning that a
    # pixel at 40% coverage carries the sub-pixel edge position a threshold
    # deletes — measured in isolation as worth 3x on the size at which a figure
    # is distinguishable. Two things were wrong with it.
    #
    # It ALTERED THE IMAGE, which this experiment does not do. Andrew
    # 2026-08-02: "no alterations should be made to images that are tested on."
    # The header of solids.py has said the same since the figures were first
    # generated: a soft edge is a gradient and a gradient is a cue, and the
    # target should never have to guess what a 40%-line pixel is.
    #
    # And IT DID NOT WORK. Rebuilt against the real statistic, the floors moved
    # between -6% and +2% — noise. The isolated test that promised 3% had no
    # centroid registration, and the real measurement already registers each
    # figure on its ink centroid, which was taking that headroom by other means.
    m = sol_mod.stroke_mask(pts, edges, side,
                            motion_mod.stroke_px(cfg, motion, side))
    # CLIPPED EXPLICITLY, BECAUSE NUMPY WRAPS NEGATIVE INDICES.
    #
    # The figure's centre can now land on any pixel of the canvas, so `top` and
    # `left` are routinely negative and `top + side` routinely past the edge.
    # `canvas[:, -5:19]` is not "the first 19 rows with 5 cut off" — it is an
    # empty slice, and `canvas[:, -5:]` is the BOTTOM five rows. Pasting through
    # a raw slice would silently put the figure's top edge along the canvas's
    # bottom and train on it as truth. This computes the overlap, crops the
    # stroke mask to match, and writes only what is really on screen.
    win = clip_window(top, left, side, *zones.shape)
    if win is not None:
        y0, y1, x0, x1 = win
        sub = m[y0 - top:y1 - top, x0 - left:x1 - left]
        canvas[:, y0:y1, x0:x1][:, sub] = \
            np.asarray(motion.colour, dtype=np.float32)[:, None]
        zones[y0:y1, x0:x1][sub] = zone
    # A FIGURE ENTIRELY OFF-CANVAS IS LEFT AS BARE VOID rather than forced back
    # into frame. With the overhang at 0.5 the centre is always on the canvas,
    # so this cannot happen for a positive; it is guarded because a later
    # overhang above 0.5 would make it possible, and a silently re-centred
    # figure would be a positive whose placement was not the one recorded.
    return canvas.astype(np.float32), zones, motion


def region_for(cfg, figure: str, counter: int, stream: str, motion):
    """The patch a given motion's figure sits on, for a colour study that must
    apply the contrast floor against the same background the base used."""
    canvas, _f = _void_field(cfg, counter, stream)
    top, left, side = motion_mod.geometry_of(cfg, figure, motion)
    # CLIPPED, for the reason given in `render`: a raw negative slice here would
    # hand the colour field a patch from the wrong side of the canvas, so the
    # contrast floor would be computed against a background the figure is not
    # actually sitting on.
    win = clip_window(top, left, side, *canvas.shape[-2:])
    if win is None:
        return canvas
    y0, y1, x0, x1 = win
    return canvas[:, y0:y1, x0:x1]


def build(cfg, truth: str, counter: int, stream: str, *,
          partner: str | None = None, no_pattern: bool = False,
          truth_is_label: bool = True, size_range=None, overhang=None):
    """One scene. Returns (canvas [C,H,W], zones [H,W] of 0/1/2/3).

    `no_pattern=True` puts the figure straight on the random void: this is what
    training and the memorization probe use.

    `truth_is_label=False` marks the figure PARTNER instead of LABEL — that is
    a training NEGATIVE, a figure that is not the truth, so nothing is +1.
    """
    C = cfg.channels
    H, W = _canvas_hw(cfg)
    rng = counter_rng(cfg.seed, counter, stream + "-scene")
    # THE SECOND FIGURE IS SOME OTHER FIGURE, NOT THIS ONE'S OPPOSITE.
    #
    # Andrew 2026-08-02: "one solid is never the opposite of another they all
    # have parts of each other and it creates a unwanted seperation point that
    # fucks the rest of the data."
    #
    # It used to be `PARTNER[truth]` — a fixed pairing — so every test scene
    # this cell ever built put the SAME other figure on the tile, and whatever
    # the model did about that one figure became the false-alarm number for the
    # whole roster. Now the counter picks, so across a run the truth is seen
    # beside every other figure in turn and none of them is named its
    # counterpart.
    # FALSY, NOT JUST None. The training path now carries partner="" — there
    # is no partner — and "" is not None, so a bare `is None` check let an
    # empty string through as a figure name and `project` raised
    # `unknown solid ''`. Any falsy value means "unset".
    if not partner:
        partner = sol_mod.other_figure(truth, counter)

    if no_pattern:
        # ONE FIGURE, STRAIGHT ON THE VOID, DRAWN THROUGH THE MOVEMENT FIELDS.
        # Every pixel is either stroke or void; there is no third region, and
        # zones.read reports the pattern and partner levels as empty rather
        # than inventing a number for them.
        c, z, _m = render(cfg, truth, counter, stream, partner=partner,
                          size_range=size_range, overhang=overhang,
                          zone=(LABEL if truth_is_label else PARTNER))
        return c, z

    canvas, _fams = _void_field(cfg, counter, stream)
    zones = np.zeros((H, W), dtype=np.int64)

    # EACH FIGURE IS DRAWN AT ITS OWN SIZE, FROM ITS OWN BAND.
    #
    # Andrew 2026-08-02: "all the platonic solids and the sphere and the 2d
    # images should stand on their own."
    #
    # IT USED TO BE A FRACTION OF THE TILE, AND THAT WAS THE LAST PLACE A
    # FIGURE WAS NOT ITSELF. The tile got a size, both figures were drawn at
    # 60% of it, and then both were shrunk again to a shared ink target.
    # Measured on this exact scene: a cube came out with a 14 px extent — 178
    # stroke pixels against 18 hole pixels inside its own box — so far below
    # the 51 px floor at which a cube is distinguishable at all that
    # `reform.read` refused the scene outright and the combined-map test read
    # None. The figure the test was asking about was not a cube.
    #
    # Now each figure's size comes from ITS OWN band A (spot/expressible.py
    # derives the floor; motion.size_bounds turns it into a range), so a
    # hypercube6 is drawn big enough to be a hypercube6 and a triangle is not
    # blown up to match it.
    fig_sizes = {}
    for name in (truth, partner):
        if name not in fig_sizes:
            fig_sizes[name] = max(
                8, int(round(H * motion_mod.draw_size(cfg, rng, size_range,
                                                      figure=name))))
    width = motion_mod.draw_width(cfg, rng)
    fill = float(getattr(cfg, "solid_fill", 0.80))

    # ---- THE TEST SCENE: pattern, then the two figures on it ------------
    #
    # THE TILE IS SIZED TO HOLD THEM, rather than them being sized to fit it.
    # `figure_fraction` is now the share of the tile ONE figure occupies, which
    # is what it always claimed to be — read backwards, from the figures out.
    frac = float(getattr(cfg, "figure_fraction", 0.60))
    # AND IT NEVER COVERS THE WHOLE CANVAS — see cfg.test_surface_max_scale.
    # A tile that reaches every edge leaves no VOID zone, and a scene with no
    # void has nothing for the surface to be read against.
    cap = int(round(min(H, W) * float(
        getattr(cfg, "test_surface_max_scale", 0.85))))
    side = min(cap, max(24, int(round(max(fig_sizes.values()) / frac))))
    top, left = _place(rng, H, side)
    # FAMILY, FREQUENCY, PHASE AND BOTH COLOURS, all from this scene's rng.
    tile, _info = pat_mod.build(rng, side, side, channels=C)
    canvas[:, top:top + side, left:left + side] = tile
    zones[top:top + side, left:left + side] = PATTERN

    # NO SHARED INK TARGET. The two figures differ in total line length because
    # they are different figures, and that is a fact about them rather than a
    # cue to be flattened. The old match existed to stop "how much line is
    # here" identifying the truth — but it did so by drawing each figure as
    # something other than itself, and it also declared the two of them
    # comparable, which is the pairing Andrew removed: "one solid is never the
    # opposite of another."
    ink = None

    # BOTH STROKE COLOURS ARE DRAWN NOW, AGAINST THE SAME REFERENCE — the bare
    # pattern, before either figure is on it.
    #
    # Drawing them inside the loop was an asymmetry that took a measurement to
    # see. The partner is painted first, so the truth was then drawn against a
    # surround that already contained the partner's strokes: a different
    # reference, a different clip behaviour against the edges of the colour
    # cube, and a measurable difference in colourfulness. The audit caught it
    # at chroma AUC 0.760 — "which of these strokes is more saturated" would
    # have answered the objective outright.
    #
    # The two figures must be treated identically in every respect that is not
    # their shape. This is one of those respects.
    tile_ref = canvas[:, top:top + side, left:left + side]
    cols = {PARTNER: _stroke_colour(cfg, rng, tile_ref, C),
            LABEL: _stroke_colour(cfg, rng, tile_ref, C)}

    for name, zone in ((partner, PARTNER), (truth, LABEL)):
        # EACH FIGURE AT ITS OWN SIZE. They are no longer forced to match, so
        # the box is per figure and the placement is inside whatever room that
        # figure leaves on the tile.
        fig = min(side, fig_sizes[name])
        fy, fx = _place(rng, side, fig)
        ay, ax = top + fy, left + fx
        rot = motion_mod.draw_orientation(cfg, rng, name)
        col = cols[zone]
        pts, edges = sol_mod.project(name, rot, fig, fill, ink_px=ink)
        m = sol_mod.stroke_mask(pts, edges, fig, width)
        canvas[:, ay:ay + fig, ax:ax + fig][:, m] = col[:, None]
        # TRUTH IS PAINTED SECOND AND ITS ZONE OVERWRITES. Where the two
        # wireframes cross, the pixel belongs to whichever was drawn on top, so
        # the zone map and the picture never disagree.
        zones[ay:ay + fig, ax:ax + fig][m] = zone

    return canvas.astype(np.float32), zones


# THE TEST SURFACE IS NOT PINNED. There used to be a fixed_pattern_tile() here
# that built ONE tile — one family, one frequency, one colour pair — and reused
# it for every test scene in the whole run. The reasoning was that the test must
# differ from training in exactly one way, so the surface should not also be a
# fresh draw.
#
# That reasoning was redundant and the cost was real. Redundant, because every
# probe scene is already built from a FIXED COUNTER, so the determinism law
# alone makes the test set identical at every rung — pinning the tile on top
# added nothing that counter_rng was not already guaranteeing. Costly, because
# it meant every test canvas in a week-long run wore the same striped surface in
# the same two colours (measured: family "stripes", freq 15.4, mean colour
# -0.47/+0.16/+0.44, forever). A surface that is always the same two colours is
# also its own small leak: "is this pixel one of those two colours" identifies
# the pattern zone exactly.
#
# Andrew 2026-07-26: "It needs to use a random color for the patterns and
# training and test things." The pattern is now drawn from the scene's counter
# like everything else — family, frequency, phase and both colours — so it is
# random across scenes and identical across rungs, which is what was wanted from
# pinning in the first place.


def target_map(zones: np.ndarray) -> np.ndarray:
    """+1 on the truth solid's outline, -1 on everything else.

    The partner's strokes are -1. That is the entire objective: not "find a
    line" but "find THIS figure".
    """
    return np.where(zones == LABEL, 1.0, -1.0).astype(np.float32)


def colour_twins(cfg, figure: str, counter: int, stream: str, *,
                 partner: str | None = None, zone: int = LABEL,
                 copies: int = 2, size_range=None, overhang=None):
    """THE SAME SCENE, `copies` TIMES, DIFFERING ONLY IN THE STROKE COLOUR.

    Identical void, identical size, placement, orientation and width; identical
    zone mask; identical per-pixel target. The one thing that moves is colour.

    WHY THIS EXISTS. Colour was randomised per sample from the start, which
    makes it non-diagnostic ON AVERAGE — and that is not the same as making the
    model colour-invariant, because nothing in the objective ever compared two
    colours of the same figure. Session 20260727T115113 measured the result
    directly. Isolated field sensitivity, averaged over all 96 cells at 10,000
    positive examples:

        colour 0.135   width 0.019   orientation 0.014   size 0.011   place 0.005

    Colour moved the score seven to twenty-seven times more than any property
    of the SHAPE, and it was still the dominant field after falling from 0.473
    at the first rung. The model was largely a colour response, which is a
    complete explanation for the shape ruler returning the null distribution:
    a scalar with no shape content in it cannot be ordered by shape.

    Presenting the same figure twice under one gradient step turns "be
    colour-invariant" from something the model may eventually average its way
    into, into a term it is actually penalised for violating — both copies pull
    the same target from different colours, so any colour-dependent part of the
    map is pure loss. Nothing is thresholded and nothing is clamped: the
    pressure is continuous and it is the design, not a limit bolted on.
    """
    n = max(1, int(copies))
    canvas, zones, motion = render(cfg, figure, counter, stream,
                                   size_range=size_range, overhang=overhang,
                                   partner=partner, zone=zone)
    out = [(canvas, zones)]
    if n == 1:
        return out
    # A SEPARATE STREAM for the twin colours, so adding this cannot shift any
    # other draw. Determinism is law: the twin is a pure function of the same
    # counter, and the base scene is bit-identical to what v8 would have built.
    rng = counter_rng(cfg.seed, counter, stream + "-colour-twin")

    def region_fn(size, placement):
        probe = motion_mod.Motion(size=size, placement=placement,
                                  orientation=np.eye(1),
                                  colour=np.zeros(int(cfg.channels)),
                                  width=1.0)
        t0, l0, s0 = motion_mod.geometry_of(cfg, figure, probe,
                                            overhang=overhang)
        # Taken from the ARRAY being indexed rather than from names in scope:
        # this helper is defined in two functions and only one of them has
        # H, W bound. It also cannot disagree with what it is slicing.
        win = clip_window(t0, l0, s0, *canvas.shape[-2:])
        if win is None:
            # Nothing of the figure is on screen. The whole canvas is the only
            # honest background to judge contrast against — an empty patch
            # gives a NaN mean, and `NaN < floor` is False, so the contrast
            # floor would be SKIPPED without a word and the figure could come
            # out invisible against the void.
            return canvas
        y0, y1, x0, x1 = win
        return canvas[:, y0:y1, x0:x1]

    for twin in motion_mod.vary(cfg, motion, "colour", n - 1, rng, figure,
                                region_fn):
        c, z, _m = render(cfg, figure, counter, stream, motion=twin,
                          size_range=size_range, overhang=overhang,
                          partner=partner, zone=zone)
        out.append((c, z))
    return out


def scale_variants(cfg, figure: str, counter: int, stream: str, scales,
                   size_range=None, overhang=None,
                   partner: str | None = None, zone: int = LABEL) -> list:
    """The SAME scene's zone mask, RE-RENDERED at other figure sizes.

    Returns [(scale, zones), ...] for spot/reform.py's registration search,
    which needs to ask "did the picture re-form at slightly the wrong size"
    without that question being answered by a resampling artefact.

    RE-RENDERED, NEVER RESAMPLED. Scaling a wireframe mask by interpolation
    thins, breaks and aliases strokes that are only 2-4 px wide to begin with —
    the exact structure being measured. Asking the rasteriser for the figure at
    the other size is what the scene does for every canvas it draws, and it is
    the project's standing rule that nothing is ever resampled.

    Only the mask is wanted, so the void underneath is irrelevant and is drawn
    from the same counter anyway; the caller discards the canvas.
    """
    # THE BASE SCENE IS DRAWN ONCE. It was inside the loop, which rendered it
    # again for every scale — 2N renders where N+1 are needed, on a path that
    # runs for the trained network and all nine untrained controls at every one
    # of twelve rungs in every one of 132 cells.
    _c0, _z0, motion = render(cfg, figure, counter, stream,
                              size_range=size_range, overhang=overhang,
                              partner=partner, zone=zone)
    out = []
    for k in scales:
        k = float(k)
        _c, z, _m = render(cfg, figure, counter, stream,
                           motion=motion.replace(size=motion.size * k),
                           partner=partner, zone=zone)
        out.append((k, z))
    return out


def void_only(cfg, counter, stream):
    """A negative with no figure at all: pure void, -1 everywhere."""
    H, W = _canvas_hw(cfg)
    canvas, _f = _void_field(cfg, counter, stream)
    return canvas.astype(np.float32), np.zeros((H, W), dtype=np.int64)


def test_scene(cfg, figure: str, counter: int, stream: str,
               pattern_scale: str | None = None, return_info: bool = False,
               period_px: float | None = None,
               return_motion: bool = False, size_range=None):
    """THE TEST. A surface, with a figure on it that the model has NEVER MET,
    and NO trained figure anywhere in the frame.

    Andrew 2026-07-26: "The training shape should not be in the test."

    WHY THAT IS THE RIGHT TEST. While the trained figure was in the test scene,
    the test was asking the memorization question a second time in fancier
    clothes — of course the model finds the thing it trains on. With it removed
    the frame contains nothing that should score +1, and the question becomes
    the one that decides the premise:

        does it light up on a wireframe it has never seen?

    A model that has learned "a line is truth" scores these strokes like the
    trained figure's. A model that has learned THIS FIGURE scores them like the
    surface they sit on. The gap between the figure and the surface is the
    number, and it should fall toward zero as the model stops being an edge
    detector. Nothing here is +1, so there is no target to hit — only a false
    alarm to avoid.

    The figure is marked PARTNER, which target_map scores -1, and LABEL is
    empty by construction.
    """
    C = cfg.channels
    H, W = _canvas_hw(cfg)
    canvas, _f = _void_field(cfg, counter, stream)
    zones = np.zeros((H, W), dtype=np.int64)

    # TEST MOVES BY THE SAME CONTRACT AS TRAINING. A separate implementation
    # used to draw a material patch first and then shrink the figure to 60% of
    # it, limiting test figures to 15-45% of the canvas while training used
    # 25-75%. Placement also lived in a different nested coordinate system.
    # Both now call motion.draw, so scale, placement, intrinsic rotation,
    # colour, and width share the exact functions and ranges.
    motion_rng = counter_rng(cfg.seed, counter, stream + "-motion")
    pattern_rng = counter_rng(cfg.seed, counter, stream + "-pattern")
    built = {}

    def region_fn(size, placement):
        probe = motion_mod.Motion(
            size=size, placement=placement, orientation=np.eye(1),
            colour=np.zeros(C), width=1.0)
        top0, left0, side0 = motion_mod.geometry_of(
            cfg, figure, probe)
        # PERIOD IN PIXELS WINS WHEN GIVEN. The swept surface axis names what
        # the surface should look like at the pixel scale and lets the
        # frequency follow from this scene's tile — the named bands are cycles
        # per tile, so their rendered period drifted with figure scale, which
        # is exactly the quantity the v8 sign flip depends on.
        tile0, info0 = pat_mod.build(
            pattern_rng, side0, side0, channels=C,
            scale=None if period_px is not None else pattern_scale,
            period_px=period_px)
        built.update(
            top=top0, left=left0, side=side0, tile=tile0, info=info0)
        return tile0

    movement = motion_mod.draw(cfg, motion_rng, figure, region_fn,
                               size_range=size_range)
    # A MEASUREMENT SCENE: the figure stays wholly inside, like the
    # memorization probes, because the rulers read it against its own
    # extent and a clipped figure is not the figure they mean.
    top, left, side = motion_mod.geometry_of(cfg, figure, movement,
                                             overhang=0.0)
    # THE SURFACE GETS ITS OWN SIZE, INDEPENDENT OF THE FIGURE'S.
    #
    # It was built at exactly the figure's box, so the textured patch was ALWAYS
    # the same size as the thing standing on it — a cue the model could use, and
    # a question the test could never ask. Andrew 2026-08-02: "the background
    # should be variable in scale and size to the test image."
    #
    # LOG-UNIFORM, like the figure's own size: a multiplier is a ratio and equal
    # weight per doubling is what "variable in size" means across a 6x span.
    # Drawn on its OWN stream so adding it cannot shift any other field's draw —
    # determinism is law, and every existing scene stays a pure function of its
    # counter.
    bg_rng = counter_rng(cfg.seed, counter, stream + "-bg-size")
    lo = float(getattr(cfg, "test_bg_scale_min", 0.6))
    hi = float(getattr(cfg, "test_bg_scale_max", 3.5))
    factor = float(np.exp(bg_rng.uniform(np.log(lo), np.log(hi))))
    bg_side = max(2, min(int(round(side * factor)), min(zones.shape)))
    # CENTRED ON THE FIGURE, so the figure is always ON the surface rather than
    # beside it — the test is "an unseen figure on a surface", and a background
    # that had wandered off would be a different scene entirely.
    bg_top = top + (side - bg_side) // 2
    bg_left = left + (side - bg_side) // 2
    tile, pattern_info = pat_mod.build(
        counter_rng(cfg.seed, counter, stream + "-bg-tile"),
        bg_side, bg_side, channels=C,
        scale=None if period_px is not None else pattern_scale,
        period_px=period_px)
    pattern_info = dict(pattern_info)
    pattern_info["bg_scale_of_figure"] = round(factor, 4)
    pattern_info["bg_side_px"] = int(bg_side)
    top, left, side = bg_top, bg_left, bg_side
    # THE THIRD PLACE THAT INDEXES BY THE FIGURE'S BOX, and the one that raised
    # rather than corrupting: with the figure's centre free to land anywhere,
    # `top` is routinely negative and this assignment tried to broadcast a full
    # tile into an empty slice. The surface is cropped to the visible window for
    # the same reason the ink and zone pastes are.
    win = clip_window(top, left, side, *zones.shape)
    if win is not None:
        y0, y1, x0, x1 = win
        canvas[:, y0:y1, x0:x1] = tile[:, y0 - top:y1 - top, x0 - left:x1 - left]
        zones[y0:y1, x0:x1] = PATTERN
    # THE FIGURE IS DRAWN AT ITS OWN BOX, which `top/left/side` no longer hold —
    # they were reassigned to the surface above. Recovered explicitly rather
    # than reused, because silently drawing the figure at the surface's box
    # would resize the figure and nothing would say so.
    top, left, side = motion_mod.geometry_of(cfg, figure, movement,
                                             overhang=0.0)

    fill = float(getattr(cfg, "solid_fill", 0.80))
    pts, edges = sol_mod.project(
        figure, movement.orientation, side, fill,
        ink_px=_ink_target(figure, figure, side, fill))
    m = sol_mod.stroke_mask(pts, edges, side, movement.width)
    canvas[:, top:top + side, left:left + side][:, m] = \
        np.asarray(movement.colour, dtype=np.float32)[:, None]
    zones[top:top + side, left:left + side][m] = PARTNER
    result = (canvas.astype(np.float32), zones)
    extras = []
    if return_info:
        extras.append(pattern_info)
    if return_motion:
        extras.append(movement)
    return (*result, *extras)


def pattern_only(cfg, counter, stream, pattern_scale: str | None = None,
                 return_info: bool = False):
    """A NEGATIVE that is a bare surface: a pattern tile in the void, NO figure
    on it, every pixel -1.

    WHY THIS EXISTS. The pattern used to appear only at test time, so the model
    had never been told a surface is not truth — and it scored one at +0.927
    while putting the actual figure at -0.428. "A coherent coloured region is
    interesting" is the easiest thing for a small network to learn, and nothing
    in training contradicted it.

    THE POSITIVE SCENE IS UNCHANGED. The truth figure still sits on bare void
    with no surface under it — that was specified three times and got reversed
    twice, so it stays that way. This is a negative only: it teaches "a surface
    is not the figure" without ever putting a surface beneath the figure.
    """
    C = cfg.channels
    H, W = _canvas_hw(cfg)
    rng = counter_rng(cfg.seed, counter, stream + "-patneg")
    canvas, _f = _void_field(cfg, counter, stream)
    zones = np.zeros((H, W), dtype=np.int64)

    lo = float(getattr(cfg, "aug_context_min_scale", 0.25))
    hi = float(getattr(cfg, "aug_context_max_scale", 0.75))
    side = max(24, int(round(H * float(rng.uniform(lo, hi)))))
    top, left = _place(rng, H, side)
    tile, pattern_info = pat_mod.build(
        rng, side, side, channels=C, scale=pattern_scale)
    canvas[:, top:top + side, left:left + side] = tile
    # Marked PATTERN, which target_map scores -1 exactly like the void. The zone
    # id is kept rather than flattened to VOID so zones.read can report what the
    # model does to a bare surface separately from what it does to noise.
    zones[top:top + side, left:left + side] = PATTERN
    result = (canvas.astype(np.float32), zones)
    return (*result, pattern_info) if return_info else result
