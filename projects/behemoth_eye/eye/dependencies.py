# WARP3/projects/behemoth_eye/eye/dependencies.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/dependencies.py
#  Used by   : eye/concept_cycle.py, eye/action_cycle.py, eye/eye.py,
#              eye/prime_space.py (linked_groups, for clusters),
#              eye/fed.py (feeds, fed - which concepts may be asked, BUILD_LOG 2924),
#              eye/tree_explore.py (count), eye/concept_cycle.py (usual) - BUILD_LOG 2925,
#              eye/eye.py (under - a concept's chain, BUILD_LOG 2927; rename - a named concept keeps its tree,
#              BUILD_LOG 2952).
#  Uses      : (stdlib) nothing beyond builtins.
#  Description:
#    What depends on what, read from the activation loop. When a pair fires
#    on a place where other pairs' outputs were already attached, it fired
#    with them there: that is a dependency, weighted by how much they were
#    there. Weights build up across cascades. A dependency unit is a group of
#    pairs joined by dependencies stronger than the average dependency — the
#    average of what has actually been seen, so no number is set — and it is
#    what gets used and trained together.
#    What a pair feeds (BUILD_LOG 2924): the pairs that fired on top of it at
#    least as much as on their usual feeder - read from a small index kept in
#    step with the weights, so asking costs what that one pair feeds, never a
#    pass over every dependency.
#  User intention (Andrew, 2026-09-19):
#    "when a concept forms dependencies from the activation system when they
#    are trained that unit will be used and trained the same will be the
#    case for the action ones."
# ============================================================================
"""Dependencies between pairs, and the units they form."""
from __future__ import annotations


