# WARP3/projects/behemoth_eye/eye/hierarchy/influence.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/hierarchy/influence.py
#  Used by   : eye/hierarchy/hierarchy.py (Hierarchy.trace), warp2/app/pages/
#              eye_tree.py (the trace drawn), eye/tests/test_hierarchy.py.
#  Uses      : eye/dependencies.py (what fired on top of what, summed over
#              every cascade), eye/relations/order.py (which loads first).
#  Description:
#    INFLUENCE OVER TIME, and tracing it back. The tags models put on data
#    are what the pairs fire on top of; over every cascade the Eye keeps how
#    much each pair fired on each thing (dependencies). A thing's influence
#    on a pair is how much more often the pair fires when it is there than
#    the pair fires at all (lift): above 1, it brings the pair on.
#    TRACING BACK: from any name, the things with influence above 1 on it —
#    and that load before it when their order is known — are what it was
#    built from; each of those that is itself a pair is traced back the same
#    way. Every name is visited once, so the trace ends by itself, at the
#    tokens and tags the data came in with. Nothing sets how deep it goes.
#  User intention (Andrew, 2026-09-25): "The models tag the data which
#    creates a load order and from there an influence over time that is the
#    main part to build off of. We trace that back to build the thing or find
#    a better way to build all of that relation."
# ============================================================================
"""How much each thing brings each pair on, and what a name was built from, traced back."""
from __future__ import annotations


def lifts(weights: dict) -> dict:
    """Intention: {pair: {thing: lift}} — how much more the pair fires with the thing there than it fires at all."""
    by_thing: dict = {}
    by_pair: dict = {}
    total = 0.0
    for (present, fired), w in weights.items():
        w = float(w)
        if w <= 0.0:
            continue
        by_thing[present] = by_thing.get(present, 0.0) + w
        by_pair[fired] = by_pair.get(fired, 0.0) + w
        total += w
    out: dict = {}
    for (present, fired), w in weights.items():
        w = float(w)
        if w <= 0.0 or total <= 0.0:
            continue
        lift = (w / by_thing[present]) / (by_pair[fired] / total)
        out.setdefault(fired, {})[present] = lift
    return out


def trace(name: str, weights: dict, order=None) -> dict:
    """What a name was built from: {"name", "lift", "from": [ ...the same, for each thing that brings it on... ]}.

    Intention: only what brings it on (lift above 1) and, where the order
    is known, loads before it. Strongest first. Each name appears once.
    """
    lifted = lifts(weights)
    before = order.of() if order is not None else None
    seen: set = set()

    def loads_first(a: str, b: str) -> bool:
        """Intention: a loads before b, or their order is not known."""
        if order is None or a not in order.index or b not in order.index:
            return True
        return float(before[order.index[a], order.index[b]]) >= 0.0

    def back(n: str, lift: float) -> dict:
        """Intention: one name and what brought it on, traced back."""
        seen.add(n)
        parents = sorted(((t, v) for t, v in lifted.get(n, {}).items()
                          if v > 1.0 and t not in seen and loads_first(t, n)), key=lambda kv: -kv[1])
        for t, _ in parents:
            seen.add(t)
        return {"name": n, "lift": lift, "from": [back(t, v) if t in lifted else {"name": t, "lift": v, "from": []}
                                                  for t, v in parents]}
    return back(str(name), 1.0)
