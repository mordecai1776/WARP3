# WARP3/projects/behemoth_eye/eye/hierarchy/node_pairs.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/hierarchy/node_pairs.py
#  Used by   : eye/hierarchy/hierarchy.py (Hierarchy.node_pairs — run after
#              each cascade that is not quiet), eye/tests/test_hierarchy.py.
#  Uses      : eye/need_rule.py (Need — whether a group is worth a pair),
#              eye/relations/space.py (ConceptSpace — whether it is far
#              enough from its sibling to be a concept),
#              eye/pace.py (Pace — what the group pairs are learning a
#              second), the Eye (concepts, activation layer, `_settle`,
#              growth receipts); torch; (stdlib) time.
#  Description:
#    HIDDEN NETWORKS FOR THE GROUPS. Every proven cut in the tree has two
#    sides. The group's own pair is a hidden pair taught its first side as
#    what it IS and its second side as what it IS NOT — so the pair's own
#    inverse network is the other side. That is how a cut is inverted the
#    way pairs are: the "is not" of one side is the "is" of the other, and a
#    cut between opposites becomes one pair that holds both.
#    Rows come from the cascade just run: the looks the members of each side
#    fired on. A look both sides fired on teaches neither.
#    GROWN BY NEED (need_rule.py). A group already told apart by one of its
#    own members (a member that fires on all of one side and none of the
#    other) needs no pair of its own. What a new pair would bring is the
#    share of the looks no single member tells apart; it is made when that,
#    per second a group pair costs, is at least what the group pairs already
#    made are learning a second. A group that has a pair is taught it on
#    every cascade both its sides fired in, and what that bought a second is
#    measured. And a group gets its own pair only when its two sides, each
#    taken whole, are surely as far apart as the closest two real concepts
#    are (relations/space.py) — so the hidden concepts fill the space at the
#    spacing real ones have, not closer. A group's pair runs in the cascade
#    only once it tells its sides apart better than any one of its members
#    does (`_earned`) —
#    until then it costs the looks nothing.
#    The pair's signature is the group's two sides (+1 first side, -1
#    second), and what it fires over (`near`) is the tokens placed at the
#    group — so the WARP's naming step (work/side/eye_names.py) can ask the
#    models and the web what it is, and it graduates into a named concept by
#    agreement, as every hidden pair does.
#  User intention (Andrew, 2026-09-25): "It sees the task and makes models to
#    try to separate out all the smaller parts into hidden networks and then
#    in time those graduate out into real concept pairs. We need to have it
#    have a system to do that as well where it looks online through what it
#    can produce and try's to fit a token/tag set to it."
# ============================================================================
"""A hidden pair for each proven group, one side as "is" and the other as "is not", made by need."""
from __future__ import annotations

import time

import torch

from ..need_rule import Need
from ..pace import Pace
from .placing import fitted


def sides_seen(node, fired_on: dict) -> tuple:
    """Intention: the looks only the first side's members fired on, and those only the second side's did."""
    a = set().union(*[fired_on.get(m, set()) for m in node.sides[0].members]) if node.sides else set()
    b = set().union(*[fired_on.get(m, set()) for m in node.sides[1].members]) if node.sides else set()
    return a - b, b - a


def told_apart(node, fired_on: dict, a: set, b: set) -> float:
    """Intention: the share of these looks the best single member already tells apart (either way round)."""
    total = len(a) + len(b)
    if total == 0:
        return 1.0
    best = 0.0
    for m in node.members:
        on = fired_on.get(m, set())
        best = max(best, (len(on & a) + len(b - on)) / total, (len(on & b) + len(a - on)) / total)
    return best


def right_share(pair, rows: torch.Tensor, labels: list) -> float:
    """Intention: how much of these looks the pair answers the right way round."""
    strength = pair.strength(rows)
    return float(sum(1 for s, is_it in zip(strength.tolist(), labels) if (s > 0.0) == bool(is_it))) / max(len(labels), 1)


