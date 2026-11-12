# WARP2/projects/behemoth_eye/eye/concept_web_parts.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/concept_web_parts.py
#  Used by   : projects/behemoth_eye/eye/eye.py (Eye.concept_web: the whole
#              web), projects/behemoth_eye/eye/warp_eye.py (the save writes
#              concept_web.json a section at a time);
#              eye/tests/test_the_save_is_written_in_pieces.py.
#  Uses      : eye/relations/web_edges.py (each_edge_of),
#              eye/piece_json.py (Sections).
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
# ============================================================================
"""The Eye's concept web: whole, or a section at a time."""
from __future__ import annotations

from .piece_json import Sections
from .relations.web_edges import each_edge_of


class WebParts:
    """The concept web of one Eye, for one side and least weight."""

    def __init__(self, eye, side: str = "concepts", min_weight: float = 0.0) -> None:
        """Intention: the Eye read, which side of it, and the least weight an edge is drawn at."""
        self.eye, self.side, self.min_weight = eye, side, min_weight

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
        """Intention: the same web a section at a time, the edges an edge at a time; each is counted as it passes,
        so the counts at the end are those of what was written."""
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
