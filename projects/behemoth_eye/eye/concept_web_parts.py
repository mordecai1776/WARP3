# WARP3/projects/behemoth_eye/eye/concept_web_parts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/concept_web_parts.py
#  Used by   : projects/behemoth_eye/eye/eye.py (Eye.concept_web: the whole
#              web), projects/behemoth_eye/eye/warp_eye.py (the save writes
#              concept_web.json a section at a time);
#              eye/tests/test_the_save_is_written_in_pieces.py.
#  Uses      : eye/relations/web_edges.py (each_edge_of), eye/edge_set_digest.py (EdgeSet, BUILD_LOG 2228),
#              eye/concept_web_arrays.py (the edges kept beside the file, BUILD_LOG 2863),
#              eye/piece_json.py (Sections, Raw); stdlib json.
#  Description:
#    THE EYE'S CONCEPT WEB, IN ITS PARTS: nodes, edges, tree groups and the
#    counts. `whole` is the web as Eye.concept_web always gave it (the code
#    that was in eye.py, moved here unchanged in what it makes). `sections`
#    gives the same web one section at a time, the edges one edge at a
#    time, so a save writes each and lets it go. Measured 2026-11-12
#    (state/control/commands/out/ramwatch_1536.txt): the web made whole
#    added 1.4 GB to a turn already holding 5.9 GB, at every save.
#  User intention (Andrew, 2026-11-11 21:31): "I am noticing that the ram
#    save does not come from a smooth premise. It works in chunks of time and
#    not in the moment and that can cost so much over time. We need to work
#    in that direction even if we need to breake things into smaller parts"
#    (BUILD_LOG 1574.)
#    `sections` (what the save writes) gives the web compact: each edge one
#    row of numbers, its two names written once in "names", every value kept
#    (BUILD_LOG 2131r): measured 2026-11-20, the key-per-edge file was
#    1.56 GB, about 190 bytes an edge, every key written again on every
#    edge. `expand` turns the compact file back into the whole web, edge for
#    edge. `keyed_sections` is the old key-per-edge form, a section at a time.
#  User intention (Andrew, keep everything, muse-503/510): "A compact version
#    is fine".
#    The compact edge rows come out in runs of EDGE_RUN rows, one piece a run,
#    each run made by one json.dumps (BUILD_LOG 2811): one piece a row was
#    13M+ json.dumps calls and 13M+ pieces through the writer, the hash and
#    the file (concept_web.json 401 s, save_phases.jsonl 2026-12-08 20:38Z).
#    The bytes are the same as one json.dumps a row joined by ", ".
# ============================================================================
"""The Eye's concept web: whole, or a section at a time."""
from __future__ import annotations

import json

from .piece_json import Raw, Sections
from .relations.web_edges import each_edge_of


