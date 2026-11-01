"""COLOUR TWINS CHANGE THE COLOUR AND NOTHING ELSE.

The whole mechanism rests on one claim: two copies of a positive that differ in
stroke colour alone, sharing one target, turn colour invariance into a
penalised term. If anything else moved between the copies — the void, the
placement, the size, the rotation, the width, the mask — the gradient would be
teaching invariance to that too, and the measurement it was built for
(field_colour at 0.135 against every shape field under 0.02, session
20260727T115113) would be answered by a change that also blurred the shape.
"""
import numpy as np

from spot import scene as scene_mod
from spot.config import SpotConfig


def _cfg():
    # Small canvas: this asserts scene structure, not model behaviour.
    return SpotConfig(image_size=16, aug_context_canvas_multiplier=3,
                      n_nodes=1, batch_size=1)


def test_twins_share_an_identical_target_mask():
    cfg = _cfg()
    twins = scene_mod.colour_twins(cfg, "cube", 4242, "pos", copies=2)
    assert len(twins) == 2
    (_c0, z0), (_c1, z1) = twins
    assert np.array_equal(z0, z1), "the twins do not share one target"
    assert (z0 == scene_mod.LABEL).any(), "no figure in the scene at all"


def test_twins_differ_in_the_stroke_pixels_and_only_there():
    """The void must be bit-identical; the strokes must not be."""
    cfg = _cfg()
    (c0, z0), (c1, _z1) = scene_mod.colour_twins(
        cfg, "cube", 99, "pos", copies=2)
    stroke = z0 == scene_mod.LABEL
    # THE DRAWN FIGURE IS ONE PIXEL WIDER THAN ITS MASK, because it is
    # anti-aliased: the coverage ramp puts partial ink in the ring just outside
    # the pixels that cleared 0.5, and that ring is blended with the STROKE
    # COLOUR, so it moves between twins. It is still the figure's own edge —
    # nothing of the void moved — but "outside the figure" now means outside
    # the coverage, not outside the label. Dilate by one pixel to say so.
    d = stroke.copy()
    for sh, ax in ((1, 0), (-1, 0), (1, 1), (-1, 1)):
        d |= np.roll(stroke, sh, axis=ax)
    off = ~d
    assert np.array_equal(c0[:, off], c1[:, off]), \
        "something outside the figure moved between the twins"
    assert not np.allclose(c0[:, stroke], c1[:, stroke]), \
        "the twins have the same stroke colour, so they teach nothing"


def test_one_copy_is_exactly_the_ordinary_scene():
    """copies=1 must reproduce v8 byte for byte, or the factor is not a factor
    and 'set it to 1 to get the old behaviour' is not true."""
    cfg = _cfg()
    (c, z), = scene_mod.colour_twins(cfg, "triangle", 7, "pos", copies=1)
    base_c, base_z = scene_mod.build(cfg, "triangle", 7, "pos",
                                     no_pattern=True)
    assert np.array_equal(c, base_c)
    assert np.array_equal(z, base_z)


def test_the_base_twin_is_still_the_ordinary_scene():
    """Adding the twin must not shift the scene that was already there.
    Determinism is law: a v9 base positive is the same picture v8 drew."""
    cfg = _cfg()
    (c0, z0), _twin = scene_mod.colour_twins(cfg, "cube", 31337, "pos",
                                             copies=2)
    base_c, base_z = scene_mod.build(cfg, "cube", 31337, "pos",
                                     no_pattern=True)
    assert np.array_equal(c0, base_c)
    assert np.array_equal(z0, base_z)


def test_twins_are_deterministic():
    cfg = _cfg()
    a = scene_mod.colour_twins(cfg, "octahedron", 55, "pos", copies=3)
    b = scene_mod.colour_twins(cfg, "octahedron", 55, "pos", copies=3)
    for (ca, za), (cb, zb) in zip(a, b):
        assert np.array_equal(ca, cb) and np.array_equal(za, zb)


def test_more_copies_means_more_distinct_colours():
    cfg = _cfg()
    twins = scene_mod.colour_twins(cfg, "cube", 8, "pos", copies=4)
    assert len(twins) == 4
    stroke = twins[0][1] == scene_mod.LABEL
    means = [tuple(np.round(c[:, stroke].mean(axis=1), 5)) for c, _z in twins]
    assert len(set(means)) == 4, "two copies drew the same colour"


