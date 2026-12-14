# WARP3/projects/behemoth_eye/eye/hierarchy/tree.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/hierarchy/tree.py
#  Used by   : eye/hierarchy/hierarchy.py (Hierarchy — builds it again when
#              need says), eye/hierarchy/{placing,node_pairs}.py, eye/
#              keeping.py (through the hierarchy), warp2/app/pages/eye_tree.py,
#              eye/tests/test_hierarchy.py.
#  Uses      : eye/hierarchy/split.py (one cut), eye/relations/four_way.py
#              (the relations of what was learned from and what was held
#              back), eye/relations/pair_table.py (PairTable, block_of - the
#              relations held as their pairs), eye/relations/sparse_sums.py
#              (unpack); torch; (stdlib) dataclasses.
#  Description:
#    THE HIERARCHY, arising from the relations — how alike names' answers are
#    and how alike their places in the firing order are (counted by strength),
#    each weighed by how much it separates the names. The root holds every name the
#    Eye has relations for. A group is cut in two (split.py) and each side is
#    cut again, for as long as a cut is better than chance BOTH on the looks
#    it was learned from AND on the looks held back — so a split is proven,
#    never assumed, and there is no set depth. Names that stand in no
#    relation with any other in the group are "loose": held at that group,
#    not forced into a side.
#    Every group (Node) keeps:
#      * members — every name under it;
#      * sides — its two children, or none when it is not cut;
#      * cut — how it was cut: "kinds" (by how strongly its names are
#        related at all, either way) or "sides" (by the sign of their
#        relations — synonyms together, opposites apart);
#      * between — the mean relation across its two sides: below 0 the two
#        sides are opposites (the inverse of each other), near 0 they are
#        different kinds, above 0 related kinds. A weight, not a label;
#      * combined — the two sides taken each as one combination of its
#        members (every member at the same weight) and compared whole:
#        below 0, the sides together are opposites of each other;
#      * first — which side loads first in the cascades (-1..1);
#      * gain, held — the cut's gain over chance, learned and held back;
#      * pair — the hidden pair the group was given (node_pairs.py), if any;
#      * tokens — the tokens and tags placed at it (placing.py);
#      * uid — kept across rebuilds, by which old group it most overlaps.
#  User intention (Andrew, 2026-09-25): "We should probably build in a true
#    hierarchy system into the eye to handle all of this easier that way we
#    can try to map out opposite concepts as well. We need something that
#    will naturally arise with training."
# ============================================================================
"""The Eye's hierarchy: groups cut in two by their relations, while each cut is proven."""
from __future__ import annotations

from dataclasses import dataclass, field

import torch

from ..relations.pair_table import PairTable, block_of
from ..relations.sparse_sums import unpack
from .split import gain_of, split


@dataclass
class Node:
    """One group of the hierarchy."""

    uid: int
    members: list
    sides: list = field(default_factory=list)
    loose: list = field(default_factory=list)
    between: float = 0.0
    first: float = 0.0
    gain: float = 0.0
    held: float = 0.0
    pair: str = ""
    tokens: dict = field(default_factory=dict)
    depth: int = 0
    cut: str = ""
    combined: float = 0.0

    def walk(self):
        """Intention: this group and every group under it, top first."""
        yield self
        for side in self.sides:
            yield from side.walk()

    def as_dict(self) -> dict:
        """Intention: the group as plain data, sides inside it."""
        return {"uid": self.uid, "members": list(self.members), "loose": list(self.loose),
                "between": self.between, "first": self.first, "gain": self.gain, "held": self.held,
                "pair": self.pair, "tokens": dict(self.tokens), "depth": self.depth, "cut": self.cut,
                "combined": self.combined,
                "sides": [s.as_dict() for s in self.sides]}

    @classmethod
    def from_dict(cls, kept: dict) -> "Node":
        """Intention: a group back from plain data."""
        node = cls(int(kept["uid"]), list(kept["members"]), [], list(kept.get("loose", [])),
                   float(kept.get("between", 0.0)), float(kept.get("first", 0.0)),
                   float(kept.get("gain", 0.0)), float(kept.get("held", 0.0)),
                   str(kept.get("pair", "")), dict(kept.get("tokens", {})), int(kept.get("depth", 0)),
                   str(kept.get("cut", "")), float(kept.get("combined", 0.0)))
        node.sides = [cls.from_dict(s) for s in kept.get("sides", [])]
        return node