class WebParts:
    """The concept web of one Eye, for one side and least weight."""

    def __init__(self, eye, side: str = "concepts", min_weight: float = 0.0) -> None:
        """Intention: the Eye read, which side of it, and the least weight an edge is drawn at."""
        self.eye, self.side, self.min_weight = eye, side, min_weight
        # Intention (BUILD_LOG 2228, Grok 747 via Muse 2299): the digest of the edge set (eye/edge_set_digest.py), set
        # when the edges have been gone over once in full; None until then. The save may go over them twice (once to
        # fingerprint, once to write); the set is taken on the first full pass only, so it costs one pass.
        self.edge_set = None

    def _tasks(self) -> dict:
        """Intention: the Eye's tasks by part; none when it has none."""
        eye = self.eye
        return getattr(eye.tasks, "tasks", {}) if hasattr(eye, "tasks") else {}

    def nodes(self) -> list:
        """Intention: every concept, action and task as a node."""
        eye, side = self.eye, self.side
        nodes = []
        node_ids = set()
        if side in ("concepts", "both"):
            for name, pair in eye.concepts.pairs.items():
                node = {
                    "id": name,
                    "side": "concepts",
                    "kind": pair.kind,
                }
                if pair.kind in ("concept", "defined"):
                    node["definition"] = pair.definition
                    node["defined_by"] = pair.defined_by
                elif pair.kind == "synthetic":
                    node["defined_by"] = pair.defined_by
                    node["holds"] = list(pair.holds.keys())
                elif pair.kind == "hidden":
                    node["pattern"] = list(pair.pattern)
                    node["signature"] = pair.signature
                if eye.concept_hierarchy.tree is not None:
                    grp = eye.concept_hierarchy.group_of([name])
                    if grp is not None:
                        node["group"] = grp.uid
                nodes.append(node)
                node_ids.add(name)
        if side in ("actions", "both"):
            for name, pair in eye.actions.pairs.items():
                node = {
                    "id": name,
                    "side": "actions",
                    "kind": getattr(pair, "kind", "action"),
                }
                if eye.action_hierarchy.tree is not None:
                    grp = eye.action_hierarchy.group_of([name])
                    if grp is not None:
                        node["group"] = grp.uid
                nodes.append(node)
                node_ids.add(name)
        for part, task in self._tasks().items():
            task_node_id = f"task: {part}"
            if task_node_id not in node_ids:
                nodes.append({
                    "id": task_node_id,
                    "side": "tasks",
                    "kind": "task",
                    "part": part,
                    "uses": list(task.used),
                    "proven": getattr(task, "proven", False),
                })
                node_ids.add(task_node_id)
        return nodes

    def edges(self):
        """Intention: every drawn edge, one at a time (_drawn); the first full pass also takes the edge set's digest
        (BUILD_LOG 2228), so the save's made line can say whether the web's edges moved, not only its inputs."""
        if self.edge_set is not None:
            yield from self._drawn()
            return
        from .edge_set_digest import EdgeSet
        taking = EdgeSet()
        for edge in self._drawn():
            taking.add(edge)
            yield edge
        self.edge_set = taking.digest()
        # Intention (BUILD_LOG 2228): the Eye the web was made from holds the digest too, for the save's receipt.
        if self.eye is not None:
            self.eye.made_edge_set = self.edge_set

    def _drawn(self):
        """Intention: every drawn edge, one at a time - the relation books' (relations/web_edges.py: each reading
        read once as plain numbers, only drawn twos visited), then each task's uses."""
        eye, side = self.eye, self.side
        if side in ("concepts", "both") and eye.concept_relations.train.names:
            yield from each_edge_of(eye.concept_relations, "concepts", self.min_weight)
        if side in ("actions", "both") and eye.action_relations.train.names:
            yield from each_edge_of(eye.action_relations, "actions", self.min_weight)
        for part, task in self._tasks().items():
            task_node_id = f"task: {part}"
            for used_name in getattr(task, "used", ()):
                yield {
                    "source": task_node_id,
                    "target": used_name,
                    "side": "task_use",
                    "value": 1.0,
                    "stands": True,
                }

    @staticmethod
    def _groups_of(hierarchy, side: str) -> list:
        """Intention: one hierarchy's tree groups."""
        return [{
            "uid": n.uid,
            "side": side,
            "members": list(n.members),
            "depth": n.depth,
            "pair": n.pair,
            "cut": getattr(n, "cut", ""),
            "between": round(float(n.between), 4),
            "gain": round(float(n.gain), 4),
            "combined": round(float(n.combined), 4),
        } for n in hierarchy.tree.walk()]

    def groups(self) -> list:
        """Intention: the tree groups of the sides asked for."""
        eye, side = self.eye, self.side
        groups = []
        if side in ("concepts", "both") and eye.concept_hierarchy.tree is not None:
            groups.extend(self._groups_of(eye.concept_hierarchy, "concepts"))
        if side in ("actions", "both") and eye.action_hierarchy.tree is not None:
            groups.extend(self._groups_of(eye.action_hierarchy, "actions"))
        return groups

    def stats(self, nodes: int, edges: int, standing: int, groups: int) -> dict:
        """Intention: the web's counts and steadiness."""
        eye = self.eye
        return {
            "nodes": nodes,
            "edges": edges,
            "standing_edges": standing,
            "concepts_sets": eye.concept_relations.sets,
            "concepts_mean_gap": round(float(eye.concept_relations.gaps.get("mean", 0.0)), 4),
            "groups": groups,
        }

    def whole(self) -> dict:
        """Intention: the web all at once, as Eye.concept_web gives it."""
        nodes, edges, groups = self.nodes(), list(self.edges()), self.groups()
        standing = sum(1 for e in edges if e.get("stands"))
        return {"nodes": nodes, "edges": edges, "groups": groups,
                "stats": self.stats(len(nodes), len(edges), standing, len(groups))}

    def sections(self) -> Sections:
        """Intention (BUILD_LOG 2131r; Andrew: "A compact version is fine"): the web as the save writes it, compact,
        a section at a time, every value kept (expand reads it back whole).
        Intention (BUILD_LOG 2863): when the Eye was given a home for its web (`web_home`, set by the save in
        warp_eye.py), the edges are kept beside the file as number arrays (eye/concept_web_arrays.py), not as
        3.8 GB of JSON rows; without one, the compact rows as before."""
        home = getattr(self.eye, "web_home", None)
        if home is not None:
            from .concept_web_arrays import array_sections
            return array_sections(self, home)
        return compact_sections(self)

    def keyed_sections(self) -> Sections:
        """Intention: the same web a section at a time, the edges an edge at a time, every key on every edge; each is
        counted as it passes, so the counts at the end are those of what was written."""
        seen = {"nodes": 0, "edges": 0, "standing": 0, "groups": 0}

        def nodes() -> list:
            """Intention: the nodes, counted."""
            made = self.nodes()
            seen["nodes"] = len(made)
            return made

        def edges():
            """Intention: each edge, counted as it passes."""
            for edge in self.edges():
                seen["edges"] += 1
                seen["standing"] += 1 if edge.get("stands") else 0
                yield edge

        def groups() -> list:
            """Intention: the groups, counted."""
            made = self.groups()
            seen["groups"] = len(made)
            return made

        return Sections([("nodes", nodes), ("edges", edges), ("groups", groups),
                         ("stats", lambda: self.stats(seen["nodes"], seen["edges"], seen["standing"], seen["groups"]))])