class Dependencies:
    """How strongly each pair has fired on top of each other pair's output."""

    def __init__(self) -> None:
        """Intention: nothing depends on anything until the loop shows it."""
        self.weights: dict = {}
        # Intention (BUILD_LOG 2924): the same weights by what is under (under -> {fired: weight}) and, for each
        # pair that fired, the sum and the count of what it fired on top of - made from `weights` when they are
        # another dict than the one last gone through (eye/keeping.py puts a loaded Eye's in whole).
        self._above: dict = {}
        self._into: dict = {}
        # Intention (BUILD_LOG 2927): the same weights by what fired (fired -> {under: weight}) - what feeds a pair,
        # read for its chain (eye/chain_turns.py) without going through every dependency.
        self._below: dict = {}
        self._indexed = None

    def saw(self, fired: str, present: dict) -> None:
        """Intention: `fired` fired where each of `present` was attached, by that much."""
        self._index()
        for other, amount in present.items():
            if other == fired or amount <= 0.0:
                continue
            key = (str(other), str(fired))
            self._put(key[0], key[1], float(amount), key not in self.weights)
            self.weights[key] = self.weights.get(key, 0.0) + float(amount)

    def _index(self) -> None:
        """Intention: the index made again only when the weights are not the ones it was made from."""
        if self._indexed is not self.weights:
            self._above, self._into, self._below = {}, {}, {}
            for (under, fired), weight in self.weights.items():
                self._put(under, fired, float(weight), True)
            self._indexed = self.weights

    def _put(self, under: str, fired: str, amount: float, new: bool) -> None:
        """Intention: one dependency's amount added to the index; a new one is counted among what `fired` rests on."""
        above = self._above.setdefault(under, {})
        above[fired] = above.get(fired, 0.0) + amount
        below = self._below.setdefault(fired, {})
        below[under] = below.get(under, 0.0) + amount
        into = self._into.setdefault(fired, [0.0, 0])
        into[0] += amount
        into[1] += 1 if new else 0

    def feeds(self, under: str) -> list:
        """Intention: the pairs `under` feeds - those that fired on top of it at least as much as on their usual
        feeder (their own average, of what was seen: no number is set)."""
        self._index()
        return [fired for fired, weight in self._above.get(str(under), {}).items()
                if weight * self._into[fired][1] >= self._into[fired][0]]

    def under(self, name: str) -> list:
        """Intention (BUILD_LOG 2927): the pairs that feed this one - those it fired on top of at least as much as
        on its usual feeder (the same rule as `feeds`, read from the other side)."""
        self._index()
        total, many = self._into.get(str(name), (0.0, 0))
        return [under for under, weight in self._below.get(str(name), {}).items() if weight * many >= total]

    def count(self, name: str) -> int:
        """Intention: how many pairs this one has fired on top of - how thin its tree is (eye/tree_explore.py)."""
        self._index()
        return int(self._into.get(str(name), (0.0, 0))[1])

    def usual(self, name: str) -> float:
        """Intention: how much this pair has usually fired on one of its feeders (nought with none) - what a link
        proven by exploring is written at, so it counts as a feeder like the rest (eye/concept_cycle.py)."""
        self._index()
        total, many = self._into.get(str(name), (0.0, 0))
        return total / many if many else 0.0

    def share(self, name: str, here) -> float | None:
        """Intention (BUILD_LOG 2950): how much of what this pair USUALLY rests on is among `here`, by weight - 0 when
        none of it is, 1 when all of it is; None when nothing feeds it (eye/tree_wake.py). What it usually rests on
        is the same rule as `under`: the feeders it fired on top of at least as much as on its usual feeder (its own
        average - no number is set). What was only sometimes on its pieces (below its average) is not counted, so
        a piece does not have to carry the same odd things its lessons did."""
        self._index()
        below = self._below.get(str(name))
        if not below:
            return None
        total, many = self._into.get(str(name), (0.0, 0))
        usual = {other: weight for other, weight in below.items() if weight * many >= total}
        whole = sum(usual.values())
        if whole <= 0.0:
            return None
        return sum(weight for other, weight in usual.items() if other in here) / whole

    def rename(self, old: str, new: str) -> None:
        """Intention (BUILD_LOG 2952): A PAIR'S TREE FOLLOWS ITS NAME. Every dependency it is in - what it fired on
        top of and what fired on top of it - is carried to the new name, added to whatever the new name already
        had. The weights are made as a new dict, so the index is made again from them (`_index`). Before this a
        concept the Eye found and a person then named kept its relations and its place in the hierarchy but lost
        every link of its tree, and with the trees doing the waking (2950) it was a concept nothing fed."""
        old, new = str(old), str(new)
        if old == new:
            return
        carried: dict = {}
        for (under, fired), weight in self.weights.items():
            key = (new if under == old else under, new if fired == old else fired)
            if key[0] != key[1]:
                carried[key] = carried.get(key, 0.0) + float(weight)
        self.weights = carried

    def fed(self, name: str) -> bool:
        """Intention: whether this pair has ever fired on top of another."""
        self._index()
        return str(name) in self._into

    def units(self) -> list:
        """Groups of pairs joined by stronger-than-average dependencies, largest first.

        Intention: each unit is a list of pair names; a pair with no strong
        dependency is not in a unit.
        """
        return linked_groups(self.weights)


def linked_groups(weights: dict) -> list:
    """Groups of names joined by links at least as strong as the average link, largest first.

    Intention: the one rule for "belongs together" wherever the Eye needs it
    — dependency units, prime-space clusters — judged against what was seen,
    so no number is set.
    """
    if not weights:
        return []
    average = sum(weights.values()) / len(weights)
    links: dict = {}
    for (a, b), w in weights.items():
        if w >= average:
            links.setdefault(a, set()).add(b)
            links.setdefault(b, set()).add(a)
    seen, groups = set(), []
    for start in sorted(links):
        if start in seen:
            continue
        group, stack = set(), [start]
        while stack:
            name = stack.pop()
            if name in group:
                continue
            group.add(name)
            stack.extend(links[name] - group)
        seen |= group
        groups.append(sorted(group))
    return sorted(groups, key=len, reverse=True)
