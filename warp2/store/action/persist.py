# WARP3/warp2/store/action/persist.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/action/persist.py
#  Used by   : warp2/store/action/memory.py.
#  Uses      : warp2/store/action/{graph,tags}.py, warp2/store/store.py,
#              warp2/record/evidence.py.
#  Description:
#    Writes a micro-graph to the store only when it has actually changed, under
#    a fixed set of attributes, and cleans up the attributes the first version
#    of this layer left behind.
#  User intention (Andrew, and the measured history this file exists because of):
#    The store appends a row for every assertion, identical value or not. The
#    version that shipped on 2026-09-10 called `save_to_kg` from
#    `record_outcome` — that is roughly seven rows plus a fresh whole-graph
#    evidence blob on EVERY settled pass, to move one counter. At the measured
#    51 ms per append on this OneDrive tree that is real time out of every
#    pass, and a new blob each time. It is the same shape of cost as the
#    projection that replayed 328,250 entries on every store open.
#    So: mark dirty, write once, and only if the content address moved.
#    And the attributes are FIXED. The old code wrote `node_tag:<node name>` —
#    a new attribute for every step of every graph, in a store whose own note
#    says an attribute is ended and never edited.
# ============================================================================
from __future__ import annotations

import json
from typing import Any

from warp2.store.action.graph import ProceduralGraph
from warp2.store.action.tags import PROCEDURAL_PREFIX, TagBridge, graph_subject

# Intention: EVERY attribute this layer may write, listed in one place. A new
# one has to be added here on purpose, which is the whole guard — an attribute
# vocabulary grows by decision or it grows without limit.
ATTRIBUTES = ("kind", "name", "summary", "entry_node", "step_count",
              "transition_count", "payload_digest", "settle_rate")

# Intention: the shapes the first version of this layer wrote, kept only so
# they can be found and ended. Nothing writes them.
LEGACY_ATTRIBUTES = ("tag", "active_node", "node_count", "edge_count", "payload_json")
LEGACY_PREFIX = "node_tag:"

# Intention: WHERE THE LAYER REMEMBERS IT HAS FINISHED CLEANING UP. One subject
# with one attribute, asked by an indexed query — so the answer to "is there
# anything left of the old shape" costs one row read instead of a scan.
CLEARED = "procedural:legacy"


class Persist:
    """Writes action memory to the store, as rarely as it truthfully can."""

    def __init__(self, store, evidence=None, bridge: TagBridge | None = None) -> None:
        """Intention: keep the store, evidence and bridge, and start with nothing changed, nothing unreadable and
        nothing written.
        """
        self.store = store
        self.evidence = evidence
        self.bridge = bridge
        self._dirty: set = set()
        # Intention: WHAT COULD NOT BE READ, KEPT BY NAME. An action whose
        # payload is recorded but whose bytes would not come back is NOT an
        # action with no memory, and treating the two the same is how a whole
        # graph's history gets overwritten by an empty default — the same shape
        # as the store that could not answer reading as "no such skill".
        self.unreadable: dict = {}
        self._written: dict[str, str] = {}

    # -- deciding when -------------------------------------------------------

    def mark(self, name: str) -> None:
        """Note that an action's memory has moved since it was last written."""
        self._dirty.add(str(name))

    def dirty(self) -> list[str]:
        """Which actions are waiting to be written."""
        return sorted(self._dirty)

    # -- writing -------------------------------------------------------------

    def flush(self, graphs) -> dict[str, Any]:
        """Write every action whose content address has actually moved.

        Intention: the content address is checked before anything is written,
        so an action that was marked dirty by a change that cancelled itself
        out costs nothing at all. Returns what it did, because "wrote nothing"
        is the answer somebody should be able to see.
        """
        written: list[str] = []
        skipped: list[str] = []
        refused: list[dict] = []
        for graph in graphs:
            if graph.name not in self._dirty:
                continue
            # Intention: AND IT STAYS DIRTY. A graph whose stored memory could
            # not be read is not written over and not forgotten either — the
            # next process to read it successfully will write it then.
            if graph.name in self.unreadable:
                refused.append({"action": graph.name,
                                "why": self.unreadable[graph.name]})
                continue
            digest = graph.digest()
            if self._written.get(graph.name) == digest:
                skipped.append(graph.name)
                self._dirty.discard(graph.name)
                continue
            self.write(graph, digest=digest)
            written.append(graph.name)
            self._dirty.discard(graph.name)
        return {"written": written, "unchanged": skipped, "refused": refused}

    def write(self, graph: ProceduralGraph, digest: str = "") -> str:
        """Put one action's memory in the store under the fixed attributes.

        Intention: NEVER OVERWRITE MEMORY THIS PROCESS FAILED TO READ. One door
        writes, so the refusal belongs here and nowhere else — a caller that
        has to remember to check is a caller that will forget. Returns "" and
        the reason stays in `unreadable`, which `flush` reports.
        """
        if self.store is None:
            return ""
        if graph.name in self.unreadable:
            return ""
        subject = graph_subject(graph.name)
        payload = json.dumps(graph.to_dict(), sort_keys=True)
        blob = ""
        if self.evidence is not None:
            blob = self.evidence.put(payload.encode("utf-8"))
        self._state(subject, "kind", "procedural_graph")
        self._state(subject, "name", graph.name)
        self._state(subject, "summary", graph.summary)
        self._state(subject, "entry_node", graph.entry_node)
        self._state(subject, "step_count", len(graph.nodes))
        self._state(subject, "transition_count", len(graph.edges))
        self._state(subject, "settle_rate", round(graph.settle_rate(), 4))
        if blob:
            self._state(subject, "payload_digest", blob)
        if self.bridge is not None:
            self.bridge.bind(graph)
        self._written[graph.name] = digest or graph.digest()
        return self._written[graph.name]

    def read(self, name: str) -> ProceduralGraph | None:
        """Load one action's memory back out of the store."""
        if self.store is None:
            return None
        subject = graph_subject(name)
        # Intention: SAY WHAT COULD NOT BE READ. This swallowed the failure and
        # returned None, which every caller reads as "this action has no
        # memory" — so `seed_defaults` put the empty default graph in its
        # place, marked it dirty, and the next flush wrote that over the
        # pointer to everything the action had ever learned. The two answers
        # are told apart by whether a digest is RECORDED at all.
        pointed_at, failed = "", ""
        for fact in self.store.current(subject=subject, attr="payload_digest"):
            digest = str(fact.get("value") or "")
            if not digest:
                continue
            pointed_at = digest
            if self.evidence is None:
                failed = "there is no evidence store to read it from"
                continue
            try:
                raw = self.evidence.get(digest)
            except Exception as exc:
                failed = f"{type(exc).__name__}: {exc}"
                continue
            if raw:
                graph = ProceduralGraph.from_dict(json.loads(raw.decode("utf-8")))
                self._written[graph.name] = graph.digest()
                self.unreadable.pop(str(name), None)
                return graph
        if pointed_at:
            self.unreadable[str(name)] = failed or f"nothing came back for {pointed_at[:12]}"
        else:
            # Intention: nothing recorded is nothing recorded. That action is
            # new, and refusing to write a new action would be the guard
            # becoming the defect.
            self.unreadable.pop(str(name), None)
        return None

    def _state(self, subject: str, attr: str, value: object) -> bool:
        """Assert an attribute only when its value is not already what it says.

        Intention: an attribute restated with the same value still costs a row,
        and the store's own reader takes the LAST live row — so restating is
        pure cost with no effect. This is the check that makes it free.
        """
        if attr not in ATTRIBUTES:
            return False
        current = self.store.current(subject=subject, attr=attr)
        if current and str(current[-1].get("value")) == str(value):
            return False
        self.store.assert_fact(subject, "has", attr=attr, value=value)
        return True


