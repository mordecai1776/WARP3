# WARP2/warp2/store/action/validation.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/action/validation.py
#  Used by   : warp2/store/action/memory.py.
#  Uses      : warp2/store/action/graph.py.
#  Description:
#    Holds a structural change to a micro-graph on trial. The change is live
#    while it is judged, its undo is kept, and it is only made permanent once
#    the action's own settle rate says it did not make things worse. A change
#    that failed the trial is undone and remembered so it is not proposed again.
#  User intention (Andrew, 2026-09-10):
#    "we need to be carful it meshes with the current system... keep what the
#    old one does for us."
#  Where it comes from:
#    The Procedural Graphs paper commits an edit only when held-out validation
#    is preserved or improved, and logs rejected candidates so the refiner does
#    not re-propose them. WARP has no held-out set and should not grow one: it
#    has something better and already paid for, which is the gate's verdict on
#    real work. So the trial is run against the action's own settle rate, and
#    how long the trial lasts is decided by the situation — a split that was
#    meant to prevent three failures is judged over three more outcomes, not
#    over a number somebody picked.
# ============================================================================
from __future__ import annotations

from typing import Any, Callable

from warp2.store.action.graph import ProceduralGraph


class Trial:
    """One structural change, live and being judged.

    Intention: the undo travels WITH the change from the moment it is made. A
    change whose undo is worked out later is a change that cannot be undone
    once the graph has moved on.
    """

    def __init__(self, graph_name: str, node: str, undo: Callable[[], None],
                 baseline_rate: float, baseline_outcomes: int, needed: int,
                 why: str = "") -> None:
        """Intention: one change on trial: where it is, how to undo it, the rate before it and how many results
        it needs.
        """
        self.graph_name = str(graph_name)
        self.node = str(node)
        self.undo = undo
        self.baseline_rate = float(baseline_rate)
        self.baseline_outcomes = int(baseline_outcomes)
        self.needed = max(1, int(needed))
        self.why = str(why)

    def ripe(self, graph: ProceduralGraph) -> bool:
        """Whether enough has happened since to judge this change."""
        passed, failed = graph.record()
        return (passed + failed) - self.baseline_outcomes >= self.needed

    def held_up(self, graph: ProceduralGraph) -> bool:
        """Whether the action is no worse off than before the change.

        Intention: no worse, not better. A checking step that costs a little
        and prevents a little is worth keeping; demanding improvement would
        throw away every change whose whole value is that nothing went wrong.
        """
        return graph.settle_rate() >= self.baseline_rate

    def to_dict(self) -> dict[str, Any]:
        """The trial as plain data, for anyone reading what is on trial."""
        return {
            "graph": self.graph_name,
            "node": self.node,
            "baseline_rate": round(self.baseline_rate, 4),
            "baseline_outcomes": self.baseline_outcomes,
            "needed": self.needed,
            "why": self.why,
        }


class ValidationGate:
    """Every structural change to action memory passes through here.

    Intention: this is the difference between a graph that learns and a graph
    that drifts. Weights move on their own evidence and need no gate; SHAPE
    changes are irreversible in effect even when reversible in code, because
    every later outcome is recorded against the new shape. So a shape change is
    a proposal on trial until the work says otherwise.
    """

    def __init__(self) -> None:
        """Intention: start with no changes on trial."""
        self._trials: dict[tuple, Trial] = {}

    def open(self, graph: ProceduralGraph, node: str, undo: Callable[[], None],
             needed: int, why: str = "") -> Trial:
        """Put a change that has already been applied on trial."""
        passed, failed = graph.record()
        trial = Trial(
            graph_name=graph.name, node=node, undo=undo,
            baseline_rate=graph.settle_rate(),
            baseline_outcomes=passed + failed,
            needed=needed, why=why,
        )
        self._trials[(graph.name, str(node))] = trial
        return trial

    def pending(self, graph_name: str = "") -> list[Trial]:
        """Changes currently on trial, for one action or for all of them."""
        if not graph_name:
            return list(self._trials.values())
        return [t for key, t in self._trials.items() if key[0] == str(graph_name)]

    def judge(self, graph: ProceduralGraph) -> list[dict[str, Any]]:
        """Settle every ripe trial on one action.

        Intention: returns what happened to each, because a change being undone
        is a reading somebody should be able to see rather than a silent
        revert. Steps that survive lose their provisional mark, which is what
        makes them ordinary parts of the procedure.
        """
        verdicts: list[dict[str, Any]] = []
        for key, trial in list(self._trials.items()):
            if key[0] != graph.name or not trial.ripe(graph):
                continue
            del self._trials[key]
            if trial.held_up(graph):
                for edge in graph.edges:
                    if edge.source == trial.node or edge.target == trial.node:
                        edge.provisional = False
                verdicts.append({**trial.to_dict(), "verdict": "kept",
                                 "rate": round(graph.settle_rate(), 4)})
            else:
                rate = graph.settle_rate()
                try:
                    trial.undo()
                except Exception:
                    verdicts.append({**trial.to_dict(), "verdict": "stuck"})
                    continue
                verdicts.append({**trial.to_dict(), "verdict": "undone",
                                 "rate": round(rate, 4)})
        return verdicts

    def abandon(self, graph_name: str) -> int:
        """Drop the trials on an action, leaving their changes in place.

        Intention: used when a graph is replaced wholesale — a trial whose undo
        refers to a graph that no longer exists cannot be run, and holding it
        would only make the next judgement wrong.
        """
        gone = [key for key in self._trials if key[0] == str(graph_name)]
        for key in gone:
            del self._trials[key]
        return len(gone)
