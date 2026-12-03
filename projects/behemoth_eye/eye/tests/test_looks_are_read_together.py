# WARP3/projects/behemoth_eye/eye/tests/test_looks_are_read_together.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_looks_are_read_together.py
#  Used by   : pytest (warp2/run_tests.py); CHECK_FIXES.bat.
#  Uses      : eye/tags.py (TagLayer.seen_by_many, _read_many), eye/overlap.py (contributing_many), eye/ladder/looks.py.
#  Description: many looks of one side read together give the one-look read's numbers exactly — vector and present —
#    over many tags of several sizes and several look spans, and in far less time (BUILD_LOG 944).
#  User intention (Andrew, 2026-10-29): "we need to figure out what's keeping it from training, or why it's stalling"
#    — a Blender scene sat 60+ minutes in the tag read, one look at a time.
# ============================================================================
"""Looks read together, exactly."""
import time

import numpy as np
import torch

from behemoth_eye.eye import tags as tags_module
from behemoth_eye.eye.heads.shapes import Shape
from behemoth_eye.eye.ladder.looks import Look
from behemoth_eye.eye.tags import TagLayer


def _layer(tag_count: int, seed: int = 3):
    rng = np.random.default_rng(seed)
    layer, shape = TagLayer(), Shape(2, False)
    names = [f"concept {i}" for i in range(40)] + ["cat", "dog", "cat ear"]
    for k in range(tag_count):
        center = tuple(float(v) for v in rng.uniform(-1.0, 1.0, size=2))
        span = (0.05, 0.05) if k % 3 else (0.2, 0.2)
        layer.add(names[k % len(names)], Look("data", 0, center, span, 0), shape, (64, 64),
                  float(rng.normal()), "test", 0, node=bool(k % 7 == 0))
    return layer, shape


def test_together_is_the_one_look_read_number_for_number():
    layer, shape = _layer(900)
    rng = np.random.default_rng(5)
    looks = [Look("data", 0, tuple(float(v) for v in rng.uniform(-1.2, 1.2, size=2)),
                  (0.03, 0.03) if i % 2 else (0.1, 0.1), 0) for i in range(300)]
    looks.append(Look("data", 0, (50.0, 50.0), (0.1, 0.1), 0))   # far from every tag
    one = [layer.seen_by(look, shape) for look in looks]
    many = layer.seen_by_many(looks, {"data": shape})
    for (v1, p1), (v2, p2) in zip(one, many):
        assert torch.equal(v1, v2)
        assert p1 == p2


def test_the_batch_takes_far_less_time_than_one_look_at_a_time():
    """Intention: with tags small against the piece (as a picture's sub-concept and node tags are), the per-look cost
    was Python overhead; together, many times less (measured here 18x; asked for 3x so a slow machine still passes)."""
    rng = np.random.default_rng(9)
    layer, shape = TagLayer(), Shape(2, False)
    for k in range(2000):
        center = tuple(float(v) for v in rng.uniform(-1.0, 1.0, size=2))
        layer.add(f"concept {k % 40}", Look("data", 0, center, (0.01, 0.01), 0), shape, (64, 64),
                  float(rng.normal()), "test", 0)
    looks = [Look("data", 0, tuple(float(v) for v in rng.uniform(-1.0, 1.0, size=2)), (0.01, 0.01), 0)
             for _ in range(6000)]
    began = time.perf_counter()
    for look in looks[:300]:
        layer.seen_by(look, shape)
    one_by_one = (time.perf_counter() - began) * 20
    began = time.perf_counter()
    layer.seen_by_many(looks, {"data": shape})
    together = time.perf_counter() - began
    assert together * 3 < one_by_one, f"together {together:.2f}s vs one at a time {one_by_one:.2f}s"


def test_looks_a_side_cannot_read_together_are_read_one_at_a_time(monkeypatch):
    layer, shape = _layer(50)
    looks = [Look("data", 0, (0.0, 0.0), (0.1, 0.1), 0), Look("data", 0, (0.5, 0.5), (0.1, 0.1), 0)]
    monkeypatch.setattr(tags_module, "_read_many", lambda *a, **k: None)
    one = [layer.seen_by(look, shape) for look in looks]
    many = layer.seen_by_many(looks, {"data": shape})
    assert all(torch.equal(a[0], b[0]) and a[1] == b[1] for a, b in zip(one, many))
