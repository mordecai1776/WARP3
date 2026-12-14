# WARP3/projects/behemoth_eye/eye/hierarchy/hierarchy.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/hierarchy/hierarchy.py
#  Used by   : eye/eye.py (Eye.concept_hierarchy, Eye.action_hierarchy —
#              updated after each cascade, read when a part is used alone),
#              eye/keeping.py, warp2/app/pages/eye_tree.py (through the kept
#              Eye), eye/tests/test_hierarchy.py.
#  Uses      : eye/hierarchy/{tree,placing,influence,rebuild,node_pairs}.py,
#              eye/relations/four_way.py (pair_readings); (stdlib) time.
#  Description:
#    ONE SIDE'S HIERARCHY, whole. It holds the tree and keeps it true:
#      * update — when need says (rebuild.py), the tree is built again from
#        the relations (tree.py), each group keeps who it was (its uid and
#        pair), and every token and tag is placed in it (placing.py);
#      * node_pairs — after a cascade, each proven group is given or taught
#        its own hidden pair (node_pairs.py; concept side only — the action
#        side has no looks to teach from);
#      * group_of — the smallest group that holds some names: what a part
#        belongs to in the master;
#      * company — what a part uses in the master: the rest of its group,
#        and the group's own pair, strongest relation first. A part read
#        alone brings these in (Eye.readings), and an action taken alone
#        is given the actions of its group that load before it
#        (Eye.company_steps);
#      * trace — what a name was built from (influence.py).
#  User intention (Andrew, 2026-09-25): "We should probably build in a true
#    hierarchy system into the eye to handle all of this easier ... The
#    activation system should be a good place to mine for almost all of it."
#    And (2026-09-26) "lets have it see what each smaller part uses in the
#    activation cycle in the master and have them use them when they are
#    alone ... and this should be the same for the action side."
# ============================================================================
"""One side of the Eye's hierarchy: built by need, tokens placed, groups given pairs, parts given their company."""
from __future__ import annotations

import time

from ..relations.four_way import pair_readings
from .influence import trace
from .node_pairs import NodePairs
from .placing import place, spreads
from .rebuild import Rebuild
from .tree import Node, TreeBuilder, carry_over


class Hierarchy:
    """The tree of one side of the Eye, and everything that keeps it true."""

    def __init__(self, side: str) -> None:
        """Intention: no tree until the relations have something to build one from."""
        self.side = str(side)
        self.tree: Node | None = None
        self.rebuild = Rebuild()
        self.next_uid = 0
        self.pairs = NodePairs()
        self.placed: dict = {}
        self.spread: dict = {}
        self.seconds = 0.0

    def update(self, book, dependencies=None, alive=None) -> bool:
        """The tree built again if need says so; whether it was.

        Intention: the uid counter only grows, so a group's uid is never
        given to another group.
        """
        if not self.rebuild.due(book.sets) or not book.train.names:
            return False
        started = time.monotonic()
        # Intention (BUILD_LOG 2931): the held-back relations are read for the pairs that have sums, as the
        # book's own table is - never a table as wide as every name squared.
        builder = TreeBuilder(book.table(), book.train.index, pair_readings(book.held), book.held.index,
                              book.order)
        # Intention: only the names still in the Eye — a merged or retired
        # one keeps its sums (nothing is thrown away) but has no place.
        tree = builder.build([n for n in book.train.names if alive is None or n in alive])
        self.next_uid, moved = carry_over(tree, self.tree, self.next_uid)
        # Intention: each cut's two sides compared whole, as combinations.
        for node in tree.walk():
            if node.sides:
                node.combined = book.combined({m: 1.0 for m in node.sides[0].members},
                                              {m: 1.0 for m in node.sides[1].members})["value"]
        self.tree = tree
        if dependencies is not None:
            self.placed = place(self.tree, dependencies.weights)
            # Intention: how spread each token is — what tells a hub from a
            # token of its own (token_concepts.py).
            self.spread = spreads(dependencies.weights)[0]
        self.rebuild.done(book.sets, moved)
        self.seconds = time.monotonic() - started
        return True

    def node_pairs(self, eye, run, piece: str) -> list:
        """Intention: each proven group seen on both sides given or taught its pair; the names made."""
        if self.tree is None:
            return []
        return self.pairs.step(eye, self.tree, run, piece)

    def group_of(self, names) -> Node | None:
        """Intention: the smallest group holding every one of these names that is in the tree; None with no tree or none of them in it."""
        if self.tree is None:
            return None
        wanted = {str(n) for n in names} & set(self.tree.members)
        if not wanted:
            return None
        node = self.tree
        while True:
            inner = next((s for s in node.sides if wanted <= set(s.members)), None)
            if inner is None:
                return node
            node = inner

    def company(self, names, book=None) -> list:
        """What these names use in the master: the rest of their group and its pair, strongest relation to them first.

        Intention: the group is the smallest one holding them all — a part
        whose names sit in one small group brings little; one spread over
        the whole tree brings the whole tree, which is what it used.
        """
        names = [str(n) for n in names]
        group = self.group_of(names)
        if group is None:
            return []
        others = [m for m in group.members if m not in names]
        if book is not None:
            # Intention (2026-11-08, BUILD_LOG 1465): how strongly each is tied to these names - its strongest
            # relation to any of them - read once for all (RelationBook.strongest), not pair by pair.
            strength = book.strongest(names, others)
            others.sort(key=lambda m: -strength[m])
        inside = [n.pair for n in group.walk() if n.pair and n.pair not in names]
        return list(dict.fromkeys(inside + others))

    def trace(self, name: str, dependencies, order=None) -> dict:
        """Intention: what a name was built from, traced back through influence and load order."""
        return trace(name, dependencies.weights, order)

    def rename(self, old: str, new: str) -> None:
        """Intention: a graduated pair keeps its place — as a member, and as a group's own pair."""
        if self.tree is None:
            return
        for node in self.tree.walk():
            node.members = [new if m == old else m for m in node.members]
            node.loose = [new if m == old else m for m in node.loose]
            if node.pair == old:
                node.pair = new

    def kept(self) -> dict:
        """Intention: the tree and every record as plain data."""
        return {"side": self.side, "tree": self.tree.as_dict() if self.tree is not None else None,
                "rebuild": self.rebuild.kept(), "next_uid": self.next_uid, "pairs": self.pairs.kept(),
                "placed": dict(self.placed), "spread": dict(self.spread), "seconds": self.seconds}

    @classmethod
    def restore(cls, kept: dict, side: str) -> "Hierarchy":
        """Intention: back as kept; an Eye saved before it had a hierarchy starts with none."""
        out = cls(side)
        if not kept:
            return out
        out.tree = Node.from_dict(kept["tree"]) if kept.get("tree") else None
        out.rebuild = Rebuild.restore(kept.get("rebuild"))
        out.next_uid = int(kept.get("next_uid", 0))
        out.pairs = NodePairs.restore(kept.get("pairs"))
        out.placed = dict(kept.get("placed") or {})
        out.spread = dict(kept.get("spread") or {})
        out.seconds = float(kept.get("seconds", 0.0))
        return out