def _weights(table: dict, index: dict, names: list) -> torch.Tensor:
    """Intention: the relations among these names that stand — any that does not is taken as nothing."""
    if not names:
        return torch.zeros(0, 0)
    have = [n for n in names if n in index]
    out = torch.zeros(len(names), len(names), dtype=torch.float64)
    if len(have) < 2:
        return out
    at = torch.tensor([index[n] for n in have])
    mine = torch.tensor([names.index(n) for n in have])
    stands, value = block_of(table["stands"], at, at), block_of(table["value"], at, at)
    v = torch.where(stands, value, torch.zeros((), dtype=value.dtype, device=value.device))
    out[mine.unsqueeze(1), mine.unsqueeze(0)] = v.double().cpu()
    return out


def _related(table: dict, index: dict, names: list) -> set:
    """The names in a standing relation (not 0) with another of these names - the only ones a cut can use.

    Intention (BUILD_LOG 2931; Andrew 2026-12-13 11:21: "It should have millions of concepts in the end and only a
    few should be tought or fire at any given time"): FOUND FROM THE PAIRS, NOT FROM A FULL TABLE. Before, a group
    of every name was laid out as a table of every name squared just to see who had any relation at all - 14,721
    names for the 574 that had one (measured on the live Eye, 2026-12-14). A table held as its pairs is read
    through its pairs; a table held in full (the firing order's, a small one) is read as before.
    """
    have = [n for n in names if n in index]
    if len(have) < 2:
        return set()
    value, stands = table["value"], table["stands"]
    if isinstance(value, PairTable):
        inside = torch.zeros(value.size, dtype=torch.bool, device=value.device)
        inside[torch.tensor([index[n] for n in have], dtype=torch.long, device=value.device)] = True
        rows, cols = unpack(value.keys)
        tied = stands.at(rows, cols).bool() & (value.vals != 0) & (rows != cols) & inside[rows] & inside[cols]
        # Intention: both names of each such pair - a relation read from one side only still ties the other in.
        found = set(torch.unique(torch.cat([rows[tied], cols[tied]])).tolist())
        return {n for n in have if index[n] in found}
    at = torch.tensor([index[n] for n in have])
    v = torch.where(block_of(stands, at, at), block_of(value, at, at), torch.zeros(())).abs()
    return {n for n, any_ in zip(have, ((v.sum(dim=1) > 0) | (v.sum(dim=0) > 0)).tolist()) if any_}


