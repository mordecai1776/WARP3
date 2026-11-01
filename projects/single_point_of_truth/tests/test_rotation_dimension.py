# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_rotation_dimension.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_rotation_dimension.py
#  Used by   : the test suite.
#  Uses      : numpy; spot/{config,scene,solids,grade,complexity}.
#  Description:
#    EVERY SHAPE ROTATES IN ITS OWN DIMENSION AND NOWHERE ELSE.
#
#    This is not a tidiness rule, it is the thing that keeps the ladder honest,
#    and it fails in BOTH directions:
#
#      TOO HIGH — a 2D equilateral polygon padded into 3D and tumbled through
#      SO(3) projects to a SQUASHED polygon. The equal edges stop being equal in
#      the picture, so the figure the network is shown is not the figure the
#      complexity table describes, and "keep the shapes in 2d equilateral" is
#      exactly what that breaks.
#
#      TOO LOW — a 4D figure handed a 3D rotation would only ever be seen from
#      one slice of its orientations. Its measured complexity would be the
#      complexity of that slice, not of the figure.
#
#    The enforcement lives in spot.solids.project, which refuses a rotation
#    whose size does not match the vertex array. That refusal is only worth
#    anything if every caller is actually reached, so the last test here BUILDS
#    A REAL SCENE for all 21 ladder figures and all 12 probes: if any call site
#    anywhere in the scene path still hands out a fixed 3D rotation, it raises.
#
#    THE SEGMENT STAYS 1D BUT ITS AXIS MUST TURN ON THE 2D CANVAS. SO(1) is
#    only the identity; using it made every positive horizontal and invalidated
#    the segment's role as the lowest-complexity rotating primitive. Its
#    geometry remains Nx1, then that one axis is embedded through SO(2).
#  User intention (Andrew 2026-07-26):
#    "make sure all shapes rotate in only there dimensions."
#    "We also have the ability to have platonic shapes form higher dimensions
#     and lets keep the shapes in 2d equlateral."
# ============================================================================
from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from spot.config import SpotConfig
from spot import scene as S
from spot import solids as SOL

EVERY = tuple(SOL.ALL_FIGURES) + tuple(SOL.PROBES)


def test_every_figure_carries_exactly_its_own_dimension():
    """The vertex table itself is the enforcement point.

    If a 2D polygon kept a third all-zero column it would ACCEPT a 3D rotation
    without complaint, and the squash would happen silently. Storing exactly as
    many columns as the figure has dimensions makes the wrong rotation
    impossible to hand over rather than merely discouraged.
    """
    for name in EVERY:
        v, _e = SOL.geometry(name)
        d = SOL.dimension(name)
        assert v.shape[1] == d, (
            f"{name} is declared {d}D but its vertex table has "
            f"{v.shape[1]} columns")
        assert d >= 1


def test_a_rotation_of_the_wrong_dimension_is_refused():
    """Both directions, because both are real failures."""
    with pytest.raises(ValueError, match="4D"):
        SOL.project("hypercube4", SOL.random_rotation(np.random.default_rng(0), 3),
                    64, 0.8)
    with pytest.raises(ValueError, match="2D"):
        SOL.project("triangle", SOL.random_rotation(np.random.default_rng(0), 3),
                    64, 0.8)
    with pytest.raises(ValueError, match="3D"):
        SOL.project("cube", SOL.random_rotation(np.random.default_rng(0), 4),
                    64, 0.8)
    with pytest.raises(ValueError, match="requires a 2D"):
        SOL.project("segment", SOL.random_rotation(np.random.default_rng(0), 1),
                    64, 0.8)


