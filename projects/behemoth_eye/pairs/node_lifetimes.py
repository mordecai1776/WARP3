# WARP2/projects/behemoth_eye/pairs/node_lifetimes.py
# Pathway   : Eye / pairs / explicit learned-connection node identities.
# Used by   : opt-in connection callers and tests; not installed in the live loop.
# Uses      : stdlib copy, re, uuid. No model, optimizer or Store imports.
# Description: preserve birth identities separately from reusable node slots.
# User intention: learned smaller-to-larger connections must retain node levels
#                 and survive growth without inheriting a retired node's weights.
"""Passive lifetime bookkeeping; callers must deliver every committed edit."""
from __future__ import annotations

from copy import deepcopy
import re
from uuid import uuid4

_STREAMS = frozenset({"normal", "inverse"})
_BIRTHS = frozenset({"add_node", "push_node"})
_DEATHS = frozenset({"prune_node", "pull_node"})
_OTHER_EDITS = frozenset({"merge_groups", "split_group", "swap_dead_node"})
_NODE = re.compile(r"L(\d+)_N(\d+)\Z")


def _address(stream: str, node_id: str) -> tuple:
    """Intention: accept only actual paired-pop stream/level/slot addresses."""
    match = _NODE.fullmatch(str(node_id))
    if stream not in _STREAMS or match is None:
        raise ValueError("invalid paired-node address")
    return stream, int(match[1]), int(match[2])


class NodeLifetimes:
    """Explicit per-pair registry; changing a display name never changes identity."""

    def __init__(self, module_id: str | None = None) -> None:
        """Intention: give a new pair one UUID, then persist it with its registry."""
        self.module_id = module_id or uuid4().hex
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", self.module_id):
            raise ValueError("invalid module identity")
        self.next_birth = 0
        self.active: dict[tuple, str] = {}
        self.retired: set[str] = set()

    def birth(self, stream: str, node_id: str) -> str:
        """Intention: an unused physical slot gets a fresh, never-reused identity."""
        address = _address(stream, node_id)
        if address in self.active:
            raise ValueError("node slot is already occupied")
        identity = f"{self.module_id}/birth/{self.next_birth}"
        self.next_birth += 1
        self.active[address] = identity
        return identity

    def retire(self, stream: str, node_id: str) -> str:
        """Intention: remember a retired birth so a reused slot cannot inherit it."""
        address = _address(stream, node_id)
        if address not in self.active:
            raise ValueError("retirement refers to an unknown active node")
        identity = self.active.pop(address)
        self.retired.add(identity)
        return identity

    def identity(self, stream: str, node_id: str) -> str:
        """Intention: refuse missing events instead of guessing from an address."""
        address = _address(stream, node_id)
        if address not in self.active:
            raise ValueError("node has no recorded birth")
        return self.active[address]

    def apply_events(self, stream: str, events: list) -> dict:
        """Intention: apply a batch of committed controller events atomically.

        Reviews/proposals are not effects. prune/pull retire their node_id;
        merge/split/swap report retired_node_id. add/push create node_id.
        No observer is attached automatically: callers must bootstrap existing
        active slots and persist this state alongside their connection weights.
        """
        if stream not in _STREAMS:
            raise ValueError("invalid stream")
        staged = deepcopy(self)
        changed = {"born": [], "retired": []}
        for event in events:
            if event.get("type") != "edit_applied":
                continue
            action = event.get("action")
            if action not in _BIRTHS | _DEATHS | _OTHER_EDITS:
                raise ValueError("unsupported committed node edit")
            node_id = event.get("node_id")
            retired_id = event.get("retired_node_id")
            if action in _DEATHS:
                retired_id = retired_id or node_id
                if not retired_id:
                    raise ValueError("retirement event has no node")
            if retired_id:
                changed["retired"].append(staged.retire(stream, retired_id))
            if action in _BIRTHS:
                if not node_id:
                    raise ValueError("birth event has no node")
                changed["born"].append(staged.birth(stream, node_id))
        self.active, self.retired = staged.active, staged.retired
        self.next_birth = staged.next_birth
        return changed

    def kept(self) -> dict:
        """Intention: keep UUID, active births, tombstones and counter as plain JSON."""
        return {"form": "paired node lifetimes 1", "module_id": self.module_id,
                "next_birth": self.next_birth,
                "active": [{"stream": s, "node_id": f"L{level}_N{slot}", "birth": identity}
                           for (s, level, slot), identity in sorted(self.active.items())],
                "retired": sorted(self.retired)}

    @classmethod
    def restore(cls, kept: dict) -> NodeLifetimes:
        """Intention: validate the entire identity schema before accepting a checkpoint."""
        if kept.get("form") != "paired node lifetimes 1":
            raise ValueError("unsupported node lifetime form")
        if not isinstance(kept.get("module_id"), str) or not kept["module_id"]:
            raise ValueError("checkpoint has no module identity")
        result = cls(kept["module_id"])
        counter = kept["next_birth"]
        if type(counter) is not int or counter < 0:
            raise ValueError("invalid birth counter")
        identities = set()
        generations = set()
        for identity in [row["birth"] for row in kept["active"]] + list(kept["retired"]):
            if not isinstance(identity, str):
                raise ValueError("invalid birth identity type")
            match = re.fullmatch(re.escape(result.module_id) + r"/birth/(\d+)", identity)
            if match is None or identity in identities or int(match[1]) in generations or int(match[1]) >= counter:
                raise ValueError("duplicate, foreign or future birth identity")
            identities.add(identity)
            generations.add(int(match[1]))
        for row in kept["active"]:
            address = _address(row["stream"], row["node_id"])
            if address in result.active:
                raise ValueError("duplicate active node address")
            result.active[address] = row["birth"]
        result.retired = set(kept["retired"])
        result.next_birth = counter
        return result
