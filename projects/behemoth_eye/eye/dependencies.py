# WARP3/projects/behemoth_eye/eye/dependencies.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/dependencies.py
#  Used by   : eye/concept_cycle.py, eye/action_cycle.py, eye/eye.py,
#              eye/prime_space.py (linked_groups, for clusters).
#  Uses      : (stdlib) nothing beyond builtins.
#  Description:
#    What depends on what, read from the activation loop. When a pair fires
#    on a place where other pairs' outputs were already attached, it fired
#    with them there: that is a dependency, weighted by how much they were
#    there. Weights build up across cascades. A dependency unit is a group of
#    pairs joined by dependencies stronger than the average dependency — the
#    average of what has actually been seen, so no number is set — and it is
#    what gets used and trained together.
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

    def saw(self, fired: str, present: dict) -> None:
        """Intention: `fired` fired where each of `present` was attached, by that much."""
        for other, amount in present.items():
            if other == fired or amount <= 0.0:
                continue
            key = (str(other), str(fired))
            self.weights[key] = self.weights.get(key, 0.0) + float(amount)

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
