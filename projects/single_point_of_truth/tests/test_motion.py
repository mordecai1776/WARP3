# WARP/projects/SINGLE_POINT_OF_TRUTH/tests/test_motion.py
#
# The movement-field contract: every coordinate is named once, charged once,
# and can be varied without redrawing any other coordinate.
from __future__ import annotations

import dataclasses

import numpy as np

from spot.config import SpotConfig
from spot import motion


def _same(a, b):
    if isinstance(a, np.ndarray):
        return np.array_equal(a, b)
    return a == b


def test_field_registry_is_the_public_complexity_contract():
    cfg = SpotConfig()
    assert motion.FIELDS == (
        "size", "placement", "orientation", "colour", "width")
    assert tuple(motion.bits(cfg, "cube")) == motion.FIELDS


def test_vary_changes_exactly_the_named_field():
    cfg = SpotConfig()
    base = motion.Motion(
        size=0.5,
        placement=(0.25, 0.75),
        orientation=np.eye(3),
        colour=np.array([-0.7, 0.1, 0.8]),
        width=3.0,
    )
    rng = np.random.default_rng(17)
    region = lambda _size, _placement: np.zeros(
        (3, 32, 32), dtype=np.float32)

    for field in motion.FIELDS:
        variants = motion.vary(cfg, base, field, 3, rng, "cube", region)
        assert len(variants) == 3
        for variant in variants:
            for other in motion.FIELDS:
                if other != field:
                    assert _same(getattr(base, other),
                                 getattr(variant, other)), (
                        field, other, dataclasses.asdict(variant))


def test_orientation_uses_intrinsic_dimension_plus_segment_canvas_embedding():
    cfg = SpotConfig()
    rng = np.random.default_rng(23)
    region = lambda _size, _placement: np.zeros(
        (3, 16, 16), dtype=np.float32)

    segment = motion.draw(cfg, rng, "segment", region)
    assert segment.orientation.shape == (2, 2)
    assert len(motion.vary(
        cfg, segment, "orientation", 3, rng, "segment", region)) == 3

    triangle = motion.draw(cfg, rng, "triangle", region)
    cube = motion.draw(cfg, rng, "cube", region)
    assert triangle.orientation.shape == (2, 2)
    assert cube.orientation.shape == (3, 3)


def test_ordered_angle_path_is_a_proper_rotation_in_every_dimension():
    for dim in (2, 3, 4, 5):
        base = np.eye(dim)
        for plane in range(len(motion.orientation_planes(dim))):
            moved = motion.offset_orientation(base, np.pi / 3, plane)
            assert np.allclose(moved.T @ moved, np.eye(dim), atol=1e-8)
            assert np.linalg.det(moved) > 0.999999
            assert not np.allclose(moved, base)


def test_real_training_counters_randomize_where_and_how_the_figure_moves():
    """The GUI once showed one fixed reference and made training look pinned."""
    from spot import scene
    from spot.train import COUNTER_STRIDE

    cfg = SpotConfig()
    movements = [
        scene.render(
            cfg, "cube", step * COUNTER_STRIDE, "pos",
            partner="octahedron")[2]
        for step in range(12)
    ]
    assert len({tuple(round(v, 5) for v in m.placement)
                for m in movements}) == len(movements)
    assert len({round(m.size, 5) for m in movements}) > 8
    assert len({round(m.width, 5) for m in movements}) > 8
    assert len({tuple(np.asarray(m.colour).round(5))
                for m in movements}) > 8
    assert len({tuple(np.asarray(m.orientation).round(5).ravel())
                for m in movements}) == len(movements)


def test_test_scene_uses_the_same_random_movement_contract(monkeypatch):
    from spot import scene

    called = []
    real_draw = motion.draw

    def watched_draw(cfg, rng, figure, region_fn, **kw):
        called.append(figure)
        return real_draw(cfg, rng, figure, region_fn)

    monkeypatch.setattr(motion, "draw", watched_draw)
    cfg = SpotConfig()
    _c, _z, test_movement = scene.test_scene(
        cfg, "cube", 81, "movement-contract", return_motion=True)
    assert called == ["cube"]
    # THE SIZE IS IN THE CUBE'S OWN BAND, not a hardcoded 0.25-0.75. Every
    # figure's trained range is now its own measured readable band
    # (spot/expressible.py), so a fixed pair of numbers here would be asserting
    # a range that no longer exists — and would go stale again the next time
    # the roster or the canvas moves.
    lo, hi = motion.size_bounds(cfg, figure="cube")
    assert lo <= test_movement.size <= hi, (test_movement.size, lo, hi)
    assert all(0.0 <= v <= 1.0 for v in test_movement.placement)
    assert test_movement.orientation.shape == (3, 3)
    assert cfg.stroke_width_min <= test_movement.width <= cfg.stroke_width_max
