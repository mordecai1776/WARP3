# WARP2/warp2/store/action/graph.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/action/graph.py
#  Used by   : warp2/store/action/{memory,seeds,induction,motifs,validation,
#              separation,persist}.py.
#  Uses      : warp2/store/action/edge.py, warp2/util.py.
#  Description:
#    One small procedural micro-graph: the steps of a single action and the
#    transitions between them. It holds no position of its own — where any
#    particular piece of work has got to lives in position.py — so one graph
#    can be read by many workers at once without them treading on each other.
#  User intention (Andrew, 2026-09-04, the standing rule this file obeys):
#    "ONE WRITER PER LANE." The version that shipped on 2026-09-10 kept a
#    single mutable `active_node` on the shared graph and advanced it from
#    whichever work item settled last, so two interleaved `test` items each
#    moved the other's cursor. That is the same defect class as the 118
#    subject/attribute pairs with two live answers. A graph is a map; a map
#    does not remember where you are standing.
# ============================================================================
from __future__ import annotations

import json
from typing import Any, Callable, Iterable

from warp2.util import sha256_hex
from warp2.store.action.edge import ProceduralEdge


class ProceduralGraph:
    """The steps of one action and what may follow what.

    Intention: small on purpose — a handful of steps for a single action, not
    one graph for everything. Andrew: "a lot of small ones for actions not just
    one big one". Small graphs are what make the motif dictionary possible at
    all, because a repeated shape can only be seen across separate things.
    """

    def __init__(self, name: str, summary: str = "", entry_node: str = "start",
                 tags: Iterable[str] | None = None) -> None:
        """Intention: a new action graph with its name, summary and tags, one entry step and no rejected splits.
        """
        self.name = str(name).strip()
        self.summary = str(summary).strip()
        self.entry_node = str(entry_node).strip() or "start"
        self.tags: list[str] = [str(t).strip().lower() for t in (tags or []) if str(t).strip()]
        self.nodes: dict[str, dict[str, Any]] = {}
        self.edges: list[ProceduralEdge] = []
        # Intention: THE REJECTION MEMORY LIVES ON THE GRAPH, so it survives a
        # restart with the graph and needs no attribute of its own. The
        # Procedural Graphs paper keeps rejected candidates so the refiner does
        # not re-propose them; holding that list anywhere but here would mean a
        # split undone on Tuesday is proposed again on Wednesday.
        self.rejected: list[str] = []
        self.add_node(self.entry_node, description="Entry state for this procedure")

    # -- building ------------------------------------------------------------

    def add_node(self, name: str, description: str = "", terminal: bool = False,
                 tags: Iterable[str] | None = None, **attrs) -> dict[str, Any] | None:
        """Declare one step of this action.

        Intention: a step's tags are plain words, not addresses. The address is
        derived when the step is bound to the tag network, in exactly one place
        (tags.py), so no other file can mint one in a shape the overgraph would
        not recognise.
        """
        name = str(name).strip()
        if not name:
            return None
        node = {
            "description": str(description),
            "terminal": bool(terminal),
            "tags": [str(t).strip().lower() for t in (tags or []) if str(t).strip()],
        }
        node.update(attrs)
        self.nodes[name] = node
        return node

    def add_edge(self, source: str, relation: str, target: str, condition: str = "",
                 guidance: str = "", pitfalls: Iterable[str] | None = None) -> ProceduralEdge:
        """Declare that target may follow source under this relation."""
        source = str(source).strip()
        target = str(target).strip()
        relation = str(relation).strip() or "leads_to"
        if source not in self.nodes:
            self.add_node(source)
        if target not in self.nodes:
            self.add_node(target)
        edge = ProceduralEdge(
            source=source, relation=relation, target=target,
            condition=str(condition).strip(), guidance=str(guidance).strip(),
            pitfalls=list(pitfalls or []),
        )
        self.edges.append(edge)
        return edge

    def drop_edge(self, source: str, relation: str, target: str) -> ProceduralEdge | None:
        """Remove one transition and hand it back, so a change can be undone."""
        for index, edge in enumerate(self.edges):
            if edge.source == source and edge.relation == relation and edge.target == target:
                return self.edges.pop(index)
        return None

    def drop_node(self, name: str) -> bool:
        """Remove a step and every transition touching it.

        Intention: only ever used to undo a change this layer proposed. A step
        that was seeded or that a person wrote is not removed by machinery, and
        the entry step is never removed at all.
        """
        name = str(name).strip()
        if name not in self.nodes or name == self.entry_node:
            return False
        self.edges = [e for e in self.edges if e.source != name and e.target != name]
        del self.nodes[name]
        return True

    def refuse(self, node: str) -> None:
        """Remember a step this graph tried and undid, so it is not tried again."""
        name = str(node).strip()
        if name and name not in self.rejected:
            self.rejected.append(name)

    def refuses(self, node: str) -> bool:
        """Whether this graph has already tried and undone that step."""
        return str(node).strip() in self.rejected

    # -- reading -------------------------------------------------------------

    def outgoing(self, node: str) -> list[ProceduralEdge]:
        """Every transition leaving one step, best-earned first."""
        origin = str(node).strip()
        found = [e for e in self.edges if e.source == origin]
        found.sort(key=lambda e: (-e.confidence, e.target))
        return found

    def incoming(self, node: str) -> list[ProceduralEdge]:
        """Every transition arriving at one step."""
        target = str(node).strip()
        return [e for e in self.edges if e.target == target]

    def terminals(self) -> list[str]:
        """The steps this procedure is allowed to end at."""
        return sorted(n for n, info in self.nodes.items() if info.get("terminal"))

    def tags_of(self, node: str) -> list[str]:
        """The plain words a step is about, falling back to the graph's own."""
        info = self.nodes.get(str(node).strip())
        if info is None:
            return []
        return list(info.get("tags") or self.tags)

    def degree_of_separation(self, from_node: str, to_node: str) -> int:
        """How many transitions apart two steps of THIS action are.

        Intention: separation inside one graph. Separation ACROSS graphs is a
        different question with a different answer — it is a walk over the tag
        network, and it lives in separation.py, because the whole point of the
        many-small-graphs shape is that graphs are not joined by edges of
        their own.
        """
        start, goal = str(from_node).strip(), str(to_node).strip()
        if start == goal:
            return 0
        seen = {start}
        frontier = [(start, 0)]
        while frontier:
            node, distance = frontier.pop(0)
            for edge in self.outgoing(node):
                if edge.target == goal:
                    return distance + 1
                if edge.target not in seen:
                    seen.add(edge.target)
                    frontier.append((edge.target, distance + 1))
        return -1

    def branches_from(self, node: str, max_depth: int = 2) -> list[dict[str, Any]]:
        """The paths that open up downstream, with how far off each one is."""
        origin = str(node).strip()
        branches: list[dict[str, Any]] = []
        seen = {origin}
        frontier = [(origin, 0, [])]
        while frontier:
            current, depth, path = frontier.pop(0)
            if depth >= max(0, int(max_depth)):
                continue
            for edge in self.outgoing(current):
                if edge.target in seen:
                    continue
                seen.add(edge.target)
                onward = path + [edge.target]
                branches.append({
                    "source": current, "target": edge.target,
                    "relation": edge.relation, "degree": depth + 1,
                    "path": list(onward),
                })
                frontier.append((edge.target, depth + 1, onward))
        return branches

    def reaches_an_end(self, start: str = "") -> bool:
        """Whether a terminal step is still reachable from the entry.

        Intention: the one property no change to this graph may break. It is
        the local form of the contract-preservation test a compression has to
        pass — a procedure you can enter and cannot finish is worse than no
        procedure, and it is exactly what a careless motif substitution or a
        careless node removal produces.
        """
        ends = set(self.terminals())
        if not ends:
            return True
        seen = set()
        frontier = [str(start).strip() or self.entry_node]
        while frontier:
            node = frontier.pop()
            if node in seen:
                continue
            seen.add(node)
            if node in ends:
                return True
            for edge in self.outgoing(node):
                frontier.append(edge.target)
        return False

    def paths(self, length: int = 2, limit: int = 200) -> list[list[ProceduralEdge]]:
        """Every simple run of transitions of the given length.

        Intention: what the motif miner reads. Simple — no step repeated — so a
        cycle cannot produce an unbounded number of candidate shapes.
        """
        wanted = max(1, int(length))
        found: list[list[ProceduralEdge]] = []
        for edge in self.edges:
            frontier = [([edge], {edge.source, edge.target})]
            while frontier and len(found) < max(1, int(limit)):
                run, visited = frontier.pop()
                if len(run) == wanted:
                    found.append(run)
                    continue
                for onward in self.outgoing(run[-1].target):
                    if onward.target in visited:
                        continue
                    frontier.append((run + [onward], visited | {onward.target}))
        return found[:max(1, int(limit))]

    def record(self) -> tuple[int, int]:
        """How many outcomes this whole action has seen, passed and failed."""
        passed = sum(e.success_count for e in self.edges)
        failed = sum(e.failure_count for e in self.edges)
        return passed, failed

    def settle_rate(self) -> float:
        """The share of outcomes on this action that passed, smoothed.

        Intention: the baseline a proposed change is measured against. Smoothed
        by the same prior an edge uses, so a graph with three outcomes does not
        read as a perfect one.
        """
        passed, failed = self.record()
        return (float(passed) + 1.0) / (float(passed) + float(failed) + 2.0)

    # -- carrying ------------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Convert this micro-graph to plain data."""
        return {
            "name": self.name,
            "summary": self.summary,
            "tags": list(self.tags),
            "entry_node": self.entry_node,
            "rejected": list(self.rejected),
            "nodes": {name: dict(info) for name, info in sorted(self.nodes.items())},
            "edges": [e.to_dict() for e in self.edges],
        }

    def digest(self) -> str:
        """A content address for this micro-graph as it now stands.

        Intention: what makes persistence idempotent. The store appends a row
        for every assertion, identical value or not, so the only way not to pay
        for an unchanged graph is to know it is unchanged before writing.
        """
        return sha256_hex(json.dumps(self.to_dict(), sort_keys=True).encode("utf-8"))

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ProceduralGraph":
        """Rebuild a micro-graph from plain data."""
        graph = cls(
            name=str(data.get("name") or ""),
            summary=str(data.get("summary") or ""),
            entry_node=str(data.get("entry_node") or "start"),
            tags=list(data.get("tags") or []),
        )
        graph.rejected = [str(r) for r in (data.get("rejected") or [])]
        graph.nodes = {str(k): dict(v) for k, v in (data.get("nodes") or {}).items()}
        if graph.entry_node not in graph.nodes:
            graph.add_node(graph.entry_node)
        graph.edges = [ProceduralEdge.from_dict(e) for e in (data.get("edges") or [])]
        return graph

    def __repr__(self) -> str:
        """Intention: show the graph's name and how many steps and transitions it has, for logs and tests."""
        return f"<ProceduralGraph {self.name} {len(self.nodes)} steps {len(self.edges)} transitions>"