def test_the_batch_builder_emits_the_twins_and_keeps_depth_honest():
    """One positive example is still ONE positive example.

    The twins are the same example under two colours. Counting them as two
    would inflate depth against every v8 number without the model having seen
    a new scene, and depth is the axis the whole study is read against.
    """
    from spot import train as train_mod
    cfg = _cfg()
    B = 2
    xs, zs = train_mod._build_batch(cfg, "cube", "octahedron", 0, B)
    copies = int(cfg.colour_copies_per_positive)
    assert len(xs) == 2 * B * copies, \
        "both sides must emit `copies` canvases per slot"
    assert len(zs) == len(xs)
    # the paired positives sit together and share a mask
    for j in range(B):
        first = j * copies
        for k in range(1, copies):
            assert np.array_equal(zs[first], zs[first + k])


def test_the_class_ratio_is_one_to_one_at_every_batch_size():
    """Twinning ONLY the positives moved the canvas ratio from 1.00:1 to
    2.00:1, so an intervention meant to isolate colour was also doubling
    positive evidence per negative. Both sides emit `copies` now."""
    from spot import train as train_mod
    cfg = _cfg()
    for B in (1, 2, 4):
        _xs, zs = train_mod._build_batch(cfg, "cube", "octahedron", 0, B)
        pos = sum(1 for z in zs if (z == scene_mod.LABEL).any())
        neg = len(zs) - pos
        assert pos == neg, f"batch {B} is {pos}:{neg}, not 1:1"


def test_neither_class_is_shown_in_more_colours_than_the_other():
    """The cue this whole mechanism exists to remove.

    With twins on one side only, a positive figure appeared under two stroke
    colours per step and a negative figure under one — so "how many colours has
    this shape been shown in" was informative about which class it is, inside
    the one intervention whose purpose is to stop colour being informative.
    """
    from spot import train as train_mod
    cfg = _cfg()
    xs, zs = train_mod._build_batch(cfg, "cube", "octahedron", 0, 20)
    copies = int(cfg.colour_copies_per_positive)

    def colours(zone):
        out = []
        for x, z in zip(xs, zs):
            m = (z == zone)
            if m.any():
                out.append(tuple(np.round(x[:, m].mean(axis=1), 5)))
        return out

    pos, neg = colours(scene_mod.LABEL), colours(scene_mod.PARTNER)
    assert len(set(pos)) == len(pos), "a positive colour repeated"
    assert len(set(neg)) == len(neg), "a negative colour repeated"
    # every figure of either class appears under exactly `copies` colours
    assert len(pos) % copies == 0 and len(neg) % copies == 0


def test_there_is_no_figure_negative_at_all():
    """THE VOID IS THE ONLY NEGATIVE.

    Andrew 2026-08-02: "the only thing that should be a negative during
    training is the fucking void." This test used to assert that the figure
    negative got real colour twins — the twins were right, the figure negative
    should never have been there. A model that has to tell its own figure from
    ANOTHER FIGURE is being taught a separation between two things that share
    structure; the void is inexhaustible and is therefore the complete
    negative, which is this project's founding claim.

    So: no slot of the negative cycle is a figure, and no canvas in a batch
    carries a PARTNER zone.
    """
    from spot import train as train_mod
    cfg = _cfg()
    kinds = {train_mod._negative_plan(cfg, j)[0] for j in range(40)}
    assert kinds == {"void"}, kinds
    xs, zs = train_mod._build_batch(cfg, "cube", "octahedron", 0, 8)
    assert not any((z == scene_mod.PARTNER).any() for z in zs)


def test_where_there_is_no_figure_the_copies_are_distinct_draws():
    """A bare surface or bare void has no stroke colour to carry a cue, so the
    slot buys real coverage of the negative distribution instead of a
    duplicate at the same price."""
    from spot import train as train_mod
    cfg = _cfg()
    xs, zs = train_mod._build_batch(cfg, "cube", "octahedron", 0, 20)
    bare = [x for x, z in zip(xs, zs)
            if not (z == scene_mod.LABEL).any()
            and not (z == scene_mod.PARTNER).any()]
    assert len(bare) >= 4
    for a, b in zip(bare[::2], bare[1::2]):
        assert not np.array_equal(a, b), "a bare negative was duplicated"


def test_every_negative_slot_is_void_and_the_factors_still_work():
    """20 of 20 slots are void — and the two retired classes are still FACTORS,
    not deletions, so setting them restores the old mix exactly. That is what
    makes the comparison auditable instead of a claim about a previous
    version."""
    import dataclasses
    from collections import Counter
    from spot import train as train_mod
    cfg = _cfg()
    kinds = Counter(train_mod._negative_plan(cfg, j)[0] for j in range(20))
    assert kinds == Counter({"void": 20}), kinds
    old = dataclasses.replace(cfg, neg_figure_fraction=0.55,
                              neg_pattern_fraction=0.25)
    kinds = Counter(train_mod._negative_plan(old, j)[0] for j in range(20))
    assert kinds == Counter({"figure": 11, "pattern": 5, "void": 4}), kinds
