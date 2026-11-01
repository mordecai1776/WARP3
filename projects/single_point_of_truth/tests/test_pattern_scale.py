"""Material fineness is a named, balanced, recorded experimental variable."""
from __future__ import annotations

import numpy as np

from spot.config import SpotConfig
from spot import patterns
from spot import scene
from spot import train
from spot import zones


def test_named_scale_bands_become_physically_finer():
    rng = np.random.default_rng(7)
    periods = {}
    for scale, (lo, hi) in patterns.SCALE_BANDS.items():
        _tile, info = patterns.build(
            rng, 120, 120, family="stripes", freq=(lo + hi) / 2,
            scale=scale)
        periods[scale] = info["period_px"]
        assert info["scale"] == scale
        assert info["freq"] == (lo + hi) / 2
    assert periods["coarse"] > periods["medium"] > periods["fine"]


def test_random_material_scale_is_balanced_by_name():
    rng = np.random.default_rng(19)
    counts = {scale: 0 for scale in patterns.SCALE_NAMES}
    for _ in range(600):
        _tile, info = patterns.build(rng, 24, 24, channels=1)
        counts[info["scale"]] += 1
    assert all(150 < n < 250 for n in counts.values()), counts


def test_test_scene_returns_the_forced_scale_and_physical_period():
    cfg = SpotConfig(image_size=16, aug_context_canvas_multiplier=4)
    c, z, info = scene.test_scene(
        cfg, "triangle", 101, "scale-test", pattern_scale="fine",
        return_info=True)
    assert c.shape[1:] == z.shape
    assert info["scale"] == "fine"
    assert 16.0 <= info["freq"] <= 32.0
    assert info["period_px"] > 0


def test_evaluation_assigns_equal_probe_count_to_each_scale():
    probes = train._test_scenes(None, "segment", "triangle", 9)
    scales = [scale for _figure, _counter, scale in probes]
    assert {s: scales.count(s) for s in patterns.SCALE_NAMES} == {
        "coarse": 3, "medium": 3, "fine": 3}


def test_false_alarm_controls_are_known_zero_and_one_endpoints():
    mem = np.array([[scene.VOID, scene.LABEL],
                    [scene.VOID, scene.LABEL]])
    test = np.array([[scene.VOID, scene.PATTERN],
                     [scene.PARTNER, scene.PATTERN]])
    got = zones.false_alarm_calibration([mem], [test])
    assert got["control_specific_false_alarm_ratio"] == 0.0
    assert got["control_edge_false_alarm_ratio"] == 1.0
