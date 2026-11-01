# WARP2/warp2/store/action/synthesis.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/action/synthesis.py
#  Used by   : warp2/store/action/memory.py, and through it warp2/work/loop.py
#              where skills are discovered.
#  Uses      : warp2/store/action/{graph,terms}.py.
#  Description:
#    Turns a newly discovered skill into a starter micro-graph, using the
#    skill's own practice steps as the steps and its prerequisites as the links
#    to the actions it depends on.
#  User intention (Andrew):
#    "it should be training on and looking for new skills the same way it
#    should be always be doing that for code that part should always be trying
#    to expand its abalities."
#    A skill WARP found for itself but has no procedure for is a skill it can
#    name and not perform. This is the part that closes that.
#  Note on what it does NOT do:
#    It writes no guidance it was not given. A synthesised graph is a skeleton
#    — the paper's own starting point, "a minimal skeleton" — and everything
#    situational on it is learned from outcomes afterwards. Inventing plausible
#    guidance would put text in front of a worker that nothing stands behind.
# ============================================================================
from __future__ import annotations

from typing import Any, Iterable

from warp2.store.action.graph import ProceduralGraph
from warp2.store.action.terms import words_of


class Synthesis:
    """Builds a starter micro-graph for an action that has none."""

    def __init__(self, prefix: str = "action:") -> None:
        """Intention: keep the prefix that marks an action name, used when building starter graphs."""
        self.prefix = str(prefix)

    def name_for(self, skill_name: str) -> str:
        """What the micro-graph for a skill is called."""
        clean = str(skill_name).strip().lower().replace(" ", "_")
        return clean if clean.startswith(self.prefix) else f"{self.prefix}{clean}"

    def from_skill(self, spec: dict[str, Any]) -> ProceduralGraph | None:
        """A skeleton procedure from a discovered skill.

        Intention: the skill already states its practice scenarios in order and
        its contract. Those are steps and an end condition — so the skeleton is
        read off the skill rather than composed, and a skill with no practice
        gets a two-step skeleton rather than an invented one.
        """
        name = str(spec.get("name") or "").strip()
        if not name:
            return None
        practice = [str(p).strip() for p in (spec.get("practice") or []) if str(p).strip()]
        intention = str(spec.get("intention") or "")
        contract = str(spec.get("contract") or "")

        graph = ProceduralGraph(
            name=self.name_for(name),
            summary=intention or f"Discovered skill {name}",
            entry_node="begin",
            tags=self._words(f"{name} {intention}"),
        )
        graph.nodes[graph.entry_node]["tags"] = self._words(name)

        previous = graph.entry_node
        for index, step in enumerate(practice[:8], start=1):
            node = f"step_{index}"
            graph.add_node(node, description=step, tags=self._words(step))
            graph.add_edge(previous, "leads_to", node, guidance=step)
            previous = node

        graph.add_node("settled", description=contract or "The skill's contract is met",
                       terminal=True, tags=self._words(contract or name))
        graph.add_edge(previous, "leads_to", "settled",
                       condition=contract or "the skill's contract holds")
        return graph

    def links_for(self, spec: dict[str, Any]) -> list[tuple[str, str, str]]:
        """What the new action depends on, from the skill's prerequisites.

        Intention: `depends_on` is the store's own relation and means what it
        says here — the new action needs those to work. That is how the small
        graphs come to be joined without a link table of this layer's own.
        """
        name = self.name_for(str(spec.get("name") or ""))
        links: list[tuple[str, str, str]] = []
        for earlier in (spec.get("after") or []):
            other = self.name_for(str(earlier))
            if other and other != name:
                links.append((name, "depends_on", other))
        for part in (spec.get("composed_of") or []):
            other = self.name_for(str(part))
            if other and other != name:
                links.append((name, "derives", other))
        return links

    @staticmethod
    def _words(text: object, limit: int = 4) -> list[str]:
        """The distinguishing words of some text, as plain tags.

        Intention: the same tokenizer the tag network uses, so a step of a
        synthesised action lands on addresses the seeded actions are already
        hanging off. A new skill is findable from the old ones the moment it
        exists, without anybody deciding it should be.
        """
        found: list[str] = []
        for word in words_of(text):
            if word not in found:
                found.append(word)
            if len(found) >= max(1, int(limit)):
                break
        return found

    def all_from(self, specs: Iterable[Any]) -> list[dict[str, Any]]:
        """Read a discovery report of any shape into skill specs.

        Intention: the discovery step returns a list of dicts, or a dict with a
        list under `discovered`, or a list of bare names, depending on how it
        went. One reader for all three, here, so the loop has no branching of
        its own to keep right.
        """
        found: list[dict[str, Any]] = []
        items = specs
        if isinstance(specs, dict):
            items = specs.get("discovered") or specs.get("skills") or []
        for item in items or ():
            if isinstance(item, dict):
                found.append(item)
            elif str(item).strip():
                found.append({"name": str(item).strip(), "practice": [], "intention": ""})
        return found
