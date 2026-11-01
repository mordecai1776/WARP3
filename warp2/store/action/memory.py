# WARP2/warp2/store/action/memory.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/action/memory.py
#  Used by   : warp2/store/procedural.py (the one public door), and through it
#              warp2/store/context.py, warp2/work/loop.py, warp2/run.py.
#  Uses      : warp2/store/action/{graph,position,tags,separation,induction,
#              motifs,validation,persist,seeds,synthesis,guidance}.py,
#              warp2/store/store.py, warp2/record/evidence.py, warp2/settings.py.
#  Description:
#    Holds the small action graphs, hands their guidance to whoever is working,
#    takes outcomes back, and runs the periodic tidy that consolidates them.
#  User intention (Andrew, 2026-09-10):
#    "There should be a lot of small ones for actions not just one big one and
#    we will pull the small ones together with the kg."
#    "keep the goal of consolidation of knowlage in the best usiable form."
#    The coordinator is thin on purpose: every decision it makes belongs to one
#    of the parts beside it, and it does the joining. That is what makes each
#    of those parts testable on its own.
# ============================================================================
from __future__ import annotations

from pathlib import Path
from typing import Any

from warp2.settings import number
from warp2.store.action.graph import ProceduralGraph
from warp2.store.action.guidance import Guidance
from warp2.store.action.induction import Induction
from warp2.store.action.motifs import MotifDictionary
from warp2.store.action.persist import Cleanup, Persist
from warp2.store.action.position import Position
from warp2.store.action.seeds import LINKS, default_graphs
from warp2.store.action.separation import Separation
from warp2.store.action.synthesis import Synthesis
from warp2.store.action.tags import (
    NODE_PREFIX, PROCEDURAL_PREFIX, TagBridge, graph_subject,
)
from warp2.store.action.validation import ValidationGate

# Intention: how many actions' worth of guidance a context slice may carry.
# A budget on what is READ, which is the one thing a bound belongs on here —
# everything else in this layer decides its own size from its own evidence.
DEFAULT_BUDGET = number("WARP2_PROCEDURAL_BUDGET", 2, minimum=1)

# Intention: how many pitfalls a transition reads aloud. Not a limit on what is
# learned — the term counters keep everything — only on what is said, because
# it is said into a context window somebody is paying for.
MAX_PITFALLS = number("WARP2_PROCEDURAL_MAX_PITFALLS", 5, minimum=1)

# Intention: the relations that join one action to another. The store's own
# words, so a workflow is walkable by anything that walks the store.
JOINING = ("triggers", "depends_on", "derives")


