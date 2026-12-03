# WARP3/warp2/store/action/position.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/action/position.py
#  Used by   : warp2/store/action/memory.py, and through it warp2/work/loop.py.
#  Uses      : nothing.
#  Description:
#    Where each piece of work has got to in the action it is performing. Held
#    per work item, never on the graph, and never written to the store.
#  User intention (Andrew, 2026-09-04):
#    "STANDING RULE: one writer per lane." A shared cursor on a shared graph is
#    two writers on one lane wearing a different hat. This file is the lane
#    split: the map is shared and read-only, the cursor is private to the job.
#    It is deliberately NOT persisted — where a job had got to expires when the
#    job does, and a store that keeps things which expire on their own is the
#    store that grew to 105 GB.
# ============================================================================
from __future__ import annotations


class Position:
    """Where each work item stands in each action it is performing.

    Intention: keyed by work item AND graph, because one item can move through
    more than one action — a repair that triggers a test is at a step in both.
    """

    def __init__(self) -> None:
        """Intention: start with no record of which step any action is at."""
        self._at: dict[tuple[str, str], str] = {}

    def at(self, graph, work_id: str) -> str:
        """The step this work item stands on, or the action's entry step."""
        key = (str(graph.name), str(work_id or ""))
        node = self._at.get(key, "")
        if node and node in graph.nodes:
            return node
        return graph.entry_node

    def move(self, graph, work_id: str, node: str) -> bool:
        """Stand this work item on a step of this action."""
        node = str(node).strip()
        if node not in graph.nodes:
            return False
        self._at[(str(graph.name), str(work_id or ""))] = node
        return True

    def drop(self, work_id: str) -> int:
        """Forget where a finished work item stood, in every action."""
        target = str(work_id or "")
        gone = [key for key in self._at if key[1] == target]
        for key in gone:
            del self._at[key]
        return len(gone)

    def forget_graph(self, name: str) -> int:
        """Forget every position in one action, after its shape changed."""
        target = str(name)
        gone = [key for key in self._at if key[0] == target]
        for key in gone:
            del self._at[key]
        return len(gone)

    def held(self) -> int:
        """How many positions are being tracked, for anyone watching cost."""
        return len(self._at)
