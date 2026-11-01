# WARP2/warp2/store/action/separation.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/action/separation.py
#  Used by   : warp2/store/action/{memory,motifs}.py, and through memory the
#              context slice a worker is handed.
#  Uses      : warp2/store/action/{tags,terms,graph}.py.
#  Description:
#    How far apart two steps of two different actions are, measured over the
#    shared tag addresses rather than over edges of their own. Common addresses
#    are the near ones; rarer addresses branch off behind them, and what is
#    offered into a context slice thins out with distance.
#  User intention (Andrew, 2026-09-10):
#    "have common web tags and have the others as degrees of sepration and have
#    that branch off like the action paths do. We will do this to reduce what
#    is actualy there as a form of compression of data."
#  Where it comes from:
#    TagRAG (arXiv 2601.05254, 2026) builds tag chains as a DAG and retrieves
#    along the chain instead of traversing the whole graph — 14.6x cheaper to
#    build and 1.9x faster to read than community detection. WARP already had
#    the chain: the overgraph's `derives` walk IS it. So nothing is built here.
#    Separation is READ off the network that exists, which is why this file
#    stores nothing at all.
# ============================================================================
from __future__ import annotations

from typing import Any

from warp2.store.action.tags import TagBridge, node_subject
from warp2.store.action.terms import word_of_term


class Separation:
    """Distance between steps, measured in shared addresses.

    Intention: degree 0 is the same step. Degree 1 is a step sharing an address
    with it. Degree 2 is a step sharing an address with one of THOSE. Nothing
    is stored to make this answerable — it is the network's own walk — so the
    cost of knowing the whole cross-graph neighbourhood is a query, not a table
    that has to be kept true.
    """

    def __init__(self, bridge: TagBridge) -> None:
        """Intention: keep the tag bridge the separation reads and writes tags through."""
        self.bridge = bridge

    # -- what is common ------------------------------------------------------

    def commonness(self, graphs) -> dict[str, int]:
        """How many separate actions each address is carried by.

        Intention: this is the whole of the common/rare split, and it needs no
        vocabulary decided in advance. An address carried by four of five
        actions is the web everything hangs on; one carried by a single step is
        what makes that step particular. Both are useful and they are useful
        for opposite reasons, which is why they are told apart by counting
        rather than by being listed.
        """
        counts: dict[str, int] = {}
        for graph in graphs:
            seen: set = set()
            for node in graph.nodes:
                for address in self.bridge.addresses_of(graph, node):
                    seen.add(address)
            for address in self.bridge.addresses_of(graph):
                seen.add(address)
            for address in seen:
                counts[address] = counts.get(address, 0) + 1
        return counts

    def common(self, graphs, share: float = 0.5) -> list[str]:
        """The addresses most actions share — the web the rest branches off.

        Intention: a SHARE of the actions rather than a count of them, so the
        answer stays right whether there are five micro-graphs or fifty. No
        limit to raise later.
        """
        counts = self.commonness(graphs)
        total = max(1, len(list(graphs)))
        floor = max(2, int(round(float(share) * total)))
        return sorted(a for a, seen in counts.items() if seen >= floor)

    def particular(self, graphs, share: float = 0.5) -> list[str]:
        """The addresses that distinguish one action from the others."""
        counts = self.commonness(graphs)
        common = set(self.common(graphs, share=share))
        return sorted(a for a in counts if a not in common)

    # -- how far apart -------------------------------------------------------

    def ring(self, graph, node: str, degree: int = 1, graphs=()) -> list[str]:
        """The steps exactly this many addresses away, across every action.

        Intention: exactly, not within — so a caller can render degree 1 in
        full and degree 2 as names, which is the compression. Returning
        everything within N and letting the caller sort it out is how a slice
        gets flooded by whatever the commonest word reaches.
        """
        want = max(1, int(degree))
        here = node_subject(graph.name, node)
        known = self._steps(graphs)
        seen = {here}
        frontier = {here}
        for _ in range(want):
            nxt: set = set()
            for subject in frontier:
                for address in self.bridge.addresses_carrying(subject):
                    for other in self.bridge.things_at(address):
                        if other in seen or other not in known:
                            continue
                        nxt.add(other)
            seen |= nxt
            frontier = nxt
            if not frontier:
                break
        return sorted(frontier)

    def degree(self, graph_a, node_a: str, graph_b, node_b: str, limit: int = 3,
               graphs=()) -> int:
        """How many addresses apart two steps are, or -1 if they never meet."""
        here = node_subject(graph_a.name, node_a)
        there = node_subject(graph_b.name, node_b)
        if here == there:
            return 0
        known = self._steps(graphs)
        seen = {here}
        frontier = {here}
        for distance in range(1, max(1, int(limit)) + 1):
            nxt: set = set()
            for subject in frontier:
                for address in self.bridge.addresses_carrying(subject):
                    for other in self.bridge.things_at(address):
                        if other == there:
                            return distance
                        if other in seen or other not in known:
                            continue
                        nxt.add(other)
            seen |= nxt
            frontier = nxt
            if not frontier:
                break
        return -1

    def chain(self, graph, node: str, graphs=(), limit: int = 3) -> list[dict[str, Any]]:
        """The rings around one step, thinning out as they get further away.

        Intention: THE COMPRESSION, as it is actually read. Degree 1 arrives as
        the steps themselves, degree 2 as the words those steps share, degree 3
        as a count. A worker gets the near neighbourhood in full and knows the
        size of the far one without paying for it — which is the same trade the
        tag-chain retrieval makes, and the same one this system already makes
        when it walks two hops and stops.
        """
        rings: list[dict[str, Any]] = []
        for degree in range(1, max(1, int(limit)) + 1):
            found = self.ring(graph, node, degree=degree, graphs=graphs)
            if not found:
                break
            if degree == 1:
                rings.append({"degree": degree, "kind": "steps", "steps": found,
                              "count": len(found)})
            elif degree == 2:
                words = sorted({word_of_term(a) for s in found
                                for a in self.bridge.addresses_carrying(s)})
                rings.append({"degree": degree, "kind": "words", "words": words,
                              "count": len(found)})
            else:
                rings.append({"degree": degree, "kind": "count", "count": len(found)})
        return rings

    def render(self, graph, node: str, graphs=(), limit: int = 3) -> str:
        """The rings as lines a worker reads."""
        lines: list[str] = []
        for ring in self.chain(graph, node, graphs=graphs, limit=limit):
            if ring["kind"] == "steps":
                near = ", ".join(s.split("/", 1)[-1] for s in ring["steps"])
                lines.append(f"  Near this step (1 away): {near}")
            elif ring["kind"] == "words":
                lines.append(f"  Beyond that (2 away), about: {', '.join(ring['words'])}")
            else:
                lines.append(f"  Further out ({ring['degree']} away): {ring['count']} steps")
        return "\n".join(lines)

    # -- helpers -------------------------------------------------------------

    @staticmethod
    def _steps(graphs) -> set:
        """Every step address there is, so a walk cannot wander into the facts.

        Intention: the addresses are shared with the whole store on purpose,
        but a question about how far apart two STEPS are is answered over steps.
        The shared address is the bridge, not the destination.
        """
        known: set = set()
        for graph in graphs or ():
            for node in graph.nodes:
                known.add(node_subject(graph.name, node))
        return known
