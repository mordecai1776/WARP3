# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_grade.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_grade.py
#  Used by   : the test suite.
#  Uses      : numpy; spot/{grade,solids}.
#  Description:
#    THE MEASURING STICK HAS TO BE MEASURED FIRST.
#
#    This is the third measurement in the experiment and the only one that can
#    confirm or refute the premise, so before it is allowed to report anything
#    it has to be shown to separate the cases it claims to separate:
#
#      a RULER      scores falling off with distance  -> near +1
#      a BOUNCER    the same score for everything     -> exactly 0
#      BACKWARDS    near shapes scored lower          -> near -1
#      NOISE        random scores                     -> near 0
#
#    THE BOUNCER CASE IS THE POINT. The first version of grade.py ranked without
#    averaging ties, and a model returning one constant for every shape scored
#    +1.00 — a perfect ruler — because the tie-breaking invented an ordering.
#    That is the exact failure this file exists to prevent, and it was found by
#    running this comparison rather than by reading the code.
#  User intention (Andrew 2026-07-26):
#    "can you think of a stick like that"
# ============================================================================
from __future__ import annotations

import numpy as np

from spot import grade
from spot import solids as SOL


def _obs(truth, shapes, fn, per=6, jitter=0.02):
    """Observations as the trainer produces them: several scenes per shape,
    with a little noise so nothing depends on exact ties."""
    out = []
    for i, s in enumerate(shapes):
        for k in range(per):
            n = np.random.default_rng(1000 * i + k).normal(0, jitter)
            out.append((s, fn(s) + n))
    return out


def test_the_distance_comes_from_the_pictures_not_from_edge_count():
    """The measured fact that killed the obvious design.

    A cube and an octahedron have the SAME edge count, so an edge-count ruler
    calls them identical. The pictures do not: the cube's nearest neighbour is
    the icosahedron by more than a factor of two.
    """
    d_ico = grade.distance("cube", "icosahedron")
    d_oct = grade.distance("cube", "octahedron")
    assert SOL.counts("cube")["edges"] == SOL.counts("octahedron")["edges"]
    assert d_ico < d_oct, (d_ico, d_oct)
    assert d_oct / max(d_ico, 1e-9) > 2.0


def test_distance_is_symmetric_and_zero_on_the_diagonal():
    for a in ("cube", "prism5", "antiprism7"):
        assert grade.distance(a, a) == 0.0
        for b in ("tetrahedron", "prism3"):
            assert abs(grade.distance(a, b) - grade.distance(b, a)) < 1e-9


def test_a_ruler_reads_high():
    shapes = grade.test_shapes("cube", "octahedron")
    r = grade.grade("cube", _obs("cube", shapes,
                                 lambda s: -grade.distance("cube", s)))
    assert r["grade"] > 0.7, r
    assert r["grade_p"] <= 0.05, r


def test_a_bouncer_reads_zero():
    """THE regression guard. Constant scores must not fake an ordering."""
    shapes = grade.test_shapes("cube", "octahedron")
    r = grade.grade("cube", _obs("cube", shapes, lambda s: -1.0, jitter=0.0))
    assert abs(r["grade"]) < 0.15, r
    assert r["grade_p"] > 0.05, r


def test_backwards_reads_negative():
    """Scoring distant shapes HIGHER is a real failure mode, and nothing else
    in this project could have detected it."""
    shapes = grade.test_shapes("cube", "octahedron")
    r = grade.grade("cube", _obs("cube", shapes,
                                 lambda s: +grade.distance("cube", s)))
    assert r["grade"] < -0.7, r


def test_noise_reads_zero():
    shapes = grade.test_shapes("cube", "octahedron")
    rng = np.random.default_rng(0)
    obs = [(s, float(rng.normal())) for s in shapes for _ in range(6)]
    r = grade.grade("cube", obs)
    assert abs(r["grade"]) < 0.35, r
    assert r["grade_p"] > 0.05, r


def test_the_probe_shapes_are_never_trained_on():
    """A probe that appeared in training would make this measurement a test of
    memory rather than of ordering."""
    for truth in SOL.SOLIDS:
        shapes = grade.test_shapes(truth)
        assert truth not in shapes
        assert truth not in shapes
        for p in SOL.PROBES:
            assert p in shapes
            assert p not in SOL.SOLIDS


def test_enough_shapes_to_beat_the_old_p_floor():
    """Four shapes bottomed out at p=0.04. The probes must take it well past."""
    shapes = grade.test_shapes("cube", "octahedron")
    assert len(shapes) >= 12
    r = grade.grade("cube", _obs("cube", shapes,
                                 lambda s: -grade.distance("cube", s)))
    assert r["grade_p"] < 0.01, r


def test_ordered_angle_ruler_separates_ruler_invariant_and_backwards():
    distances = np.linspace(0.0, 1.0, 21)
    ruler = grade.ordered_grade(distances, -distances)
    invariant = grade.ordered_grade(distances, np.ones_like(distances))
    backwards = grade.ordered_grade(distances, distances)
    assert ruler["grade"] > 0.9 and ruler["grade_p"] <= 0.05
    assert invariant["grade"] == 0.0 and invariant["grade_p"] == 1.0
    assert backwards["grade"] < -0.9
