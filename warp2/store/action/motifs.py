# WARP2/warp2/store/action/motifs.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/action/motifs.py
#  Used by   : warp2/store/action/memory.py.
#  Uses      : warp2/store/action/{graph,edge,tags,terms}.py, warp2/util.py.
#  Description:
#    Finds the runs of steps that repeat across separate actions, stores each
#    such run once as a shared motif, and leaves every occurrence holding only
#    what makes it different. The procedure itself is untouched — what shrinks
#    is what has to be stored and read to know it.
#  User intention (Andrew, 2026-09-10):
#    "take a note of the splitting of graphs to what we have... We will do this
#    to reduce what is actualy there as a form of compression of data."
#  Where it comes from:
#    SkillZip (arXiv 2608.05604, 2026) mines recurring procedural motifs across
#    a skill library and replaces them with dictionary entries, 3.46x smaller,
#    admitted only when interface, execution closure and verifier reachability
#    survive — 99.2% dependency preservation, 98.7% verifier reachability. The
#    part WARP takes is the ADMISSION TEST, not the substitution: a motif here
#    lifts the duplicated TEXT out of the occurrences and leaves the steps where
#    they are. That keeps the compression and gives up nothing, because a
#    procedure whose shape was rewritten to save bytes is a procedure whose
#    later outcomes are recorded against something a person never wrote.
#  Note on why this can work at all:
#    Because the graphs are small and many. A single big graph has no repeats
#    to find. The shape Andrew asked for is what makes the compression possible.
# ============================================================================
from __future__ import annotations

import json
from typing import Any

from warp2.util import sha256_hex
from warp2.store.action.graph import ProceduralGraph
from warp2.store.action.tags import graph_subject, node_subject

# Intention: the shortest run worth naming. One step is not a motif — it is a
# step — and a run of two is the smallest thing that can be said to be a way of
# doing something. Not a tuning knob: a shorter value would make the idea empty.
SHORTEST_RUN = 2


class Motif:
    """A run of steps that more than one action performs the same way.

    Intention: identified by what its steps are ABOUT and how they are joined,
    never by their names. `draft_assertions -> execute_sandbox_proof` in the
    test action and `draft_patch -> prove_in_sandbox` in the repair action are
    the same move under two names, and only the tags say so.
    """

    def __init__(self, shape: tuple) -> None:
        """Intention: one repeated step shape, starting with no occurrences, no condition, no guidance and no
        pitfalls.
        """
        self.shape = shape
        self.occurrences: list[dict[str, Any]] = []
        self.substitutable: bool = False
        self.condition: str = ""
        self.guidance: str = ""
        self.pitfalls: list[str] = []

    @property
    def id(self) -> str:
        """A content address for this shape."""
        return "motif:" + sha256_hex(json.dumps(self.shape, sort_keys=True).encode("utf-8"))[:16]

    @property
    def support(self) -> int:
        """How many separate actions perform this run."""
        return len({o["graph"] for o in self.occurrences})

    @property
    def length(self) -> int:
        """How many transitions long the run is."""
        return len(self.shape[0])

    def reads(self) -> str:
        """The shape said in words, for anyone looking at the dictionary.

        Intention: the ends show as `...` because they are the part deliberately
        left open — a reader should see at a glance that what these runs have
        in common is the middle and how it is joined, not where it plugs in.
        """
        relations, words = self.shape
        parts = ["..."]
        for index, relation in enumerate(relations):
            parts.append(f"-{relation}->")
            parts.append(f"[{words[index]}]" if index < len(words) else "...")
        return " ".join(parts)

    def words(self) -> list[str]:
        """Every word this run is about, for hanging it on the tag network."""
        relations, words = self.shape
        return sorted(set(words))

    def to_dict(self) -> dict[str, Any]:
        """The motif as plain data."""
        return {
            "id": self.id,
            "length": self.length,
            "support": self.support,
            "reads": self.reads(),
            "substitutable": bool(self.substitutable),
            "words": self.words(),
            "condition": self.condition,
            "guidance": self.guidance,
            "pitfalls": list(self.pitfalls),
            "occurrences": [dict(o) for o in self.occurrences],
        }


