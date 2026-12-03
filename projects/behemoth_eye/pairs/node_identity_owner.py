# WARP3/projects/behemoth_eye/pairs/node_identity_owner.py
# Pathway   : Eye / explicit paired-node identity / commit and checkpoint boundary.
# Used by   : opt-in connection callers and tests; not the live growth loop yet.
# Uses      : pairs/node_lifetimes.py. Model masks are read, never changed.
# Description: bootstrap active nodes and refuse schema/cursor drift before links read.
# User intention: smaller concepts feed larger ones through learned connections
#                 that preserve node identity and activation levels during growth.
"""Explicit identity owner, not an observer installed on speculative model edits."""
from __future__ import annotations

from .node_lifetimes import NodeLifetimes

_STREAMS = ("normal", "inverse")


def _models(pair) -> dict:
    """Intention: bind to both actual model instances, independently of names."""
    return {stream: getattr(pair, stream).model for stream in _STREAMS}


def _schema(model) -> tuple:
    """Intention: a node-bank resize requires an explicit remapping transaction."""
    shape = tuple(int(n) for n in model.active_mask.shape)
    if len(shape) != 2:
        raise ValueError("node mask must be a level-by-slot matrix")
    return shape


def _active(model) -> set:
    """Intention: enumerate exact active slots; never infer identities from activity."""
    return {f"L{level}_N{slot}" for level, row in enumerate(model.active_mask.tolist())
            for slot, value in enumerate(row) if value > .5}


class NodeIdentityOwner:
    """Own a registry, explicit commit cursor and current pair/model binding.

    The caller must deliver every committed effect batch with a consecutive
    sequence. Reviews/trials must not enter this boundary. No hook is installed
    on apply_edit because that method also participates in speculative edits.
    """

    def __init__(self, pair) -> None:
        """Intention: bootstrap all active slots once, before any learned edge exists."""
        self.registry = NodeLifetimes()
        self.sequence = 0
        self.models = _models(pair)
        self.schemas = {s: _schema(m) for s, m in self.models.items()}
        for stream, model in self.models.items():
            for node_id in sorted(_active(model)):
                self.registry.birth(stream, node_id)

    def _bound(self, pair) -> dict:
        """Intention: refuse changed model objects or capacities instead of silently rebinding."""
        models = _models(pair)
        if any(models[s] is not self.models[s] or _schema(models[s]) != self.schemas[s] for s in _STREAMS):
            raise ValueError("model replacement or node-bank resize requires explicit remapping")
        return models

    @staticmethod
    def _matches(registry, models) -> None:
        """Intention: refuse missing births/deaths whenever active addresses disagree."""
        for stream in _STREAMS:
            known = {f"L{level}_N{slot}" for (s, level, slot) in registry.active if s == stream}
            if known != _active(models[stream]):
                raise ValueError("active node mask disagrees with committed identities")

    def check(self, pair, *, sequence: int) -> None:
        """Intention: every identity read must match the caller's committed revision."""
        if type(sequence) is not int or sequence != self.sequence:
            raise ValueError("identity revision does not match")
        self._matches(self.registry, self._bound(pair))

    def commit(self, pair, stream: str, events: list, *, sequence: int) -> dict:
        """Intention: publish identities only after a complete, consecutive committed batch.

        Registry rollback does not undo a model edit: after refusal the caller
        must restore or reconcile the model before links can read it again.
        """
        if type(sequence) is not int or sequence != self.sequence + 1:
            raise ValueError("skipped, duplicate or out-of-order identity commit")
        models = self._bound(pair)
        if not any(event.get("type") == "edit_applied" for event in events):
            raise ValueError("commit has no applied effects")
        staged = NodeLifetimes.restore(self.registry.kept())
        changed = staged.apply_events(stream, events)
        self._matches(staged, models)
        self.registry, self.sequence = staged, sequence
        return changed

    def identities(self, pair, stream: str, node_ids: list, *, sequence: int) -> tuple:
        """Intention: address-ordered birth IDs for connection columns, after drift checks."""
        self.check(pair, sequence=sequence)
        if len(set(node_ids)) != len(node_ids):
            raise ValueError("duplicate source node address")
        return tuple(self.registry.identity(stream, node_id) for node_id in node_ids)

    def kept(self) -> dict:
        """Intention: snapshot metadata; use checkpoint() to validate it against a live pair."""
        return {"form": "paired identity owner 1", "sequence": self.sequence,
                "schemas": {s: list(shape) for s, shape in self.schemas.items()},
                "registry": self.registry.kept()}

    def checkpoint(self, pair, *, sequence: int) -> dict:
        """Intention: refuse saving metadata when current masks/models/revision disagree."""
        self.check(pair, sequence=sequence)
        return self.kept()

    @classmethod
    def restore(cls, pair, kept: dict, *, expected_sequence: int) -> NodeIdentityOwner:
        """Intention: require an externally supplied checkpoint revision, not a guessed rollback.

        This verifies schema, activity and revision only. The enclosing owner
        must bind model/optimizer bytes and this registry into one checkpoint;
        matching addresses alone do not prove that the model weights match.
        """
        if kept.get("form") != "paired identity owner 1":
            raise ValueError("unsupported identity-owner form")
        sequence = kept.get("sequence")
        if type(expected_sequence) is not int or expected_sequence < 0 or type(sequence) is not int or sequence != expected_sequence:
            raise ValueError("checkpoint does not match expected committed revision")
        result = cls.__new__(cls)
        result.registry = NodeLifetimes.restore(kept["registry"])
        result.sequence = sequence
        result.models = _models(pair)
        result.schemas = {s: tuple(kept["schemas"][s]) for s in _STREAMS}
        result.check(pair, sequence=expected_sequence)
        return result
