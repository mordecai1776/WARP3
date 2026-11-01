# WARP2/warp2/store/action/induction.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/action/induction.py
#  Used by   : warp2/store/action/memory.py.
#  Uses      : warp2/store/action/{graph,edge,terms}.py.
#  Description:
#    Proposes splitting a transition that keeps failing, putting a checking
#    step in the middle. What the check is FOR is derived from what the
#    failures on that transition have in common and the successes do not.
#  User intention (Andrew, 2026-09-08, about CENTERING_IMAGE, and it is a rule
#  about this system too):
#    "There is no list of junk words and there must not be one." The procedural
#    layer that shipped on 2026-09-10 decided where to split by testing whether
#    a failure contained "syntax", "parse", "import" or "contract". That list
#    can only ever name the failures somebody already thought of, and the
#    failures worth splitting on are the ones nobody has. So there is no list
#    here: the words come from the failures themselves, through the same
#    tokenizer the tag network uses, and the split is named after whichever
#    word most separates failing runs from passing ones.
# ============================================================================
from __future__ import annotations

from typing import Any, Callable

from warp2.store.action.graph import ProceduralGraph, induce_substep
from warp2.store.action.terms import word_of_term


class Induction:
    """Finds the transition worth splitting, and what to call the split.

    Intention: proposes, never commits. Every proposal comes back with the undo
    attached, because whether a split helped is a question only later outcomes
    can answer — that is what the validation gate is for.
    """

    # Intention: NO STATE. The rejection memory the Procedural Graphs paper
    # keeps — candidates tried that did not hold up — lives on the GRAPH, so it
    # is written and read back with the graph and survives a restart. Holding
    # it here would mean a split undone on Tuesday is proposed again on
    # Wednesday, which is a loop that looks like learning.

    def candidates(self, graph: ProceduralGraph) -> list[dict[str, Any]]:
        """Every transition that has a reason to split, best reason first.

        Intention: a transition qualifies when it has actually failed and its
        failures share a word its successes do not. Both halves matter — a
        transition that fails for a different reason every time has nothing to
        check, and a word that shows up in successes too is not the reason.
        """
        found: list[dict[str, Any]] = []
        for edge in graph.edges:
            if edge.failure_count <= 0:
                continue
            for term, gap in edge.contrast()[:1]:
                word = word_of_term(term)
                if not word:
                    continue
                found.append({
                    "source": edge.source,
                    "relation": edge.relation,
                    "target": edge.target,
                    "term": term,
                    "word": word,
                    "gap": float(gap),
                    "failures": int(edge.failure_count),
                    "node": self.name_for(edge.source, word),
                })
        # Intention: ranked by how sharply the word separates failure from
        # success, then by how much failure there is to be saved. No cutoff —
        # the caller takes as many as its budget allows, so the ordering is the
        # decision and there is no threshold to get wrong.
        found.sort(key=lambda c: (-c["gap"], -c["failures"], c["node"]))
        return found

    @staticmethod
    def name_for(source: str, word: str) -> str:
        """What to call a step that checks for this word before that step."""
        clean = "".join(ch if ch.isalnum() else "_" for ch in str(word).strip().lower())
        return f"check_{clean}_before_{str(source).strip()}"

    def propose(self, graph: ProceduralGraph) -> tuple[dict[str, Any], Callable[[], None]] | None:
        """Apply the best available split to the graph, and hand back the undo.

        Intention: applied rather than described, because whether a change is
        even POSSIBLE — does the procedure still reach an end afterwards — is
        a question about the graph and not about the proposal. The change is
        made, checked, and handed back with its undo for the gate to judge.
        """
        for candidate in self.candidates(graph):
            if graph.refuses(candidate["node"]) or candidate["node"] in graph.nodes:
                continue
            undo = induce_substep(
                graph,
                source=candidate["source"],
                relation=candidate["relation"],
                target=candidate["target"],
                new_node=candidate["node"],
                description=(f"Check for {candidate['word']} before {candidate['source']} "
                             f"goes on to {candidate['target']}; it is what "
                             f"{candidate['failures']} failure(s) here had in common."),
                guidance=(f"Past failures on this step shared '{candidate['word']}'. "
                          f"Settle that first, then continue."),
                tags=[candidate["word"]],
                provisional=True,
            )
            if undo is None:
                continue
            return candidate, undo
        return None

    @staticmethod
    def reject(graph: ProceduralGraph, node: str) -> None:
        """Remember a split that did not hold up, so it is not tried again."""
        graph.refuse(node)
