# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_scene_solids.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_scene_solids.py
#  Used by   : the test suite.
#  Uses      : numpy; spot/{config,solids,patterns,scene,zones}.
#  Description:
#    THE GUARDS ON THE GENERATED SCENE.
#
#    Every one of these exists because the corresponding thing went wrong in
#    the photographed version of this experiment, or would have:
#
#      * the solid tables are EXACT — the complexity axis is only a ladder if
#        6/12/12/30/30 is what actually gets drawn;
#      * TRAINING CARRIES NO PATTERN AND NO PARTNER — this was reversed twice,
#        the second time after being written in capitals, so it is pinned;
#      * a NEGATIVE contains no +1 anywhere;
#      * no cheap statistic separates truth strokes from partner strokes,
#        which is the whole reason the partner is the edge-count twin;
#      * every canvas is a pure function of its counter.
#  User intention (Andrew 2026-07-26):
#    "This way there will be no way that the outside factors of selection of
#    data can change the result."
# ============================================================================
from __future__ import annotations

import numpy as np

from pathlib import Path

from spot.config import SpotConfig
from spot import scene as S
from spot import solids as SOL
from spot import motion as M
from spot.determinism import counter_rng

# Small canvas: these guards are about structure, not scale, and the suite has
# to stay fast enough that it actually gets run.
def _cfg(**kw):
    import dataclasses
    return dataclasses.replace(SpotConfig(), image_size=32,
                               aug_context_canvas_multiplier=4, **kw)


