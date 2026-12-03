# WARP3/warp2/store/action/guidance.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/action/guidance.py
#  Used by   : warp2/store/action/memory.py.
#  Uses      : warp2/store/action/{graph,motifs,separation}.py.
#  Description:
#    Turns the step a piece of work is standing on into the lines a worker
#    reads: what may come next, when each applies, how to go about it, what has
#    gone wrong here before, and how far the rest of the neighbourhood is.
#  User intention (Andrew):
#    Consolidation "in the best usiable form" — so the compressed form is never
#    what a worker is handed. What is near arrives in full, what is further off
#    arrives as the words it is about, and what is further still arrives as a
#    count. A lifted motif is expanded here, on the way out, which is why
#    lifting it cost nothing to understand.
# ============================================================================
from __future__ import annotations

from typing import Any

from warp2.store.action.graph import ProceduralGraph


class Guidance:
    """Reads one step of one action into something a worker can act on."""

    def __init__(self, motifs=None, separation=None) -> None:
        """Intention: keep the motif dictionary and the separation the guidance is read from; both optional.
        """
        self.motifs = motifs
        self.separation = separation

    def at(self, graph: ProceduralGraph, node: str, graphs=(), max_degree: int = 2) -> dict[str, Any]:
        """Everything worth saying about standing on this step."""
        current = str(node).strip() or graph.entry_node
        options: list[dict[str, Any]] = []
        for edge in graph.outgoing(current):
            full = self._expand(graph, edge)
            branches = [b["target"] for b in graph.branches_from(edge.target,
                                                                 max_depth=max(0, int(max_degree) - 1))]
            options.append({
                "target": edge.target,
                "relation": edge.relation,
                "condition": full["condition"],
                "guidance": full["guidance"],
                "pitfalls": full["pitfalls"],
                "shared_with": full.get("shared_with", []),
                "confidence": round(edge.confidence, 3),
                "score": f"{edge.success_count}W/{edge.failure_count}L",
                "provisional": bool(edge.provisional),
                "branches": branches,
            })
        info = graph.nodes.get(current, {})
        return {
            "graph": graph.name,
            "summary": graph.summary,
            "active_node": current,
            "tags": graph.tags_of(current),
            "is_terminal": bool(info.get("terminal")),
            "options": options,
            "rendered": self.render(graph, current, options, graphs=graphs,
                                    max_degree=max_degree),
        }

    def render(self, graph: ProceduralGraph, current: str, options, graphs=(),
               max_degree: int = 2) -> str:
        """The same thing as lines."""
        words = graph.tags_of(current)
        about = f" (about: {', '.join(words)})" if words else ""
        lines = [f"Standing at [{current}] in {graph.name}{about}"]
        if graph.summary:
            lines.append(f"What this action is: {graph.summary}")
        if not options:
            lines.append("  (Nothing follows this step; the procedure ends here.)")
        else:
            lines.append("What may come next:")
            for option in options:
                when = f" [when: {option['condition']}]" if option["condition"] else ""
                trying = " [on trial]" if option["provisional"] else ""
                lines.append(f"  -> {option['relation']} to [{option['target']}]{when}{trying}"
                             f"  ({option['score']}, confidence {option['confidence']})")
                if option["guidance"]:
                    lines.append(f"     How: {option['guidance']}")
                if option["pitfalls"]:
                    lines.append(f"     Gone wrong here before: {'; '.join(option['pitfalls'])}")
                if option["shared_with"]:
                    lines.append(f"     Same move as in: {', '.join(option['shared_with'])}")
                if option["branches"]:
                    onward = " -> ".join(f"[{b}]" for b in option["branches"])
                    lines.append(f"     Beyond that: {onward}")
        if self.separation is not None and graphs:
            near = self.separation.render(graph, current, graphs=graphs,
                                          limit=max(1, int(max_degree) + 1))
            if near:
                lines.append("Nearby in other actions:")
                lines.append(near)
        return "\n".join(line for line in lines if line)

    def _expand(self, graph: ProceduralGraph, edge) -> dict[str, Any]:
        """Put back whatever was lifted out of this transition into a motif."""
        node = graph.nodes.get(edge.target, {})
        motif_id = str(node.get("motif") or "")
        if not motif_id or self.motifs is None:
            return {"condition": edge.condition, "guidance": edge.guidance,
                    "pitfalls": list(edge.pitfalls), "shared_with": []}
        full = self.motifs.expand(motif_id, condition=edge.condition,
                                  guidance=edge.guidance, pitfalls=edge.pitfalls)
        full.setdefault("shared_with", [])
        return full
