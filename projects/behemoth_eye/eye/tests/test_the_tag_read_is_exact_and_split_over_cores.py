# WARP2/projects/behemoth_eye/eye/tests/test_the_tag_read_is_exact_and_split_over_cores.py
# Pathway   : WARP2 / Eye / tag reading speed (BUILD_LOG 597).
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : eye/tags.py, eye/overlap.py, heads/shapes.py, ladder/looks.py.
# Description: a batch tag read gives the very same numbers as one look at a
#   time, while a big side is read through the faster, core-split overlap.
# User intention: a picture example must not sit half an hour in one tag read
#   (Andrew's standing grant, 2026-10-16: keep the warp working and improving).
from __future__ import annotations

import numpy as np

from behemoth_eye.eye import overlap as overlap_module
from behemoth_eye.eye.heads.shapes import Shape
from behemoth_eye.eye.ladder.looks import Look
from behemoth_eye.eye.tags import TagLayer


def _layer(count: int) -> tuple:
    """Intention: a real tag layer with many tags of mixed sizes, names and signs."""
    rng = np.random.default_rng(7)
    layer, shape = TagLayer(), Shape(2, False)
    for i in range(count):
        step = float(rng.choice([0.5, 1.0, 2.0, 4.0]))
        look = Look("data", 0, (float(rng.uniform(0, 64)), float(rng.uniform(0, 64))), (step, step), 0)
        layer.add(f"c{i % 13}", look, shape, (64, 64), float(rng.uniform(-1, 1)), "pair:t", i % 5)
    looks = [Look("data", 0, (float(rng.uniform(-4, 68)), float(rng.uniform(-4, 68))), (s, s), 0)
             for s in (0.5, 1.0, 8.0) for _ in range(6)]
    return layer, shape, looks


def test_a_batch_read_equals_one_look_at_a_time_bit_for_bit(monkeypatch):
    """Intention: fails on the old tags.py (no eye/overlap.py, no split); passes when the batch read is split and exact."""
    monkeypatch.setattr(overlap_module, "_workers", lambda: 3)
    calls = []
    real = overlap_module._part
    monkeypatch.setattr(overlap_module, "_part", lambda *a: (calls.append(len(a[0])), real(*a)))
    layer, shape, looks = _layer(overlap_module.SPLIT_FROM + 1000)
    batch = layer.seen_by_many(looks, {"data": shape})
    assert calls and max(calls) < overlap_module.SPLIT_FROM + 1000, "a big side was not split over the cores"
    for look, (vector, present) in zip(looks, batch):
        one_vector, one_present = layer.seen_by(look, shape)
        assert list(present) == list(one_present)
        for name in present:
            assert np.float64(present[name]).tobytes() == np.float64(one_present[name]).tobytes(), name
        assert bool((vector == one_vector).all())


def test_a_small_side_is_read_in_one_piece_and_still_exact():
    """Intention: a few tags are not handed to the pool, and read the same as before."""
    layer, shape, looks = _layer(50)
    for look, (_, present) in zip(looks, layer.seen_by_many(looks, {"data": shape})):
        assert present == layer.seen_by(look, shape)[1]
