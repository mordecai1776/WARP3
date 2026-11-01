# WARP2/projects/behemoth_eye/eye/tests/test_far_tags_are_skipped_exactly.py
# Pathway   : WARP2 / Eye / tag reading speed (BUILD_LOG 610).
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : eye/tags.py, eye/overlap.py, heads/shapes.py, ladder/looks.py; numpy.
# Description: a batch tag read leaves out the tags whose weight is exactly
#   0.0 (too far away to count) and still gives the very same numbers, bit for
#   bit, as reading every tag one look at a time.
# User intention: make the same cascade cheaper without changing what it finds
#   (Andrew's standing grant, 2026-10-16; his end condition stays his,
#   concept_cycle.py header, 2026-09-08 / 09-19).
from __future__ import annotations

import numpy as np

from behemoth_eye.eye import overlap as overlap_module
from behemoth_eye.eye.heads.shapes import Shape
from behemoth_eye.eye.ladder.looks import Look
from behemoth_eye.eye.tags import TagLayer

SIZE = 512


def _layer(rng, count: int, strength=None) -> tuple:
    """Intention: a wide picture with many small tags, some big ones, mixed names and signs, like a deep cascade."""
    layer, shape = TagLayer(), Shape(2, False)
    unit = 1.0 / float(shape.retina[0])  # a step of `unit` spans one point
    for i in range(count):
        step = unit * float(rng.choice([1.0, 1.0, 1.0, 2.0, 4.0, 64.0]))
        look = Look("data", 0, (float(rng.uniform(0, SIZE)), float(rng.uniform(0, SIZE))), (step, step), 0)
        value = float(rng.uniform(-1, 1)) if strength is None else strength(i)
        layer.add(f"c{i % 11}", look, shape, (SIZE, SIZE), value, "pair:t", i % 7)
    layer.add_by_person("person-thing", "data", (100.25, -3.0), (7.0, 900.0), 0.4, "andrew", shape, (SIZE, SIZE))
    looks = [Look("data", 0, (float(rng.uniform(-8, SIZE + 8)), float(rng.uniform(-8, SIZE + 8))), (s * unit, s * unit), 0)
             for s in (0.5, 1.0, 2.0, 32.0) for _ in range(8)]
    return layer, shape, looks


def _same(batch, layer, shape, looks) -> None:
    """Intention: every name, in the same order, with the very same bytes."""
    for look, (vector, present) in zip(looks, batch):
        one_vector, one_present = layer.seen_by(look, shape)
        assert list(present) == list(one_present)
        for name in present:
            assert np.float64(present[name]).tobytes() == np.float64(one_present[name]).tobytes(), name
        assert vector.numpy().tobytes() == one_vector.numpy().tobytes()


def test_far_tags_are_left_out_and_the_reading_is_the_same(monkeypatch):
    """Intention: fails on the old overlap.py (every tag weighed for every look); passes when far tags are skipped exactly."""
    count = 6000
    weighed = []
    real = overlap_module._part
    monkeypatch.setattr(overlap_module, "_part", lambda *a: (weighed.append(len(a[0])), real(*a)))
    layer, shape, looks = _layer(np.random.default_rng(11), count)
    batch = layer.seen_by_many(looks, {"data": shape})
    assert sum(weighed) < 0.5 * count * len(looks), "far tags were still weighed for every look"
    _same(batch, layer, shape, looks)


def test_a_look_far_from_every_tag_reads_all_zeros_the_same():
    """Intention: a look with nothing near still names every concept at exactly 0.0, as before."""
    layer, shape = TagLayer(), Shape(2, False)
    for i in range(50):
        layer.add(f"c{i % 3}", Look("data", 0, (float(i), 1.0), (1.0, 1.0), 0), shape, (SIZE, SIZE), -0.5, "pair:t", 0)
    looks = [Look("data", 0, (4000.0, 4000.0), (1.0, 1.0), 0)]
    _same(layer.seen_by_many(looks, {"data": shape}), layer, shape, looks)


def test_a_strength_that_is_not_finite_reads_every_tag():
    """Intention: 0 * inf is not 0, so with such a strength nothing is skipped and the numbers stay as before."""
    layer, shape, looks = _layer(np.random.default_rng(3), 400, strength=lambda i: float("inf") if i == 5 else 0.3)
    batch = layer.seen_by_many(looks, {"data": shape})
    for look, (_, present) in zip(looks, batch):
        one = layer.seen_by(look, shape)[1]
        assert [np.float64(present[n]).tobytes() for n in present] == [np.float64(one[n]).tobytes() for n in one]