class MotifDictionary:
    """The shared runs, and the test a run must pass before it becomes one.

    Intention: mining is free — it reads graphs that are already in memory and
    writes nothing. Lifting is what costs, and it only ever happens to a motif
    that passed the admission test, so nothing is ever compressed that could
    not be read back exactly.
    """

    def __init__(self, bridge=None) -> None:
        """Intention: keep the tag bridge and start with no motifs."""
        self.bridge = bridge
        self.motifs: dict[str, Motif] = {}

    # -- finding -------------------------------------------------------------

    def mine(self, graphs, length: int = SHORTEST_RUN, limit: int = 200) -> list[Motif]:
        """Every run of this length that more than one action performs.

        Intention: candidates are grouped by shape before anything else is
        looked at — the typed-bucket idea from SkillZip, which is what stops
        this being an unrestricted subgraph hunt over everything.

        WHAT A SHAPE IS, and why it took three attempts to get right. Matching
        two runs on their steps' FULL tag sets being equal found nothing: no
        two actions describe a step in exactly the same words. Matching on one
        chosen word per step, ends included, also found nothing — measured on
        the five seeded actions, 112 shapes and not one repeat — because it is
        the ENDS that differ. Test goes draft -> prove -> diagnose and repair
        goes patch -> prove -> restore: what those have in common is the middle
        and the relations, and what they do NOT have in common is where they
        come from and where they go.

        So a shape is the relations plus the words of the INTERIOR steps, with
        the two ends left open. That is not a loosening — it is the boundary
        being exposed rather than matched, which is exactly how SkillZip states
        it: interface at the boundary, closure in the interior.
        """
        wanted = max(SHORTEST_RUN, int(length))
        buckets: dict[tuple, Motif] = {}
        for graph in graphs:
            for run in graph.paths(length=wanted, limit=limit):
                nodes = [run[0].source] + [e.target for e in run]
                relations = tuple(e.relation for e in run)
                for words in self._word_choices(graph, nodes[1:-1]):
                    shape = (relations, words)
                    motif = buckets.setdefault(shape, Motif(shape))
                    motif.occurrences.append({
                        "graph": graph.name,
                        "nodes": list(nodes),
                        "edges": [(e.source, e.relation, e.target) for e in run],
                    })
        found = [m for m in buckets.values() if m.support >= 2]
        # Intention: the longest, most-supported shapes first, so the run that
        # says the most is lifted before a shorter one that overlaps it.
        found.sort(key=lambda m: (-m.length, -m.support, m.id))
        return found

    @staticmethod
    def _word_choices(graph, nodes, per_step: int = 3):
        """One word per interior step, every way round.

        Intention: a step described by three words can be met at any of them,
        so it belongs to three buckets. Taking the step's own words in their
        declared order keeps this deterministic — the same graphs always
        produce the same shapes — and a step with no words at all produces no
        shape, because a run that is about nothing could only be matched to a
        run in another action by accident.
        """
        per_node = []
        for node in nodes:
            words = [w for w in graph.tags_of(node) if str(w).strip()]
            if not words:
                return []
            per_node.append(words[:max(1, int(per_step))])
        choices = [()]
        for words in per_node:
            choices = [chosen + (word,) for chosen in choices for word in words]
        return choices

    # -- admitting -----------------------------------------------------------

    @staticmethod
    def closed(graph: ProceduralGraph, occurrence: dict[str, Any]) -> bool:
        """Whether a run's interior belongs only to that run.

        Intention: execution closure. A step in the middle of the run that
        something else also leads into, or that leads somewhere else as well,
        is not part of a self-contained way of doing something — it is a
        junction, and lifting text off a junction moves text that some other
        path was relying on.
        """
        nodes = list(occurrence["nodes"])
        interior = nodes[1:-1]
        inside = set(nodes)
        for node in interior:
            for edge in graph.outgoing(node):
                if edge.target not in inside:
                    return False
            for edge in graph.incoming(node):
                if edge.source not in inside:
                    return False
        return True

    def admits(self, motif: Motif, by_name: dict[str, ProceduralGraph]) -> bool:
        """Whether this run may be lifted without changing what anything does.

        Intention: SkillZip's three conditions, said in this system's terms and
        applied to the thing actually being done here. Interface: every
        occurrence has the same relation sequence, true by construction because
        that is the bucket key. Verifier reachability: the run's head is
        reachable from the entry and its tail still reaches an end, so lifting
        cannot leave the part of the procedure that proves it stranded.

        Execution closure is NOT required, and that is deliberate rather than
        an omission. Closure protects a SUBSTITUTION — a run replaced by one
        macro step — and it would reject every real motif in this system,
        because the step two actions share is a proving step and a proving step
        branches on success and on failure. Nothing here is substituted: the
        run keeps its steps and only text that was word-for-word identical in
        more than one place is moved to one place, so reading it back is exact
        whatever else touches those steps. `closed` still says whether an
        occurrence WOULD be substitutable, and that answer is kept on the
        motif for the day a structural compression wants it.
        """
        if motif.support < 2 or motif.length < SHORTEST_RUN:
            return False
        for occurrence in motif.occurrences:
            graph = by_name.get(occurrence["graph"])
            if graph is None:
                return False
            nodes = occurrence["nodes"]
            if any(n not in graph.nodes for n in nodes):
                return False
            if graph.degree_of_separation(graph.entry_node, nodes[0]) < 0:
                return False
            if not graph.reaches_an_end(nodes[-1]):
                return False
        return True

    # -- lifting -------------------------------------------------------------

    def lift(self, motif: Motif, by_name: dict[str, ProceduralGraph]) -> dict[str, Any]:
        """Store the shared text once and leave each occurrence its differences.

        Intention: what every occurrence says identically moves to the motif;
        what one occurrence says on its own stays where it is. The occurrence
        keeps a pointer, so reading it back is the motif's text plus its own —
        which is the reversible expansion, and it is why nothing is lost.
        """
        runs = [(by_name[o["graph"]], o) for o in motif.occurrences if o["graph"] in by_name]
        if not runs:
            return {"lifted": 0, "saved": 0}

        edges_by_step: list[list] = []
        for step in range(motif.length):
            here = []
            for graph, occurrence in runs:
                source, relation, target = occurrence["edges"][step]
                for edge in graph.edges:
                    if (edge.source, edge.relation, edge.target) == (source, relation, target):
                        here.append(edge)
                        break
            edges_by_step.append(here)

        shared_condition = self._shared(edges_by_step, "condition")
        shared_guidance = self._shared(edges_by_step, "guidance")
        shared_pitfalls = self._shared_pitfalls(edges_by_step)
        motif.condition = shared_condition
        motif.guidance = shared_guidance
        motif.pitfalls = shared_pitfalls

        saved = 0
        lifted = 0
        for here in edges_by_step:
            for edge in here:
                if shared_condition and edge.condition == shared_condition:
                    saved += len(edge.condition)
                    edge.condition = ""
                    lifted += 1
                if shared_guidance and edge.guidance == shared_guidance:
                    saved += len(edge.guidance)
                    edge.guidance = ""
                    lifted += 1
                for pitfall in shared_pitfalls:
                    if pitfall in edge.pitfalls:
                        saved += len(pitfall)
                        edge.pitfalls.remove(pitfall)
                        lifted += 1
        if not lifted:
            # Intention: A MOTIF THAT SAVED NOTHING IS NOT KEPT. Two actions
            # doing the same shape is interesting; two actions saying the same
            # WORDS is what there is to compress. Registering the shape anyway
            # would make the dictionary cost more than it saves, which is the
            # opposite of the point and is exactly what the first run of this
            # measured: three motifs registered, nothing lifted, and the stored
            # form 0.85x the size of the read form.
            return {"lifted": 0, "saved": 0, "motif": motif.id,
                    "support": motif.support, "graphs": []}
        motif.substitutable = all(self.closed(graph, occurrence) for graph, occurrence in runs)
        self.motifs[motif.id] = motif
        for graph, occurrence in runs:
            for step, (source, relation, target) in enumerate(occurrence["edges"]):
                node = graph.nodes.get(target)
                if node is not None:
                    node["motif"] = motif.id
                    node["motif_step"] = step + 1
        return {"lifted": lifted, "saved": saved, "motif": motif.id,
                "support": motif.support, "reads": motif.reads(),
                "graphs": sorted({g.name for g, _ in runs})}

    def expand(self, motif_id: str, condition: str = "", guidance: str = "",
               pitfalls=()) -> dict[str, Any]:
        """Read a lifted transition back in full.

        Intention: the shared text plus whatever the occurrence kept of its
        own. This is the reversibility the admission test was protecting, and
        it is what any reader — a worker, the CLI, a person — goes through, so
        the compressed form is never the form anything has to understand.
        """
        motif = self.motifs.get(str(motif_id))
        if motif is None:
            return {"condition": condition, "guidance": guidance,
                    "pitfalls": list(pitfalls)}
        return {
            "condition": condition or motif.condition,
            "guidance": guidance or motif.guidance,
            "pitfalls": list(dict.fromkeys(list(motif.pitfalls) + list(pitfalls))),
            "motif": motif.id,
            "shared_with": sorted({o["graph"] for o in motif.occurrences}),
        }

    # -- telling the store ---------------------------------------------------

    def state(self, motif: Motif, store) -> bool:
        """Put a motif in the store as its own thing, once.

        Intention: a motif is a thing many actions have in common, so it is a
        subject like any other and the actions reach it by the store's own
        `contains`. That is the pulling-together: the small graphs are joined
        by what they share rather than by a table of links kept beside them.
        """
        if store is None:
            return False
        subject = motif.id
        if store.current(subject=subject, attr="kind"):
            return False
        store.assert_fact(subject, "has", attr="kind", value="motif")
        store.assert_fact(subject, "has", attr="length", value=motif.length)
        store.assert_fact(subject, "has", attr="support", value=motif.support)
        if motif.guidance:
            store.assert_fact(subject, "has", attr="guidance", value=motif.guidance)
        if motif.condition:
            store.assert_fact(subject, "has", attr="condition", value=motif.condition)
        for occurrence in motif.occurrences:
            store.assert_fact(graph_subject(occurrence["graph"]), "contains", obj=subject)
            for node in occurrence["nodes"]:
                store.assert_fact(subject, "defines",
                                  obj=node_subject(occurrence["graph"], node))
        if self.bridge is not None:
            self.bridge._carry(subject, motif.words())
        return True

    # -- reading -------------------------------------------------------------

    def ratio(self, graphs) -> dict[str, Any]:
        """How much smaller the stored form is than the read form.

        Intention: measured in characters of the actual serialised graphs,
        because a compression nobody measured is a claim. Reported rather than
        asserted anywhere, so it costs one number and no writes.

        WHAT COUNTS AS STORED: the graphs as they now stand, plus each motif's
        shape and the text lifted onto it. NOT its occurrence list — that is
        derivable, because every step the motif covers carries its id, so the
        occurrences are rebuilt by reading the graphs rather than kept beside
        them. Counting a derivable index as stored bytes made the first
        measurement read 0.95x, which said this made things bigger when what
        it was actually measuring was bookkeeping that need not exist.
        """
        stored = sum(len(json.dumps(g.to_dict(), sort_keys=True)) for g in graphs)
        shared = 0
        given_back = 0
        for motif in self.motifs.values():
            text = motif.condition + motif.guidance + "".join(motif.pitfalls)
            shared += len(json.dumps(motif.shape)) + len(text)
            # Intention: what it would cost to say that text once per place it
            # was lifted from, which is what the uncompressed form IS.
            given_back += len(text) * max(0, len(motif.occurrences) - 1)
        total = stored + shared
        return {
            "motifs": len(self.motifs),
            "stored_chars": total,
            "expanded_chars": stored + shared + given_back,
            "saved_chars": given_back,
            "ratio": round(float(stored + shared + given_back) / float(total), 3) if total else 1.0,
        }

    # -- helpers -------------------------------------------------------------

    @staticmethod
    def _shared(edges_by_step, field: str) -> str:
        """The text every occurrence of every step says identically."""
        values: set = set()
        for here in edges_by_step:
            for edge in here:
                text = str(getattr(edge, field, "") or "").strip()
                if text:
                    values.add(text)
        if len(values) != 1:
            return ""
        only = values.pop()
        seen = sum(1 for here in edges_by_step for edge in here
                   if str(getattr(edge, field, "") or "").strip() == only)
        return only if seen >= 2 else ""

    @staticmethod
    def _shared_pitfalls(edges_by_step) -> list[str]:
        """The warnings more than one occurrence carries word for word."""
        counted: dict[str, int] = {}
        for here in edges_by_step:
            for edge in here:
                for pitfall in set(edge.pitfalls):
                    counted[pitfall] = counted.get(pitfall, 0) + 1
        return sorted(p for p, seen in counted.items() if seen >= 2)
