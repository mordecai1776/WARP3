# WARP3/projects/behemoth_eye/eye/tests/test_the_tag_read_has_a_temperature.py
# Pathway   : WARP3 / Eye / tag reading (BUILD_LOG 641).
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : eye/tags.py, eye/overlap.py, heads/shapes.py, ladder/looks.py,
#             warp2/work/side/picture_device.py; numpy.
# Description: the tag read has a temperature, CUT_WEIGHT: a tag counts for a
#   look only where its overlap weight is at least the cut. A one-look read
#   and a batch read still agree bit for bit; a cut of 0.0 is the exact read;
#   a guard measures, on a sample of looks, what the cut changed; the picture
#   child's size line carries the cut value and the guard's numbers.
# User intention: a picture round must not sit for hours in one tag read
#   (Andrew's standing grant, 2026-10-16); the cut is an Eye change put in and
#   judged in place, its value kept with the round (Muse-583).
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import overlap as overlap_module
from behemoth_eye.eye.heads.shapes import Shape
from behemoth_eye.eye.ladder.looks import Look
from behemoth_eye.eye.tags import TagLayer

SIZE = 512


def _far_layer() -> tuple:
    """Intention: one near tag and one tag about six joint half-widths away (weight ~1e-8, under the cut, over 0.0)."""
    layer, shape = TagLayer(), Shape(2, False)
    unit = 1.0 / float(shape.retina[0])
    layer.add("near", Look("data", 0, (100.0, 100.0), (unit, unit), 0), shape, (SIZE, SIZE), 0.5, "pair:t", 0)
    layer.add("far", Look("data", 0, (106.0, 100.0), (unit, unit), 0), shape, (SIZE, SIZE), 1.0, "pair:t", 0)
    return layer, shape, [Look("data", 0, (100.0, 100.0), (unit, unit), 0)]


def test_a_tag_under_the_cut_does_not_count(monkeypatch):
    """Intention: fails on the old read (the far tag added its ~1e-8); passes when the cut leaves it out."""
    monkeypatch.setattr(overlap_module, "CUT_WEIGHT", 1e-6)
    layer, shape, looks = _far_layer()
    (_, batch), = layer.seen_by_many(looks, {"data": shape})
    _, single = layer.seen_by(looks[0], shape)
    assert batch["far"] == 0.0 and single["far"] == 0.0
    assert batch["near"] > 0.0
    assert np.float64(batch["near"]).tobytes() == np.float64(single["near"]).tobytes()


def test_a_cut_of_zero_is_the_exact_read(monkeypatch):
    """Intention: with the temperature at 0.0 the far tag's tiny share is read again, as BUILD_LOG 610 read it."""
    monkeypatch.setattr(overlap_module, "CUT_WEIGHT", 0.0)
    layer, shape, looks = _far_layer()
    (_, batch), = layer.seen_by_many(looks, {"data": shape})
    assert 0.0 < batch["far"] < 1e-6


def test_batch_and_one_look_reads_agree_bit_for_bit_under_the_cut(monkeypatch):
    """Intention: the cut is the same rule on both reads, so the numbers stay the same, name by name."""
    monkeypatch.setattr(overlap_module, "CUT_WEIGHT", 1e-6)
    rng = np.random.default_rng(5)
    layer, shape = TagLayer(), Shape(2, False)
    unit = 1.0 / float(shape.retina[0])
    for i in range(3000):
        step = unit * float(rng.choice([1.0, 2.0, 4.0, 64.0]))
        look = Look("data", 0, (float(rng.uniform(0, SIZE)), float(rng.uniform(0, SIZE))), (step, step), 0)
        layer.add(f"c{i % 7}", look, shape, (SIZE, SIZE), float(rng.uniform(-1, 1)), "pair:t", 0)
    looks = [Look("data", 0, (float(rng.uniform(0, SIZE)), float(rng.uniform(0, SIZE))), (s * unit, s * unit), 0)
             for s in (0.5, 1.0, 8.0) for _ in range(6)]
    for look, (vector, present) in zip(looks, layer.seen_by_many(looks, {"data": shape})):
        one_vector, one = layer.seen_by(look, shape)
        assert list(present) == list(one)
        assert [np.float64(present[n]).tobytes() for n in present] == [np.float64(one[n]).tobytes() for n in one]
        assert vector.numpy().tobytes() == one_vector.numpy().tobytes()


def test_the_guard_measures_what_the_cut_changed(monkeypatch):
    """Intention: fails on the old code (no guard); a sampled look is also read uncut and its drift kept."""
    monkeypatch.setattr(overlap_module, "CUT_WEIGHT", 1e-6)
    monkeypatch.setattr(overlap_module, "GUARD_EVERY", 1)
    monkeypatch.setattr(overlap_module, "GUARD", overlap_module.CutGuard())
    layer, shape, looks = _far_layer()
    layer.seen_by_many(looks, {"data": shape})
    seen = overlap_module.GUARD.snapshot()
    assert seen["weight"] == 1e-6 and seen["checked"] == 1
    assert 0.0 < seen["max_drift"] < 1e-6 and seen["top_changed"] == 0
    assert 5.0 < seen["reach_half_widths"] < 5.5


def test_the_size_line_carries_the_cut(monkeypatch):
    """Intention: the picture child's size line names the cut it read with (Muse-583's record rule)."""
    from warp2.work.side.picture_device import tag_cut_now
    monkeypatch.setattr(overlap_module, "CUT_WEIGHT", 1e-6)
    assert tag_cut_now()["weight"] == 1e-6