class ProceduralMemory:
    """Action memory: many small graphs, joined through the tag network.

    Intention: the public door's implementation. Its API is the one the loop,
    the context slice and the CLI already call, so what changed underneath cost
    those files almost nothing to follow.
    """

    def __init__(self, store, evidence=None, root=None, overgraph=None) -> None:
        """Intention: build every part of action memory over one store and one tag bridge, with no graphs loaded
        yet.
        """
        self.store = store
        self.evidence = evidence or getattr(store, "evidence", None)
        self.root = Path(root) if root else None
        self.overgraph = overgraph if overgraph is not None else getattr(store, "distiller", None)

        self.bridge = TagBridge(store, overgraph=self.overgraph)
        self.position = Position()
        self.separation = Separation(self.bridge)
        self.motifs = MotifDictionary(bridge=self.bridge)
        self.induction = Induction()
        self.gate = ValidationGate()
        self.persist = Persist(store, evidence=self.evidence, bridge=self.bridge)
        self.cleanup = Cleanup(store, overgraph=self.overgraph)
        self.synthesis = Synthesis()
        self.guidance = Guidance(motifs=self.motifs, separation=self.separation)

        self._graphs: dict[str, ProceduralGraph] = {}
        self._links: list[dict[str, str]] = []
        self._seeded = False

    # -- holding -------------------------------------------------------------

    def register(self, graph: ProceduralGraph, sync_kg: bool = False) -> ProceduralGraph:
        """Take an action's graph into memory, replacing any earlier one.

        Intention: a trial holds the UNDO for a change to a particular graph
        object. If that object is replaced, the undo refers to something no
        longer in use, so running it later would do nothing and judging it
        would judge the wrong record. The trials on the old one are dropped
        with it, and the positions into it go too.
        """
        if graph.name in self._graphs:
            self.gate.abandon(graph.name)
            self.position.forget_graph(graph.name)
        self._graphs[graph.name] = graph
        self.persist.mark(graph.name)
        if sync_kg:
            self.persist.write(graph)
        return graph

    def get(self, name: str) -> ProceduralGraph | None:
        """One action's graph, from memory or from the store."""
        clean = str(name).replace(PROCEDURAL_PREFIX, "").strip()
        if clean in self._graphs:
            return self._graphs[clean]
        loaded = self.persist.read(clean)
        if loaded is not None:
            self._graphs[loaded.name] = loaded
            return loaded
        return None

    def all_graphs(self) -> list[ProceduralGraph]:
        """Every action there is a graph for."""
        if not self._seeded:
            self.seed_defaults()
        return list(self._graphs.values())

    def seed_defaults(self) -> None:
        """Put the starting actions in place and join them, once."""
        if self._seeded:
            return
        self._seeded = True
        for graph in default_graphs():
            existing = self.persist.read(graph.name)
            self._graphs[graph.name] = existing if existing is not None else graph
            # Intention: MARK IT ONLY IF IT REALLY HAS NO MEMORY. An action
            # whose payload is recorded but unreadable also comes back None, and
            # marking that dirty is what would put the empty default in front of
            # everything it had learned. `write` refuses it too — two guards,
            # because this is the one path that can lose a graph's whole record.
            if existing is None and graph.name not in self.persist.unreadable:
                self.persist.mark(graph.name)
        for source, relation, target, why in LINKS:
            self.link_graphs(source, relation, target, reason=why)
        # Intention: BOUND AT THE START, so cross-action guidance is complete on
        # the first pass rather than after the first refinement. It is cheap to
        # repeat: the overgraph states an edge once and checks the record once
        # per new pair, so this is a few hundred reads at startup on a store
        # that has seen these actions before, and nothing written.
        for graph in self._graphs.values():
            self.bridge.bind(graph)

    # -- joining -------------------------------------------------------------

    def link_graphs(self, from_name: str, relation: str, to_name: str, reason: str = "",
                    sync_kg: bool = False) -> dict[str, str]:
        """Say that one action leads to, needs, or comes from another."""
        entry = {
            "from": graph_subject(from_name),
            "relation": str(relation).strip(),
            "to": graph_subject(to_name),
            "reason": str(reason),
        }
        if entry not in self._links:
            self._links.append(entry)
        if sync_kg and self.store is not None and entry["relation"] in JOINING:
            if not self.store.current(subject=entry["from"], relation=entry["relation"],
                                      obj=entry["to"]):
                self.store.assert_fact(entry["from"], entry["relation"], obj=entry["to"])
        return entry

    def get_workflow(self, start_name: str, depth: int = 2) -> list[dict[str, str]]:
        """Walk from one action to the ones it reaches, in memory and in the store."""
        start = graph_subject(start_name)
        found: list[dict[str, str]] = []
        seen_links: set = set()
        visited: set = set()
        frontier = [(start, 0)]
        while frontier:
            current, distance = frontier.pop(0)
            if current in visited or distance >= max(1, int(depth)):
                continue
            visited.add(current)
            for link in self._links:
                if link["from"] != current or link["relation"] not in JOINING:
                    continue
                key = (link["from"], link["relation"], link["to"])
                if key not in seen_links:
                    seen_links.add(key)
                    found.append(dict(link))
                frontier.append((link["to"], distance + 1))
            if self.store is not None:
                for fact in self.store.current(subject=current):
                    relation = str(fact.get("relation") or "")
                    obj = str(fact.get("object") or "")
                    if relation not in JOINING or not obj.startswith(PROCEDURAL_PREFIX):
                        continue
                    key = (current, relation, obj)
                    if key not in seen_links:
                        seen_links.add(key)
                        found.append({"from": current, "relation": relation,
                                      "to": obj, "reason": ""})
                    frontier.append((obj, distance + 1))
        return found

    # -- offering ------------------------------------------------------------

    def offer(self, focus: str, items: list | None = None, action_kind: str | None = None,
              budget: int = 0, work_id: str = "") -> list[dict[str, Any]]:
        """The guidance a worker gets without asking for it.

        Intention: the step it reads from is THIS work item's step, not a
        cursor shared with every other item of the same kind. That is the whole
        of the one-writer-per-lane fix, seen from the reading side.
        """
        if not self._seeded:
            self.seed_defaults()
        limit = max(1, int(budget or DEFAULT_BUDGET))
        graphs = list(self._graphs.values())
        offered: list[dict[str, Any]] = []
        taken: set = set()

        for name in self._wanted(focus, action_kind):
            if len(offered) >= limit:
                break
            graph = self.get(name)
            if graph is None or graph.name in taken:
                continue
            taken.add(graph.name)
            offered.append(self.guidance.at(graph, self.position.at(graph, work_id),
                                            graphs=graphs))

        if offered and len(offered) < limit:
            for step in self.get_workflow(offered[0]["graph"], depth=1):
                if len(offered) >= limit:
                    break
                name = step["to"].replace(PROCEDURAL_PREFIX, "")
                graph = self.get(name)
                if graph is None or graph.name in taken:
                    continue
                taken.add(graph.name)
                seen = self.guidance.at(graph, self.position.at(graph, work_id), graphs=graphs)
                seen["linked_via"] = f"{step['relation']} from {offered[0]['graph']}"
                offered.append(seen)
        return offered[:limit]

    @staticmethod
    def _wanted(focus: str, action_kind: str | None) -> list[str]:
        """Which actions a focus and a kind of work are asking about."""
        wanted: list[str] = []
        if action_kind:
            kind = str(action_kind).strip()
            wanted.append(kind if kind.startswith("action:") else f"action:{kind}")
        text = str(focus or "").strip()
        if text.startswith(("action:", PROCEDURAL_PREFIX)):
            wanted.append(text.replace(PROCEDURAL_PREFIX, ""))
        elif text.startswith(NODE_PREFIX):
            wanted.append(text[len(NODE_PREFIX):].split("/", 1)[0])
        return wanted

    # -- taking outcomes back ------------------------------------------------

    def record_outcome(self, item: dict[str, Any], done: dict[str, Any],
                       passed: bool = True, error: str = "") -> dict[str, Any]:
        """Move this work item along its action and record what happened.

        Intention: NOTHING IS WRITTEN HERE. The graph is marked as moved and
        the writing happens once, at the refinement. The version that shipped
        wrote the whole graph to the store on every settled pass, which at this
        tree's measured 51 ms per append is time out of every pass to move one
        counter.
        """
        if not self._seeded:
            self.seed_defaults()
        kind = str(item.get("kind") or "")
        name = kind if kind.startswith("action:") else f"action:{kind}"
        graph = self.get(name)
        if graph is None:
            return {"graph": "", "moved": False, "reason": f"no action graph for {kind or 'unknown'}"}

        work_id = str(item.get("item") or item.get("id") or "")
        here = self.position.at(graph, work_id)
        text = error or str(done.get("error") or done.get("said") or "")

        chosen = self._next_from(graph, here, passed)
        if chosen is None:
            return {"graph": graph.name, "moved": False, "active_node": here,
                    "reason": "nothing follows this step"}
        chosen.note(passed, text=text, max_pitfalls=int(MAX_PITFALLS))
        self.position.move(graph, work_id, chosen.target)
        self.persist.mark(graph.name)
        if graph.nodes.get(chosen.target, {}).get("terminal"):
            self.position.drop(work_id)
        return {
            "graph": graph.name,
            "passed": bool(passed),
            "from": here,
            "active_node": chosen.target,
            "target_step": chosen.target,
            "moved": True,
            "evolved": True,
            "confidence": round(chosen.confidence, 3),
        }

    @staticmethod
    def _next_from(graph: ProceduralGraph, node: str, passed: bool):
        """Which transition an outcome took out of this step.

        Intention: the relation says what it is for. A pass takes the success
        route where one is declared and the ordinary route otherwise; a failure
        takes the failure route where one is declared, and where none is it
        stays put and records the failure on the transition it did not manage
        to take — because a failure is not progress.
        """
        outgoing = graph.outgoing(node)
        if not outgoing:
            return None
        wanted = ("on_success", "leads_to") if passed else ("on_failure", "fallback_to")
        for relation in wanted:
            for edge in outgoing:
                if edge.relation == relation:
                    return edge
        return outgoing[0]

    def close(self, work_id: str) -> int:
        """Forget where a finished work item stood."""
        return self.position.drop(str(work_id))

    # -- consolidating -------------------------------------------------------

    def refine(self, max_operations: int = 50) -> dict[str, Any]:
        """The periodic tidy: judge, split, lift, clean, and write once.

        Intention: everything that changes the SHAPE of action memory happens
        here and nowhere else, so there is exactly one moment at which a worker
        can be looking at a procedure that is being rewritten — and at that
        moment the positions into a changed graph are dropped rather than left
        pointing at steps that may be gone.
        """
        if not self._seeded:
            self.seed_defaults()
        budget = max(1, int(max_operations))
        graphs = list(self._graphs.values())
        report: dict[str, Any] = {
            "status": "ok", "judged": [], "induced": [], "lifted": [],
            "pruned_pitfalls": 0, "graphs_synced": 0,
            # Intention: what was already waiting to be written when this
            # refinement started, so "nothing was written" can be told apart
            # from "nothing had changed".
            "was_waiting": self.persist.dirty(),
        }

        # 1. Settle what is on trial. A change that did not hold up is undone
        #    and remembered, so the same split is not proposed again forever.
        for graph in graphs:
            for verdict in self.gate.judge(graph):
                report["judged"].append(verdict)
                self.persist.mark(graph.name)
                self.position.forget_graph(graph.name)
                if verdict["verdict"] != "kept":
                    self.induction.reject(graph, verdict["node"])

        # 2. Trim what is said aloud. What is LEARNED is untouched — the term
        #    counters are the memory, the pitfall list is only the voice.
        for graph in graphs:
            for edge in graph.edges:
                while len(edge.pitfalls) > int(MAX_PITFALLS):
                    edge.pitfalls.pop(0)
                    report["pruned_pitfalls"] += 1
                    self.persist.mark(graph.name)

        # 3. Propose one split per action per pass, and put it on trial.
        for graph in graphs:
            if budget <= 0:
                break
            if self.gate.pending(graph.name):
                continue
            proposed = self.induction.propose(graph)
            if proposed is None:
                continue
            candidate, undo = proposed
            self.gate.open(graph, candidate["node"], undo,
                           needed=candidate["failures"],
                           why=f"failures here shared '{candidate['word']}'")
            self.position.forget_graph(graph.name)
            self.persist.mark(graph.name)
            report["induced"].append({k: candidate[k] for k in
                                      ("source", "target", "word", "node", "failures")})
            budget -= 1

        # 4. Lift what repeats across actions into one shared motif.
        report["lifted"] = self.consolidate(graphs, budget=budget)
        report["compression"] = self.motifs.ratio(graphs)

        # 5. End what the first version of this layer wrote.
        report["cleanup"] = self.cleanup.run(limit=budget * 10 if budget else 50)

        # 6. Write, once, and only what actually moved.
        written = self.persist.flush(graphs)
        report["written"] = written["written"]
        report["unchanged"] = written["unchanged"]
        # Intention: A REFUSAL IS A RESULT. An action whose stored memory could
        # not be read is not written over, and the person has to be able to see
        # that rather than watch the layer quietly start again from nothing.
        report["unreadable"] = written["refused"]
        report["graphs_synced"] = len(written["written"])
        for source, relation, target, why in LINKS:
            self.link_graphs(source, relation, target, reason=why, sync_kg=True)
        return report

    def consolidate(self, graphs=None, budget: int = 10) -> list[dict[str, Any]]:
        """Find the runs that repeat across actions and store each one once.

        Intention: Andrew's compression, done to the DATA and not to the
        procedure. A run only becomes a motif if it passes the admission test,
        and what it lifts is text that was word-for-word identical in more than
        one place — so nothing that distinguished an occurrence is lost, and
        reading it back is exact.
        """
        graphs = list(graphs if graphs is not None else self._graphs.values())
        by_name = {g.name: g for g in graphs}
        lifted: list[dict[str, Any]] = []
        for length in (3, 2):
            for motif in self.motifs.mine(graphs, length=length):
                if len(lifted) >= max(1, int(budget)):
                    break
                if motif.id in self.motifs.motifs or not self.motifs.admits(motif, by_name):
                    continue
                result = self.motifs.lift(motif, by_name)
                if not result.get("lifted"):
                    continue
                self.motifs.state(motif, self.store)
                for name in result.get("graphs", []):
                    self.persist.mark(name)
                lifted.append(result)
        return lifted

    # -- growing -------------------------------------------------------------

    def synthesise(self, discovered) -> list[dict[str, Any]]:
        """Give a newly discovered skill a procedure to be performed by.

        Intention: WARP finds skills it has no way of carrying out. A skeleton
        graph from the skill's own practice steps is not a procedure that
        works, but it is a place for outcomes to accumulate — and outcomes are
        what turn it into one.
        """
        if not self._seeded:
            self.seed_defaults()
        made: list[dict[str, Any]] = []
        for spec in self.synthesis.all_from(discovered):
            name = self.synthesis.name_for(str(spec.get("name") or ""))
            if not name or name in self._graphs or self.get(name) is not None:
                continue
            graph = self.synthesis.from_skill(spec)
            if graph is None:
                continue
            self.register(graph)
            for source, relation, target in self.synthesis.links_for(spec):
                self.link_graphs(source, relation, target,
                                 reason="from the skill's own prerequisites")
            made.append({"graph": graph.name, "steps": len(graph.nodes),
                         "transitions": len(graph.edges)})
        return made