class NodePairs:
    """The groups' hidden pairs: made by need, taught on every cascade they can be."""

    def __init__(self) -> None:
        """Intention: nothing measured yet — the first group that needs a pair gets one."""
        self.pace = Pace()
        self.each = 0.0
        self.steps = 0
        # Intention: each group pair's own record — what its teaching buys a
        # second, and how right it was the last time it was taught.
        self.paces: dict = {}
        self.last: dict = {}

    def _cost(self, seconds: float) -> None:
        """Intention: what one group-pair step costs, as a running mean."""
        self.steps += 1
        self.each += (float(seconds) - self.each) / self.steps

    def step(self, eye, tree, run, piece: str) -> list:
        """Every proven group seen on both sides in this cascade: taught if it has a pair, given one if it needs it. The names made."""
        made = []
        for node in tree.walk():
            if not node.sides:
                continue
            a, b = sides_seen(node, run.fired_on)
            if not a or not b:
                continue
            keys = sorted(a) + sorted(b)
            rows = torch.stack([run.rows[k] for k in keys]).float()
            labels = [True] * len(a) + [False] * len(b)
            pair = eye.concepts.pairs.get(node.pair) if node.pair else None
            started = time.monotonic()
            if pair is not None:
                self._teach(eye, node, pair, rows, labels, started, run.fired_on, a, b)
                continue
            gain = 1.0 - told_apart(node, run.fired_on, a, b)
            if not Need.worth(gain, self.each, self.pace):
                continue
            # Intention: A CONCEPT OF ITS OWN ONLY WHEN IT IS AS FAR FROM ITS
            # SIBLING AS REAL CONCEPTS ARE (relations/space.py). With no scale
            # yet (fewer than two real concepts measured) need alone decides.
            apart = self._apart(eye, node)
            if apart is False:
                continue
            made.append(self._make(eye, node, rows, labels, run, piece))
            self._cost(time.monotonic() - started)
        return made

    @staticmethod
    def _apart(eye, node):
        """Intention: whether the group's two sides, each taken whole, are surely as far apart as two real concepts — None with no scale."""
        from ..relations.space import ConceptSpace, trusted
        space = ConceptSpace(eye.concept_relations, {n: p.kind for n, p in eye.concepts.pairs.items()}, trusted(eye))
        return space.apart({m: 1.0 for m in node.sides[0].members},
                           {m: 1.0 for m in node.sides[1].members})["enough"]

    @staticmethod
    def _earned(eye, node, pair, right: float, fired_on: dict, a: set, b: set) -> None:
        """Intention: the group's pair joins the cascade once it answers its looks better than any one member tells them apart."""
        layer = eye.concept_activation
        if layer.pair is not None and pair.name in layer.pair.classes:
            return
        if right > told_apart(node, fired_on, a, b):
            layer.join(pair.name)
            eye.growth.record("hidden", pair.name, f"group {node.uid}'s pair joins the cascade: right {right:.2f}")

    def _teach(self, eye, node, pair, rows: torch.Tensor, labels: list, started: float,
               fired_on: dict, a: set, b: set) -> None:
        """A group's pair taught this cascade's looks — while that is worth it, or when it has got worse.

        Intention: TAUGHT BY NEED TOO. A pair that answers every look right
        is not taught; one whose teaching has stopped buying anything waits
        (pace.py), until it answers worse than it did when last taught —
        then the need is back and it is taught again.
        """
        before = right_share(pair, rows, labels)
        own = self.paces.setdefault(node.uid, Pace())
        if before >= 1.0 or not (own.worth() or before < self.last.get(node.uid, 1.0)):
            return
        pair.learn(rows, labels)
        seconds = time.monotonic() - started
        after = right_share(pair, rows, labels)
        self._earned(eye, node, pair, after, fired_on, a, b)
        own.add(after - before, seconds, len(labels))
        self.pace.add(after - before, seconds, len(labels))
        self.last[node.uid] = after
        self._cost(seconds)

    def kept(self) -> dict:
        """Intention: every record as plain data."""
        return {"pace": _pace_kept(self.pace), "each": self.each, "steps": self.steps,
                "paces": {str(k): _pace_kept(p) for k, p in self.paces.items()},
                "last": {str(k): v for k, v in self.last.items()}}

    @classmethod
    def restore(cls, kept: dict) -> "NodePairs":
        """Intention: back as kept."""
        out = cls()
        kept = kept or {}
        out.pace = Pace.of({"pace": kept.get("pace")})
        out.each, out.steps = float(kept.get("each", 0.0)), int(kept.get("steps", 0))
        out.paces = {int(k): Pace.of({"pace": p}) for k, p in (kept.get("paces") or {}).items()}
        out.last = {int(k): float(v) for k, v in (kept.get("last") or {}).items()}
        return out

    def _make(self, eye, node, rows: torch.Tensor, labels: list, run, piece: str) -> str:
        """Intention: the group's pair made and taught its sides until it answers them, with a receipt — the cascade takes it once it earns it (`_earned`)."""
        pair = eye.concepts.add_hidden([piece])
        pair.born = eye.pieces
        pair.signature = {**{m: 1.0 for m in node.sides[0].members}, **{m: -1.0 for m in node.sides[1].members}}
        pair.near = {t: node.tokens[t][0] for t in fitted(node)}
        # Intention: NOT IN THE CASCADE UNTIL IT EARNS IT. Measured on the real
        # Eye (2026-09-26): a pair joined to the activation layer starts with
        # an even share, so it ran on every look of every cascade, and each
        # new group pair made every look after it slower. A group's pair is
        # taught on its own looks (`_teach`) and joins the cascade only once
        # it tells the two sides apart better than any one of its members.
        eye._settle(pair, rows, labels)
        node.pair = pair.name
        eye.growth.record("hidden", pair.name,
                          f"group {node.uid} split in two ({len(node.sides[0].members)} | "
                          f"{len(node.sides[1].members)}, between {node.between:+.2f})")
        return pair.name


def _pace_kept(pace: Pace) -> dict:
    """Intention: a pace as plain data."""
    known: dict = {}
    pace.into(known)
    return known["pace"]
