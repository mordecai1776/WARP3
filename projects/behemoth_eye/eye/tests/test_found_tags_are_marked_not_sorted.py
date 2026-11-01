# WARP2/projects/behemoth_eye/eye/tests/test_found_tags_are_marked_not_sorted.py
# Pathway   : WARP2 / Eye / tag reading speed (BUILD_LOG 625).
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : eye/overlap.py, eye/tags.py, heads/shapes.py, ladder/looks.py; numpy.
# Description: when a look reaches many of a side's tags, the found tags are
#   put back in their original order by marking them, not by sorting them —
#   and the reading is the very same, bit for bit, as reading one look at a
#   time.
# User intention: make the same cascade cheaper without changing what it finds
#   (Andrew's standing grant, 2026-10-16; his end condition stays his,
#   concept_cycle.py header, 2026-09-08 / 09-19).
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import overlap as overlap_module
from behemoth_eye.eye.heads.shapes import Shape
from behemoth_eye.eye.ladder.looks import Look
from behemoth_eye.eye.tags import TagLayer

SIZE = 128


def _layer(rng, count: int) -> tuple:
    """Intention: a deep cascade's mix — many small tags, many big ones that reach every look, mixed names and signs."""
    layer, shape = TagLayer(), Shape(2, False)
    unit = 1.0 / float(shape.retina[0])
    for i in range(count):
        step = unit * float(rng.choice([0.5, 1.0, 2.0, 64.0, 256.0]))
        look = Look("data", 0, (float(rng.uniform(0, SIZE)), float(rng.uniform(0, SIZE))), (step, step), 0)
        layer.add(f"c{i % 13}", look, shape, (SIZE, SIZE), float(rng.uniform(-1, 1)), "pair:t", i % 5)
    looks = [Look("data", 0, (float(rng.uniform(0, SIZE)), float(rng.uniform(0, SIZE))), (s * unit, s * unit), 0)
             for s in (0.25, 1.0, 8.0) for _ in range(6)]
    return layer, shape, looks


def test_many_found_tags_are_not_sorted_and_read_the_same(monkeypatch):
    """Intention: fails on the old overlap.py (it sorts every look's found tags); passes when many are marked instead."""
    layer, shape, looks = _layer(np.random.default_rng(5), 4000)
    sorted_sizes = []
    real = np.argsort

    def counting(a, *args, **kwargs):
        # Tag positions are whole numbers; the span groups' own one-time sort
        # of their first-axis places (float) is not the found-tag sort.
        if np.issubdtype(np.asarray(a).dtype, np.integer):
            sorted_sizes.append(len(a))
        return real(a, *args, **kwargs)

    monkeypatch.setattr(overlap_module.np, "argsort", counting)
    batch = layer.seen_by_many(looks, {"data": shape})
    monkeypatch.setattr(overlap_module.np, "argsort", real)
    # Intention (BUILD_LOG 944): the looks are now read TOGETHER — one sort of all the batch's (look, tag) pairs per
    # side and span (three spans here), never one per look, which is what 625 took out. So: at most one big sort per
    # span, not one per look.
    big = [n for n in sorted_sizes if n * 64 >= 4000]
    assert len(big) <= 3, f"found-tag lists sorted {len(big)} times for 18 looks — once per look again: {big[:5]}"
    for look, (vector, present) in zip(looks, batch):
        one_vector, one_present = layer.seen_by(look, shape)
        assert list(present) == list(one_present)
        for name in present:
            assert np.float64(present[name]).tobytes() == np.float64(one_present[name]).tobytes(), name
        assert vector.numpy().tobytes() == one_vector.numpy().tobytes()


def test_marking_and_sorting_give_the_same_order_and_weights():
    """Intention: both ways of putting the found tags back give the same positions and the same weight bytes."""
    rng = np.random.default_rng(9)
    for count, found in ((1000, 3), (1000, 15), (1000, 16), (1000, 999), (1000, 1000), (50, 0)):
        idx = rng.permutation(count)[:found].astype(np.intp)
        weights = rng.random(found)
        order = np.argsort(idx, kind="stable")
        where, placed = overlap_module.in_tag_order(idx, weights, count)
        assert where.dtype == idx.dtype
        assert where.tolist() == idx[order].tolist()
        assert placed.tobytes() == weights[order].tobytes()