class TreeBuilder:
    """Builds the hierarchy from the relations, and keeps each group's uid across rebuilds."""

    def __init__(self, train_table: dict, train_index: dict, held_table: dict, held_index: dict,
                 order=None) -> None:
        """Intention: the relations learned from and held back, and the load order, as they are now."""
        self.train, self.train_index = train_table, train_index
        self.held, self.held_index = held_table, held_index
        self.order = order
        self.next_uid = 0
        # Intention: THE FIRING ORDER AS A RELATION TOO — how alike two names'
        # places in the load order are (relations/order.py `stages`), beside
        # how alike their answers are. How much each counts is measured, not
        # set: each is weighed by the gain its own best cut of all the names
        # has over chance (`_weigh`).
        self.stage = None
        if order is not None and order.names:
            stages = order.stages()
            self.stage = {"value": stages, "stands": stages != 0}
        self.mix = (1.0, 0.0)

    def _weigh(self, names: list) -> None:
        """Intention: how much the answers and the firing order each count — by the gain of each one's own cut of all the names."""
        if self.stage is None:
            self.mix = (1.0, 0.0)
            return
        gains = []
        for table, index in ((self.train, self.train_index), (self.stage, self.order.index)):
            # Intention (BUILD_LOG 2931): only the names that have a relation here are laid out - a name with none
            # is a row and column of nothing, and adds nothing to either cut's gain.
            near = _related(table, index, names)
            w = _weights(table, index, [n for n in names if n in near])
            gains.append(max(split(w.abs())[1], split(w)[1], 0.0))
        total = sum(gains)
        self.mix = (gains[0] / total, gains[1] / total) if total > 0 else (0.5, 0.5)

    def _both(self, table: dict, index: dict, names: list) -> torch.Tensor:
        """Intention: the answers' relations (learned or held back) and the firing order's, blended as measured."""
        w = _weights(table, index, names)
        if self.stage is None or self.mix[1] <= 0.0:
            return w
        return self.mix[0] * w + self.mix[1] * _weights(self.stage, self.order.index, names)

    def _near(self, names: list) -> list:
        """Intention (BUILD_LOG 2931): the names of a group that could be tied to another of it - by their answers,
        or by the firing order when that counts - in the group's own order. Only these are laid out as a table."""
        near = _related(self.train, self.train_index, names)
        if self.stage is not None and self.mix[1] > 0.0:
            near |= _related(self.stage, self.order.index, names)
        return [n for n in names if n in near]

    def _order_between(self, a: list, b: list) -> float:
        """Intention: how surely side a loads before side b, over every two of their names that were ordered."""
        if self.order is None:
            return 0.0
        idx = self.order.index
        ia = [idx[n] for n in a if n in idx]
        ib = [idx[n] for n in b if n in idx]
        if not ia or not ib:
            return 0.0
        before = self.order.before[ia][:, ib]
        both = self.order.both[ia][:, ib]
        total = float(both.sum())
        return float(before.sum()) / total if total > 0 else 0.0

    @staticmethod
    def _cut(wt, wh):
        """The first proven cut of a group: by kind, else by sides — (side, how, gain, held) or None.

        Intention: KINDS BEFORE SIDES. Two names are of one kind when they
        are strongly related either way — synonyms and opposites alike
        (hot, warm, cold are all about heat). So a group is first cut by how
        strongly its names are related at all; only when it is one kind is
        it cut by the sign of its relations, which puts opposites on
        opposite sides (hot, warm | cold). Each cut must be proven on the
        held-back looks too.
        """
        for how, train, held in (("kinds", wt.abs(), wh.abs()), ("sides", wt, wh)):
            side, gain = split(train)
            if gain <= 0.0:
                continue
            proven = gain_of(held, side)
            if proven > 0.0:
                return side, how, gain, proven
        return None

    def build(self, names: list, depth: int = 0) -> Node:
        """One group and, while each cut is proven, the groups under it."""
        node = Node(self.next_uid, list(names), depth=depth)
        self.next_uid += 1
        if depth == 0:
            self._weigh(list(names))
        # Intention (BUILD_LOG 2931): who is tied is read among the names that have any relation (`_near`); the rest
        # have none and are loose, as they were when every name was laid out.
        near = self._near(list(names))
        w = self._both(self.train, self.train_index, near)
        tied = [n for i, n in enumerate(near) if float(w[i].abs().sum()) > 0.0]
        held = set(tied)
        node.loose = [n for n in names if n not in held]
        if len(tied) < 2:
            return node
        wt = self._both(self.train, self.train_index, tied)
        wh = self._both(self.held, self.held_index, tied)
        cut = self._cut(wt, wh)
        if cut is None:
            return node
        side, node.cut, node.gain, node.held = cut
        a = [n for n, s in zip(tied, side.tolist()) if s > 0]
        b = [n for n, s in zip(tied, side.tolist()) if s <= 0]
        ia = [tied.index(n) for n in a]
        ib = [tied.index(n) for n in b]
        across = wt[ia][:, ib]
        node.between = float(across.mean()) if across.numel() else 0.0
        node.first = self._order_between(a, b)
        node.sides = [self.build(a, depth + 1), self.build(b, depth + 1)]
        return node


def jaccard(a, b) -> float:
    """Intention: how much two groups share, of all they hold between them."""
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 0.0


def carry_over(new: Node, old: Node, next_uid: int) -> tuple:
    """Each new group given the uid, pair and name-fit of the old group it most overlaps, when that is more than half.

    Intention: A GROUP KEEPS WHO IT IS across rebuilds — its hidden pair
    and what it learned stay with it while it is mostly the same names.
    What changed is how many names now sit in a group that is not the old
    one: 0, nothing moved; 1, everything did (what rebuild.py waits by).
    Returns (the next free uid, the share that changed).
    """
    olds = list(old.walk()) if old is not None else []
    used: set = set()
    moved, total = 0, 0
    for node in new.walk():
        best, best_j = None, 0.0
        for o in olds:
            if o.uid in used:
                continue
            j = jaccard(node.members, o.members)
            if j > best_j:
                best, best_j = o, j
        if best is not None and best_j > 0.5:
            node.uid, node.pair = best.uid, best.pair
            used.add(best.uid)
            moved += round(len(node.members) * (1.0 - best_j))
        else:
            node.uid = next_uid
            next_uid += 1
            moved += len(node.members)
        total += len(node.members)
    return next_uid, (moved / total if total else 0.0)
