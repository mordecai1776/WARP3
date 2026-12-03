# WARP3/projects/behemoth_eye/eye/tests/test_unexplained_read_is_batched.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_unexplained_read_is_batched.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : eye/concept_cycle.py (ConceptCycle._unexplained), eye/tags.py
#              (TagLayer), eye/ladder/looks.py (Look), eye/heads/shapes.py
#              (Shape), torch, unittest.mock.
#  Description:
#    The unexplained read at the end of a cascade reads its looks in batches
#    (seen_by_many), not one seen_by per look — and what it keeps is exactly
#    what the one-look read gave, for every look nothing fired on.
#  User intention (Andrew, 2026-10-16): "get everything in working order" —
#    the picture child was cut at its deadline inside this read for hours.
# ============================================================================
"""The unexplained read is batched and keeps the same readings."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import torch

from projects.behemoth_eye.eye import concept_cycle as cc
from projects.behemoth_eye.eye.heads.shapes import Shape
from projects.behemoth_eye.eye.ladder.looks import Look
from projects.behemoth_eye.eye.tags import TagLayer


def _cycle() -> cc.ConceptCycle:
    """Intention: a cycle with stand-in parts; only the unexplained read is used."""
    cycle = cc.ConceptCycle(adapters=MagicMock(), concepts=MagicMock(), activation=MagicMock(),
                            prime=MagicMock(), dependencies=MagicMock(),
                            settings={"activation_point": 0.5, "fire_point": 0.0})
    cycle._in_flight_capture_hook = lambda run, tags, boundary, cursor, force=False: None
    return cycle


def _layer(shape: Shape) -> TagLayer:
    """Intention: a few real tags, of two names and both signs, on one side."""
    layer = TagLayer()
    for name, center, strength in [("cat", (0.1, 0.2), 0.6), ("cat", (0.8, 0.8), -0.3),
                                   ("dog", (0.5, 0.4), 0.9)]:
        layer.add(name, Look("data", 0, center, (0.5, 0.5), 0), shape, (8, 8), strength, "test", 0)
    return layer


def test_the_unexplained_read_uses_batches_and_keeps_the_same_readings():
    """Intention: fails on the old read (one seen_by per look); passes on the batched one."""
    shape = Shape(2, False)
    layer = _layer(shape)
    looks = [Look("data", 0, ((n % 50) / 50.0, (n // 50) / 90.0), (0.3, 0.3), 0) for n in range(4500)]
    adapted = [torch.full((2,), float(n)) for n in range(len(looks))]
    explained = {looks[n].key() for n in range(0, len(looks), 7)}
    expected = [torch.cat([adapted[n], layer.seen_by(look, shape)[0]])
                for n, look in enumerate(looks) if look.key() not in explained]

    counts = {"one": 0, "many": 0}
    one, many = layer.seen_by, layer.seen_by_many

    def counted_one(*args, **kwargs):
        """Intention: the one-look read, counted."""
        counts["one"] += 1
        return one(*args, **kwargs)

    def counted_many(*args, **kwargs):
        """Intention: the batch read, counted."""
        counts["many"] += 1
        return many(*args, **kwargs)

    layer.seen_by, layer.seen_by_many = counted_one, counted_many
    run = SimpleNamespace(unexplained=[])
    _cycle()._unexplained(run, looks, adapted, {"data": SimpleNamespace(shape=shape)}, layer, explained)

    assert counts["one"] == 0, "the old read asked seen_by once per look"
    assert 1 <= counts["many"] <= -(-len(expected) // cc.UNEXPLAINED_PACE_EVERY)
    assert len(run.unexplained) == len(expected)
    for got, want in zip(run.unexplained, expected):
        torch.testing.assert_close(got, want, rtol=0, atol=0)


def test_nothing_unexplained_reads_nothing():
    """Intention: when every look was explained, no batch is read at all."""
    shape = Shape(2, False)
    layer = _layer(shape)
    looks = [Look("data", 0, (0.5, 0.5), (0.3, 0.3), 0)]
    calls = []
    layer.seen_by_many = lambda many, shapes: calls.append(len(many)) or []
    run = SimpleNamespace(unexplained=[])
    _cycle()._unexplained(run, looks, [torch.zeros(2)], {"data": SimpleNamespace(shape=shape)},
                          layer, {looks[0].key()})
    assert calls == [] and run.unexplained == []
