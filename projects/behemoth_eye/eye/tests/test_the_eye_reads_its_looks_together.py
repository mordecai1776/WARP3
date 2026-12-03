# WARP3/projects/behemoth_eye/eye/tests/test_the_eye_reads_its_looks_together.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_eye_reads_its_looks_together.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/eye.py (looks_seen, Eye._company_in), eye/tags.py (TagLayer),
#              eye/heads/shapes.py (Shape), eye/ladder/looks.py (Look); numpy, torch.
#  Description:
#    The Eye read what its looks see one look at a time (TagLayer.seen_by, a
#    Python loop over every tag per look). On 2026-11-09 the live runner sat
#    70+ minutes (4.5x its usual) in try_eye_on_tasks, and py-spy found it in
#    that loop under Eye._company_in, which reads the looks again after every
#    fire. Now every place reads its looks together (TagLayer.seen_by_many),
#    which gives the same numbers, number for number (BUILD_LOG 944, 1464).
#  User intention (Andrew, 2026-10-29): "we need to figure out what's keeping it
#    from training, or why it's stalling".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects"):
    sys.path.insert(0, str(extra))

from behemoth_eye.eye.heads.shapes import Shape  # noqa: E402
from behemoth_eye.eye.ladder.looks import Look  # noqa: E402
from behemoth_eye.eye.tags import TagLayer  # noqa: E402


def _layer(count: int = 600, seed: int = 4):
    """Intention: a piece with many tags of several sizes, as a picture's are."""
    rng = np.random.default_rng(seed)
    layer, shape = TagLayer(), Shape(2, False)
    for k in range(count):
        center = tuple(float(v) for v in rng.uniform(-1.0, 1.0, size=2))
        span = (0.05, 0.05) if k % 3 else (0.2, 0.2)
        layer.add(f"concept {k % 30}", Look("data", 0, center, span, 0), shape, (64, 64),
                  float(rng.normal()), "test", 0)
    return layer, shape


def _looks(count: int = 40, seed: int = 6) -> list:
    """Intention: looks of two sizes over the piece."""
    rng = np.random.default_rng(seed)
    return [Look("data", 0, tuple(float(v) for v in rng.uniform(-1.1, 1.1, size=2)),
                 (0.05, 0.05) if i % 2 else (0.15, 0.15), 0) for i in range(count)]


def test_reading_together_gives_the_one_look_numbers():
    """Intention: the rows read together equal the rows read one look at a time, exactly, before and after a fire."""
    from behemoth_eye.eye.eye import looks_seen
    layer, shape = _layer()
    looks = _looks()
    one = torch.stack([layer.seen_by(look, shape)[0] for look in looks])
    assert torch.equal(looks_seen(layer, looks, lambda look: shape, "cpu"), one)
    layer.add("concept 3", looks[0], shape, (64, 64), 0.7, "group:concept 3", 0)
    one = torch.stack([layer.seen_by(look, shape)[0] for look in looks])
    assert torch.equal(looks_seen(layer, looks, lambda look: shape, "cpu"), one)


class _Pair:
    """Intention: a concept pair that fires at one look and keeps what it was shown."""

    def __init__(self, fire_at: set) -> None:
        """Intention: where it fires; what it saw."""
        self.fire_at, self.shown = fire_at, []

    def strength(self, inputs):
        """Intention: strong at its firing looks, weak elsewhere."""
        self.shown.append(inputs.clone())
        return torch.tensor([0.9 if i in self.fire_at else -0.9 for i in range(inputs.shape[0])])


def _eye(pairs: dict):
    """Intention: the smallest stand-in for an Eye that _company_in runs on."""
    return SimpleNamespace(
        concept_hierarchy=SimpleNamespace(company=lambda own, rel: list(pairs)),
        concept_relations=None,
        prerequisites=SimpleNamespace(tree=lambda n: []),
        concept_activation=SimpleNamespace(shares=lambda s: {}, fires=lambda *a: False),
        concept_cycle=SimpleNamespace(state=lambda *a: None),
        concepts=SimpleNamespace(pairs=pairs),
        settings={"fire_point": 0.5, "activation_point": 0.5})


def test_the_company_never_reads_one_look_at_a_time():
    """Intention: on a real tag layer, _company_in reads its looks together; the one-look read is never used."""
    from behemoth_eye.eye.eye import Eye
    layer, shape = _layer()
    looks = _looks(12)

    def one_at_a_time(*_a, **_k):
        raise AssertionError("a look was read on its own")

    layer.seen_by = one_at_a_time
    pairs = {"a": _Pair(set()), "b": _Pair({0}), "c": _Pair(set())}
    data = SimpleNamespace(shape=shape, size=(64, 64))
    seen = Eye._company_in(_eye(pairs), torch.zeros(len(looks), 3), layer, looks, data, ["own"], True)
    assert seen == ["a", "b", "c"]
    assert torch.equal(pairs["a"].shown[0], pairs["b"].shown[0])
    assert not torch.equal(pairs["b"].shown[0], pairs["c"].shown[0])   # b fired, so c reads the new reading
