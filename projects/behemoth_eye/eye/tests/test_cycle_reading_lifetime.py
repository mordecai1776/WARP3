# WARP2/projects/behemoth_eye/eye/tests/test_cycle_reading_lifetime.py
# Pathway   : Eye / concept cascade / temporary reading lifetime.
# Used by   : pytest.
# Uses      : concept_cycle.py, dependencies.py; torch, weakref, types.
# Description: release cycle snapshots after all readers consume them.
# User intention: reduce image-worker memory while retaining tags and hierarchy.
"""A snapshot is needed by every pair, but not by the next adaptation."""
from types import SimpleNamespace
import weakref

import pytest
import torch

from projects.behemoth_eye.eye import concept_cycle as cycle_module
from projects.behemoth_eye.eye.concept_cycle import ConceptCycle
from projects.behemoth_eye.eye.dependencies import Dependencies


class _Present(dict):
    """Intention: a weak-referenceable dependency dictionary for lifetime checks."""


class _Look:
    """Intention: two distinct one-dimensional places, keeping the real loop small."""

    side = "data"
    center = (0.,)

    def __init__(self, name):
        """Intention: identify the parent and child without geometric work."""
        self.name = name

    def key(self):
        """Intention: the real cascade uses these keys for expansion and parents."""
        return self.name


@pytest.mark.parametrize("pair_count", [1, 2])
def test_cycle_snapshot_dies_after_all_dependencies_before_next_adaptation(monkeypatch, pair_count):
    """Intention: retain the same snapshot for every active pair, then free vectors/dicts before adapting children."""
    parent, child = _Look("parent"), _Look("child")
    monkeypatch.setattr(cycle_module, "first_looks", lambda sides: [parent])
    monkeypatch.setattr(cycle_module, "children", lambda *args: [child])
    names = [f"concept-{i}" for i in range(pair_count)]
    refs, observations = [], []

    class Tags:
        """Intention: observe whether snapshot reads leak into later work."""

        def seen_by_many(self, looks, shapes, pace_callback=None):
            """Intention: create unshared reading storage just for this cycle."""
            vector, present = torch.full((256,), .25), _Present(context=.7)
            refs.extend((weakref.ref(vector), weakref.ref(present)))
            return [(vector, present)]

        def add(self, *args, **kwargs):
            """Intention: adding a new tag must not expire the common snapshot early."""
            assert all(ref() is not None for ref in refs)

    dependencies = Dependencies()
    original_saw = dependencies.saw

    def saw(name, present):
        """Intention: every active pair sees the original dependency dictionary."""
        assert all(ref() is not None for ref in refs)
        original_saw(name, present)

    monkeypatch.setattr(dependencies, "saw", saw)

    def strength(inputs):
        """Intention: copied snapshot vectors stay intact at every pair call."""
        torch.testing.assert_close(inputs[:, 256:], torch.full((1, 256), .25), rtol=0, atol=0)
        observations.append(inputs.detach().clone())
        return torch.ones(1)

    concepts = SimpleNamespace(pairs={name: SimpleNamespace(kind="concept", strength=strength) for name in names})
    activation = SimpleNamespace(shares=lambda state: {},
        pick=lambda given, fired, point: [n for n in names if n not in fired],
        signed=lambda given, point: {}, retired=set())
    cycle = ConceptCycle(None, concepts, activation, None, dependencies,
                         {"activation_point": 0., "fire_point": 0., "node_tags": 0.})
    # This lifetime fixture must never publish synthetic records into the live archive.
    monkeypatch.setattr(cycle, "_in_flight_capture_hook", lambda *args, **kwargs: None)
    adaptations = []

    def read(sides, looks):
        """Intention: check lifetime at the entry to the next expensive adaptation."""
        adaptations.append(looks)
        if len(adaptations) > 1:
            assert all(ref() is None for ref in refs), "previous reading snapshot survived into child adaptation"
        return torch.zeros(1, 256), [1.]

    monkeypatch.setattr(cycle, "read_looks", read)
    monkeypatch.setattr(cycle, "state", lambda *args: torch.zeros(256))
    monkeypatch.setattr(cycle, "_unexplained", lambda *args: None)
    side = SimpleNamespace(shape=object(), size=(1,), ladder=SimpleNamespace(most_rungs=lambda channel: 0))
    parent.channel = 0
    run = cycle.run({"data": side}, Tags())
    assert len(adaptations) == 2 and len(observations) == pair_count
    assert dependencies.weights == {("context", name): .7 for name in names}
    assert run.cycles[0]["fired"] == names
    assert run.parents and all(ref() is None for ref in refs)
    assert run.timing.snapshot()["calls"] == {"adapter_read": 2, "tag_read": 1,
                                              "pair_strength": pair_count}