# Intention (BUILD_LOG 1720, put in 2131r): the columns of one compact edge row, in the order a whole edge's keys come.
EDGE_COLUMNS = ("source", "target", "side", "value", "synonym", "opposite", "broader", "shared", "stands", "order")
COMPACT = "concept_web compact 1: each edge a row of EDGE_COLUMNS; source, target are places in names, side a place " \
          "in sides, stands 1 or 0, null where the edge has no such key (eye/concept_web_parts.py expand)"


class CompactRows:
    """Each edge as a row, its names and sides given a place the first time they are met."""

    def __init__(self) -> None:
        """Intention: no names or sides met yet."""
        self.names, self.sides, self._name_at, self._side_at = [], [], {}, {}

    def _place(self, value: str, found: list, at: dict) -> int:
        """Intention: the place of a name or side, given one the first time it is met."""
        if value not in at:
            at[value] = len(found)
            found.append(value)
        return at[value]

    def row(self, edge: dict) -> list:
        """Intention: one edge as a row; a key the edge does not have is null, so nothing is made up."""
        out = [self._place(edge["source"], self.names, self._name_at),
               self._place(edge["target"], self.names, self._name_at),
               self._place(edge["side"], self.sides, self._side_at)]
        for key in EDGE_COLUMNS[3:]:
            value = edge.get(key)
            out.append((1 if value else 0) if key == "stands" and value is not None else value)
        return out


def compact_sections(parts: WebParts) -> Sections:
    """Intention (BUILD_LOG 1720): the web for the file beside the Eye, compact, a section at a time; the edges a
    row at a time, each name written once after them. The counts are those of what was written."""
    rows, seen = CompactRows(), {"nodes": 0, "edges": 0, "standing": 0, "groups": 0}

    def nodes() -> list:
        """Intention: the nodes, counted."""
        made = parts.nodes()
        seen["nodes"] = len(made)
        return made

    def each_row():
        """Intention: each edge as a row, counted as it passes."""
        for edge in parts.edges():
            seen["edges"] += 1
            seen["standing"] += 1 if edge.get("stands") else 0
            yield rows.row(edge)

    def edges() -> Raw:
        """Intention (BUILD_LOG 2811): the rows as made bytes, in runs (edge_runs), not one piece a row."""
        return Raw(edge_runs(each_row()))

    def groups() -> list:
        """Intention: the groups, counted."""
        made = parts.groups()
        seen["groups"] = len(made)
        return made

    return Sections([("format", lambda: COMPACT), ("edge_columns", lambda: list(EDGE_COLUMNS)),
                     ("nodes", nodes), ("edges", edges), ("names", lambda: rows.names),
                     ("sides", lambda: rows.sides), ("groups", groups),
                     ("stats", lambda: parts.stats(seen["nodes"], seen["edges"], seen["standing"], seen["groups"]))])


# Intention (BUILD_LOG 2811): how many edge rows are made into one piece; big enough that the per-piece cost is gone,
# small enough that a run (a few MB) is let go long before the web is whole.
EDGE_RUN = 50_000


def edge_runs(rows, run: int = EDGE_RUN):
    """Intention (BUILD_LOG 2811): a list of rows as JSON bytes, a run of rows a piece - "[", the runs joined by ", ",
    "]" - exactly the bytes of json.dumps on each row joined by ", " (json.dumps of a list writes its members the same
    way, the same separator), each run made by one json.dumps and let go once given out."""
    yield b"["
    batch, first = [], True
    for row in rows:
        batch.append(row)
        if len(batch) >= run:
            yield (b"" if first else b", ") + json.dumps(batch, ensure_ascii=False)[1:-1].encode("utf-8")
            batch, first = [], False
    if batch:
        yield (b"" if first else b", ") + json.dumps(batch, ensure_ascii=False)[1:-1].encode("utf-8")
    yield b"]"


def expand(compact: dict, home=None) -> dict:
    """Intention: the compact file read back as the whole web (WebParts.whole), edge for edge, key for key.
    Intention (BUILD_LOG 2863): a file whose edges are kept beside it (edges.kept_in) is read from `home`."""
    kept = compact.get("edges")
    if isinstance(kept, dict) and "kept_in" in kept:
        from pathlib import Path
        from .concept_web_arrays import read_edges
        return {"nodes": compact["nodes"], "edges": read_edges(Path(home) / kept["kept_in"]),
                "groups": compact["groups"], "stats": compact["stats"]}
    names, sides, columns = compact["names"], compact["sides"], compact["edge_columns"]
    edges = []
    for row in compact["edges"]:
        edge = {"source": names[row[0]], "target": names[row[1]], "side": sides[row[2]]}
        for key, value in zip(columns[3:], row[3:]):
            if value is not None:
                edge[key] = bool(value) if key == "stands" else value
        edges.append(edge)
    return {"nodes": compact["nodes"], "edges": edges, "groups": compact["groups"], "stats": compact["stats"]}