def test_the_rotation_is_a_real_rotation_in_every_dimension_used():
    """Orthogonal, determinant +1, and ISOTROPIC.

    Isotropy is checked rather than the marginal distribution of a coordinate,
    which is what an earlier version of this got wrong: a uniformly random
    direction has a FLAT coordinate marginal only in three dimensions
    (Archimedes' hat-box theorem), so a flatness test reads as a failure in 4D
    and up while the rotation is perfectly uniform. Mean zero and covariance
    I/d is the property that actually holds for every d.
    """
    for d in sorted({SOL.dimension(n) for n in EVERY}):
        rng = np.random.default_rng(11)
        cols = []
        for _ in range(400):
            q = SOL.random_rotation(rng, d)
            assert q.shape == (d, d)
            assert np.allclose(q @ q.T, np.eye(d), atol=1e-9), f"d={d} not orthogonal"
            assert np.linalg.det(q) > 0, f"d={d} is a reflection, not a rotation"
            cols.append(q[:, 0])
        cols = np.asarray(cols)
        if d == 1:
            assert np.allclose(cols, 1.0), "SO(1) must be the identity"
            continue
        assert np.abs(cols.mean(axis=0)).max() < 0.12, f"d={d} has a preferred direction"
        assert np.abs(np.cov(cols.T) - np.eye(d) / d).max() < 0.05, f"d={d} not isotropic"


def test_a_two_dimensional_polygon_stays_equilateral_in_the_picture():
    """The reason the whole rule exists.

    Rotating in the figure's own plane can only turn it; the drawn edges stay
    equal. Tumbling it through a higher dimension foreshortens some edges and
    not others, and this is what that looks like as a number.
    """
    for name in ("triangle", "polygon4", "polygon5", "polygon6", "polygon8"):
        for i in range(8):
            rot = SOL.random_rotation(np.random.default_rng(i), SOL.dimension(name))
            pts, edges = SOL.project(name, rot, 128, 0.80)
            L = np.linalg.norm(pts[edges[:, 0]] - pts[edges[:, 1]], axis=1)
            spread = (L.max() - L.min()) / L.mean()
            assert spread < 0.02, (
                f"{name} rotation {i}: edge lengths spread {spread:.1%} — "
                f"it is not equilateral in the picture")


def test_the_segment_remains_1d_while_its_axis_covers_the_canvas():
    """The control is a straight 1D primitive at many 2D embedding angles."""
    dirs = []
    for i in range(12):
        rot = SOL.random_rotation(
            np.random.default_rng(i), SOL.orientation_dimension("segment"))
        pts, edges = SOL.project("segment", rot, 128, 0.80)
        assert len(pts) == 2 and len(edges) == 1
        d = pts[edges[0, 1]] - pts[edges[0, 0]]
        dirs.append(d / np.linalg.norm(d))
    dirs = np.asarray(dirs)
    # Sign is irrelevant for an undirected line, so compare absolute axes.
    assert np.ptp(np.abs(dirs[:, 0])) > 0.7, "segment does not cover angles"
    assert np.ptp(np.abs(dirs[:, 1])) > 0.7, "segment does not cover angles"


def test_no_scene_call_site_hands_out_the_wrong_rotation():
    """THE END-TO-END GUARD.

    project() refusing a mismatched rotation only helps if the refusal is
    reachable. Every figure on the ladder and every probe gets a real scene
    built in all three roles, so any call site still passing a hardcoded 3 —
    in the truth draw, the partner draw or the pattern projection — raises here
    rather than three hours into a run.
    """
    cfg = dataclasses.replace(SpotConfig(), image_size=32,
                              aug_context_canvas_multiplier=4)
    for i, name in enumerate(EVERY):
        c, z = S.build(cfg, name, 600_000 + i, "rotdim")
        assert (z == S.LABEL).sum() > 0, f"{name}: nothing drawn as the target"
        assert (z == S.PARTNER).sum() > 0, f"{name}: no partner drawn"
        assert np.isfinite(c).all(), f"{name}: canvas has non-finite values"
        _c2, z2 = S.build(cfg, name, 600_000 + i, "rotdim", no_pattern=True)
        assert (z2 == S.PATTERN).sum() == 0


def test_the_measurement_paths_also_respect_the_dimension():
    """grade.signature and complexity.figure_bits render every figure too, so
    they are the other two places a hardcoded 3 could hide."""
    from spot import grade
    from spot import complexity

    for name in ("segment", "triangle", "polygon8", "cube", "hypercube4",
                 "cell24", "cross6", "hypercube6"):
        s = grade.signature(name)
        assert s.shape == (16,) and np.isfinite(s).all() and s.sum() > 0, name
        b = complexity.figure_bits(name, samples=2)
        assert b["bits"] > 0, name
