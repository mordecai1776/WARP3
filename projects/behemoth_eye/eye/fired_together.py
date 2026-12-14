# WARP3/projects/behemoth_eye/eye/fired_together.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/fired_together.py
#  Used by   : eye/eye.py (Eye._joined_from - bigger concepts above concepts that fired together);
#              eye/tests/test_bigger_concepts_grow_from_what_fires_together.py.
#  Uses      : nothing but builtins.
#  Description:
#    WHERE BIGGER CONCEPTS COME FROM. A look two or more concepts fired on is those concepts together - the
#    start of a concept above them. From one cascade this gives every such look with who fired on it (its
#    signature), leaving out a look that a concept in it already stands for: one of the concepts there is fed
#    by every other one there, so the group already has its bigger concept and nothing more is to be found in
#    it. What comes back across pieces is judged by the Eye's own hidden finder (eye/hidden_finder.py), as the
#    other hidden concepts are; this only says what was together.
#    It also gives the state the new concept's node is taught on: the state of the cycle after its members had
#    all fired - where the trees will ask it (eye/fed.py).
#  User intention (Andrew, 2026-12-13 13:51): "The concepts should fire in layers and they should feed into each
#    other. That should narrow them down because they should form trees that funnel into bigger concepts."
#    (2026-12-05 13:18): "the concepts should feed into bigger concepts" - "a entire system to create hidden
#    concepts on top of hidden concepts for this exact scenario". (2026-12-13 17:33, to the list of what was not
#    done - new bigger concepts first): "then continue".
# ============================================================================
"""The looks concepts fired on together, and the state a concept above them is asked in."""
from __future__ import annotations


def stood_for(names: list, weights: dict) -> bool:
    """Intention: whether one of these concepts is already fed by every other one of them - the group's own bigger
    concept, already there."""
    for above in names:
        if all(weights.get((under, above), 0.0) > 0.0 for under in names if under != above):
            return True
    return False


def together(run, weights: dict) -> list:
    """Intention: [(row, {name: 1.0})] for every look of this cascade that two or more concepts fired on, whose row
    was kept, and that no concept among them already stands for - in the order the looks were made."""
    on: dict = {}
    for name, keys in run.fired_on.items():
        for key in keys:
            on.setdefault(key, []).append(str(name))
    found = []
    for key in sorted(on):
        names = sorted(on[key])
        if len(names) > 1 and key in run.rows and not stood_for(names, weights):
            found.append((run.rows[key], {name: 1.0 for name in names}))
    return found


def state_after(run, names) -> object:
    """Intention: the state of the cycle after every one of these concepts (that fired in this cascade) had fired -
    where a concept they feed is asked; the state of that cycle itself when the cascade went no further; None when
    none of them fired or no state was kept."""
    states = getattr(run, "states", None) or {}
    first = getattr(run, "first_fired", None) or {}
    fired = [first[name] for name in names if name in first]
    if not fired or not states:
        return None
    by = max(fired)
    later = sorted(cycle for cycle in states if cycle > by)
    if later:
        return states[later[0]]
    return states.get(by)