def induce_substep(graph: ProceduralGraph, source: str, relation: str, target: str,
                   new_node: str, description: str = "", condition: str = "",
                   guidance: str = "", tags: Iterable[str] | None = None,
                   provisional: bool = True) -> Callable[[], None] | None:
    """Split one transition and put a checking step in the middle.

    Intention: node induction. A transition that keeps failing for a reason
    that could have been checked first becomes two transitions with the check
    between them. Returns the UNDO, not True — every structural change this
    layer makes has to be reversible before it is allowed to happen at all,
    because a change is only committed once the outcomes say it helped.
    """
    source, target, new_node = str(source).strip(), str(target).strip(), str(new_node).strip()
    if not source or not target or not new_node:
        return None
    if source not in graph.nodes or target not in graph.nodes or new_node in graph.nodes:
        return None
    old = graph.drop_edge(source, relation, target)
    if old is None:
        return None

    graph.add_node(new_node, description=description, tags=tags or [])
    first = graph.add_edge(
        source, "leads_to", new_node,
        condition=condition or old.condition,
        guidance=guidance or f"Check what has gone wrong here before, then go on to {target}.",
    )
    second = graph.add_edge(
        new_node, old.relation, target,
        condition=f"checked at {new_node}",
        guidance=old.guidance,
        pitfalls=list(old.pitfalls),
    )
    first.provisional = bool(provisional)
    second.provisional = bool(provisional)
    # Intention: the split inherits the record it came from, so a transition
    # that had earned trust does not read as untried the moment it is split.
    second.success_count = old.success_count
    second.failure_count = old.failure_count
    second.success_terms = dict(old.success_terms)
    second.failure_terms = dict(old.failure_terms)

    def undo() -> None:
        """Intention: put the graph back as it was before the split: drop the new step and restore the old edge.
        """
        graph.drop_node(new_node)
        graph.edges.append(old)

    if not graph.reaches_an_end():
        undo()
        return None
    return undo