def _auc(pos, neg):
    x = np.concatenate([pos, neg])
    r = np.argsort(np.argsort(x)) + 1.0
    n1, n0 = len(pos), len(neg)
    return float((r[:n1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def _window_stats(c, z, zone, n, rng, k=11):
    r = k // 2
    ys, xs = np.where(z == zone)
    keep = (ys >= r) & (ys < c.shape[1] - r) & (xs >= r) & (xs < c.shape[2] - r)
    ys, xs = ys[keep], xs[keep]
    out = []
    if not len(ys):
        return out
    for i in rng.choice(len(ys), size=min(n, len(ys)), replace=False):
        w = c[:, ys[i] - r:ys[i] + r + 1, xs[i] - r:xs[i] + r + 1]
        g = w.mean(0)
        sm = (np.corrcoef(g[:, :-1].ravel(), g[:, 1:].ravel())[0, 1]
              if g.std() > 1e-6 else 0.0)
        out.append({
            "smooth": 0.0 if np.isnan(sm) else float(sm),
            "chroma": float(w.std(0).mean()),
            "edge": float(np.sqrt((np.diff(g, axis=0) ** 2).mean()
                                  + (np.diff(g, axis=1) ** 2).mean())),
            "contrast": float(g.std()),
            "ink": float((np.abs(g - np.median(g)) > 0.3).mean()),
        })
    return out


def test_solid_tables_are_exact():
    """The complexity axis is only a ladder if these numbers are what is drawn.
    Edges are derived from the vertex set by minimum separation rather than
    hand-listed, so this is the guard on that derivation."""
    for name, expect in SOL.EXPECTED.items():
        c = SOL.counts(name)
        assert (c["vertices"], c["edges"], c["faces"]) == expect, (name, c)


# THE EDGE-COUNT PAIRING IS GONE, AND SO ARE ITS GUARDS.
#
# `test_the_partner_is_edge_count_matched_where_one_exists`, the `_PINNED`
# table and the `_same_picture` helper all lived here to police WHICH figure
# was declared each figure's opposite. Andrew 2026-08-02: "one solid is never
# the opposite of another they all have parts of each other and it creates a
# unwanted seperation point that fucks the rest of the data." There is no
# pairing to police. What replaced those guards is
# `test_a_lone_figure_is_not_scaled_to_an_absent_partner` at the bottom of
# this file, which asserts the thing that actually matters now: every figure
# is drawn as itself.

def test_the_second_figure_is_unpaired_and_never_the_truth():
    """A test scene needs SOME other figure on the tile. It must not be a
    declared counterpart, and over counters it must reach the whole roster —
    a fixed pairing meant every test scene a cell ever built showed the same
    one, so the false-alarm number was about that figure alone."""
    for f in SOL.ALL_FIGURES:
        seen = {SOL.other_figure(f, c) for c in range(len(SOL.ALL_FIGURES))}
        assert f not in seen, f
        assert seen == set(SOL.others(f)), (f, sorted(seen))
        assert SOL.other_figure(f, 0) in SOL.ALL_FIGURES
        assert SOL.other_figure(f, 0) != f


def test_training_carries_no_pattern_and_no_partner():
    """REVERSED TWICE in the photographed version. Pinned."""
    cfg = _cfg()
    for solid in SOL.SOLIDS:
        for i in range(4):
            _c, z = S.build(cfg, solid, 1000 + i, "pos", no_pattern=True)
            assert (z == S.PATTERN).sum() == 0, f"{solid}: training grew a pattern"
            assert (z == S.PARTNER).sum() == 0, f"{solid}: training grew a partner"
            assert (z == S.LABEL).sum() > 0, f"{solid}: training has no target"


def test_a_negative_contains_no_positive_pixel():
    cfg = _cfg()
    for solid in SOL.SOLIDS:
        _c, z = S.build(cfg, solid, 77, "neg", no_pattern=True,
                        truth_is_label=False)
        assert (z == S.LABEL).sum() == 0
        assert (z == S.PARTNER).sum() > 0
        assert S.target_map(z).max() < 0.0, "a negative scored +1 somewhere"


def test_the_test_scene_has_all_four_zones():
    cfg = _cfg()
    for solid in SOL.SOLIDS:
        _c, z = S.build(cfg, solid, 5150, "test")
        for zone, nm in ((S.VOID, "void"), (S.PATTERN, "pattern"),
                         (S.PARTNER, "partner"), (S.LABEL, "label")):
            assert (z == zone).sum() > 0, f"{solid}: no {nm} pixels"


def test_the_partner_strokes_are_targeted_negative():
    """The objective is not 'find a line'. The other figure's strokes must be
    -1 in the target, or the experiment is asking the wrong question."""
    cfg = _cfg()
    _c, z = S.build(cfg, "cube", 4242, "test")
    t = S.target_map(z)
    assert t[z == S.PARTNER].max() < 0.0
    assert t[z == S.LABEL].min() > 0.0


def test_no_cheap_statistic_separates_truth_strokes_from_partner_strokes():
    """THE audit. Both figures are strokes with the same colour distribution,
    the same width and the same total line length, so a statistic that could
    tell them apart would be answering the objective without recognising
    anything — the failure that cost three earlier rebuilds.

    Measured at build time: 0.458 to 0.547 across all five statistics. The
    0.25-0.75 band is where 'this is not diagnostic' has been drawn throughout
    the project.
    """
    cfg = _cfg()
    rng = np.random.default_rng(0)
    lab, par = [], []
    for solid in SOL.SOLIDS:
        for i in range(6):
            c, z = S.build(cfg, solid, 900_000 + i, "audit")
            lab += _window_stats(c, z, S.LABEL, 12, rng)
            par += _window_stats(c, z, S.PARTNER, 12, rng)
    assert len(lab) > 100 and len(par) > 100
    for k in ("smooth", "chroma", "edge", "contrast", "ink"):
        a = _auc(np.array([d[k] for d in lab]), np.array([d[k] for d in par]))
        assert 0.25 < a < 0.75, f"{k} separates truth from partner at AUC {a:.3f}"


def test_every_canvas_is_a_pure_function_of_its_counter():
    cfg = _cfg()
    a1, z1 = S.build(cfg, "icosahedron", 31337, "det")
    a2, z2 = S.build(cfg, "icosahedron", 31337, "det")
    a3, _z3 = S.build(cfg, "icosahedron", 31338, "det")
    assert np.array_equal(a1, a2) and np.array_equal(z1, z2)
    assert not np.array_equal(a1, a3)


def test_the_probe_scenes_replay_identically():
    """The test set has to be the same at every rung, or a change in the test
    numbers could be the scene rather than the model.

    This used to be enforced by PINNING one surface and reusing it forever,
    which cost every test canvas the same two colours for a whole run. It is
    not needed: the counter already fixes the draw, so a probe scene replays
    byte for byte while still being a fresh random surface. That is what this
    guards now.
    """
    cfg = _cfg()
    a1, z1 = S.build(cfg, "cube", 800_000, "eval-test")
    a2, z2 = S.build(cfg, "cube", 800_000, "eval-test")
    assert np.array_equal(a1, a2) and np.array_equal(z1, z2)
    # ...and consecutive probes are genuinely different surfaces
    a3, _z3 = S.build(cfg, "cube", 800_001, "eval-test")
    assert not np.array_equal(a1, a3)


def test_the_surface_colour_is_not_fixed():
    """Andrew 2026-07-26: "It needs to use a random color for the patterns."
    The pinned tile gave every test canvas in a run the same two colours."""
    means = []
    for i in range(120):
        c, z = S.build(_cfg(), "cube", 700_000 + i, "colour")
        m = (z == S.PATTERN)
        if m.sum():
            means.append(c[:, m].mean(axis=1))
    means = np.asarray(means)
    assert len(means) > 80
    # an even draw over [-1,1] has sd 0.577; the triangular draw this replaced
    # measured 0.419/0.445/0.415
    for s in means.std(axis=0):
        assert s > 0.30, f"surface colour is barely varying: sd {s:.3f}"


# --------------------------------------------------------------------------
#  EVERY FIGURE IS DRAWN AS ITSELF (scene_version 16)
#
#  Andrew 2026-08-02: "They should not need partners they need to be able to
#  stand on their own. Get rid of that", and again when it was only half done:
#  "It needs to be its own thing the same as every other platonic solid."
# --------------------------------------------------------------------------

def test_a_lone_figure_is_not_scaled_to_an_absent_partner():
    """THE DEFECT, AS A TEST.

    `scene.render` draws ONE figure alone on void — the training positive, the
    colour twin, the memorization probe. It used to scale that figure's total
    line length to its PARTNER's, a figure that is nowhere in the picture. An
    ink match removes a density cue when two figures share a canvas; against an
    absent figure it removes nothing and only shrinks the drawing.

    Measured, it hit the dodecahedron hardest: paired with the icosahedron,
    whose 30 edges are longer, it was drawn well inside the extent every other
    figure got at the same nominal size. So "size" meant something different
    for it than for its neighbours on the very ladder it sits on.

    The two halves of the fix, both asserted here: every figure reaches the
    same extent, and figures with genuinely different line lengths keep them.
    """
    cfg = _cfg()
    H = M.canvas_side(cfg)
    fill = float(cfg.solid_fill)
    spans, inks = {}, {}
    for f in ("dodecahedron", "icosahedron", "cube", "tetrahedron",
              "octahedron"):
        m = M.Motion(size=0.5, placement=(0.5, 0.5),
                     orientation=M.draw_orientation(
                         cfg, counter_rng(cfg.seed, 3, "own"), f),
                     colour=np.ones(cfg.channels) * 0.9, width=3.0)
        _c, z, _m = S.render(cfg, f, 7, "own", motion=m, overhang=0.0)
        ys, xs = np.where(z == S.LABEL)
        spans[f] = max(ys.max() - ys.min(), xs.max() - xs.min()) + 1
        inks[f] = int((z == S.LABEL).sum())
    want = fill * 0.5 * H
    for f, s in spans.items():
        # ONE EXTENT FOR EVERYONE. A wireframe seen edge-on is narrower than one
        # seen corner-on, so this is a band rather than a point — but no figure
        # may sit outside it because a partner shrank it.
        #
        # THE UPPER EDGE CARRIES THE STROKE. `project` fits the figure's edge
        # CENTRES to fill*side; the mask then paints width/2 beyond them on each
        # side, so the measured span runs about one stroke wider. Not slack —
        # the drawn thing really is that big.
        assert 0.75 * want <= s <= 1.05 * want + 3.0, (f, s, want)
    # AND THE LINE LENGTHS STAY DIFFERENT, which is the thing the ink match was
    # erasing. An icosahedron really does put more line on the canvas than a
    # tetrahedron, and that is a fact about the figures.
    assert inks["icosahedron"] > 1.5 * inks["tetrahedron"], inks


def test_no_scene_anywhere_scales_one_figure_to_another():
    """I wrote this test an hour earlier asserting the OPPOSITE — that the
    test scene should keep matching total line length between the two figures
    on its tile, because density would otherwise say which is which.

    That was wrong for the same reason the pairing was. Equalising ink between
    two figures draws BOTH as something other than themselves, and it declares
    them comparable — which is the separation Andrew removed: "one solid is
    never the opposite of another they all have parts of each other and it
    creates a unwanted seperation point that fucks the rest of the data."
    A cube came out of the test scene with a 14 px extent, well under the 51 px
    floor at which a cube is a cube at all.

    So: no ink target anywhere. Kept as a source check because the failure is
    silent in the data — the drawing still looks like a wireframe, it is just
    the wrong size.
    """
    src = Path(S.__file__).read_text(encoding="utf-8")
    for fn in ("render", "build"):
        body = src.split(f"def {fn}(")[1].split("\ndef ")[0]
        assert "_ink_target(" not in body, fn


def test_each_figure_on_the_test_tile_is_drawn_at_its_own_size():
    """Two figures, two bands, two sizes. A hypercube6 needs several times the
    pixels a triangle does before either is unmistakably itself, so forcing
    them to one size guarantees at least one of them is wrong."""
    cfg = SpotConfig()
    _c, z = S.build(cfg, "hypercube6", 11, "own-size", partner="triangle")
    got = {}
    for zone, name in ((S.LABEL, "hypercube6"), (S.PARTNER, "triangle")):
        ys, xs = np.where(z == zone)
        assert len(ys), name
        got[name] = max(ys.max() - ys.min(), xs.max() - xs.min()) + 1
    assert got["hypercube6"] > 1.5 * got["triangle"], got