class Cleanup:
    """Ends what the first version of this layer wrote, a bounded piece at a time.

    Intention: the old code wrote a `tag` attribute whose value was a bare
    `tag:test` string, and a `node_tag:<step>` attribute per step. Both went
    through the store's distiller on write, so each also minted a term address
    of its own — `tag:tag=tag:test`, `tag:node_tag:draft_assertions=tag:ast` —
    inside the one network that was supposed to have no second vocabulary.
    Ending the facts is enough: the overgraph's own `retire_empty` collects an
    address once nothing hangs off it, so this file adds no second sweep.
    """

    def __init__(self, store, overgraph=None) -> None:
        """Intention: keep the store and the overgraph the cleanup works on."""
        self.store = store
        self.overgraph = overgraph

    def done(self) -> bool:
        """Whether the old shape has already been cleared away for good.

        Intention: MEASURED ON THE FIRST LIVE RUN, 2026-09-10. The first
        refinement found 15 old-shape facts and ended all 15, and every
        refinement after it scanned THE WHOLE STORE again to find nothing — on
        every closed unit, for ever. That is a pass over everything to answer a
        question that was settled the first time, which is the exact shape this
        store's own notes say produced WARP's 377,115 identical links. So the
        answer is written down once and read by an indexed query after that.
        """
        if self.store is None:
            return True
        return bool(self.store.current(subject=CLEARED, attr="ended"))

    def legacy_facts(self) -> list[dict[str, Any]]:
        """Every fact this layer wrote in a shape it no longer writes.

        Intention: this is the SCAN, and it is why `done()` exists. Nothing
        should call it once the clearing is finished.
        """
        if self.store is None:
            return []
        found: list[dict[str, Any]] = []
        for fact in self.store.current():
            subject = str(fact.get("subject") or "")
            if not subject.startswith(PROCEDURAL_PREFIX):
                continue
            attr = str(fact.get("attr") or "")
            if attr.startswith(LEGACY_PREFIX) or attr in LEGACY_ATTRIBUTES:
                found.append(fact)
        return found

    def run(self, limit: int = 500) -> dict[str, Any]:
        """End the old-shape facts, bounded so one pass cannot run long.

        Intention: the same bound and the same reason the overgraph gives for
        its own retirement — the scan always completes, so "is it finished"
        stays answerable, and only the WRITING is rationed.
        """
        if self.done():
            return {"found": 0, "ended": 0, "remaining": 0,
                    "addresses_retired": 0, "already_cleared": True}
        found = self.legacy_facts()
        ended = 0
        for fact in found[:max(1, int(limit))]:
            try:
                self.store.invalidate(fact["key"], reason="procedural layer no longer writes this shape")
                ended += 1
            except Exception:
                continue
        left = max(0, len(found) - ended)
        retired = 0
        if self.overgraph is not None and ended:
            try:
                retired = int(self.overgraph.retire_empty(limit=max(1, int(limit))))
            except Exception:
                retired = 0
        if not left:
            # Intention: said once, when it is true — so the scan above is
            # never run again. Written even when nothing was found, because
            # "there was nothing to clear" is the same answer as "there is
            # nothing left" and both mean: stop looking.
            self.store.assert_fact(CLEARED, "has", attr="ended", value=ended)
        return {"found": len(found), "ended": ended, "remaining": left,
                "addresses_retired": retired}
