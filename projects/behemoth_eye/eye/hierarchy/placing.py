# WARP2/projects/behemoth_eye/eye/hierarchy/placing.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/hierarchy/placing.py
#  Used by   : eye/hierarchy/hierarchy.py (after every build), eye/tests/
#              test_hierarchy.py.
#  Uses      : eye/dependencies.py (what each pair fired on top of, and how
#              much); (stdlib) math.
#  Description:
#    EVERY TOKEN AND TAG PUT WHERE IT BELONGS in the hierarchy, from what
#    fired on top of it. A token that pairs of one group fire on, more than
#    that group's share of all firing, belongs in that group; it goes down
#    the tree as long as that holds.
#    HOW SPREAD A TOKEN IS DECIDES HOW HARD IT IS TO GO DOWN — never a list
#    of words. Its spread is how evenly everything fires on it (0: one
#    pair only; 1: all pairs alike). It goes into a side when its share
#    there is more than the side's base share raised to (1 - spread): a token
#    that fires with everything (punctuation, a path piece) needs a share of
#    1 to go down, so it stays at the top where it tells nothing about any
#    group; a token of one thing only goes down wherever it is more than
#    usual. What each token tells a group is its share there and its spread.
#  User intention (Andrew, 2026-09-25): "The activation system should be a
#    good place to mine for almost all of it." And (2026-09-26) "A smaller
#    model should be made for every token ... and every tag and use in that
#    activation system" — every token and tag has its place in the tree.
#    "There is no list of junk words and there must not be one."
# ============================================================================
"""Every token and tag placed in the hierarchy by what fires on it, held back by how spread it is."""
from __future__ import annotations

import math


def spreads(weights: dict) -> tuple:
    """How spread each token is over the pairs that fire on it, and what fires on each: ({token: 0..1}, {token: {pair: w}}).

    Intention: normalised entropy over every pair that fires on anything,
    so "spread" means the same for every token.
    """
    by_token: dict = {}
    for (present, fired), w in weights.items():
        if w > 0.0:
            fires = by_token.setdefault(str(present), {})
            fires[str(fired)] = fires.get(str(fired), 0.0) + float(w)
    firing = {p for fired in by_token.values() for p in fired}
    top = math.log(len(firing)) if len(firing) > 1 else 0.0
    out = {}
    for token, fired in by_token.items():
        total = sum(fired.values())
        h = -sum((w / total) * math.log(w / total) for w in fired.values() if w > 0)
        out[token] = h / top if top > 0 else 0.0
    return out, by_token


def base_of(by_token: dict) -> dict:
    """Intention: how much firing each pair did on anything — what a group's usual share is read from."""
    base: dict = {}
    for fired in by_token.values():
        for p, w in fired.items():
            base[p] = base.get(p, 0.0) + w
    return base


def place(tree, weights: dict) -> dict:
    """Every token put at the deepest group it belongs to: {token: uid}; each group's `tokens` filled with {token: [share, spread]}.

    Intention: a token no group's pairs fire on stays out of the tree (it
    has no place yet, and gets one when something fires on it).
    """
    held = {}
    for node in tree.walk():
        node.tokens = {}
        held[node.uid] = set(node.members)
    spread, by_token = spreads(weights)
    base = base_of(by_token)
    usual_of = {uid: sum(base.get(p, 0.0) for p in members) for uid, members in held.items()}
    placed = {}
    for token, fired in by_token.items():
        node = tree

        def inside(n):
            """Intention: how much of this token's firing is by the pairs of group n."""
            return sum(w for p, w in fired.items() if p in held[n.uid])
        if inside(node) <= 0.0:
            continue
        while node.sides:
            here = inside(node) or 1.0
            node_base = usual_of[node.uid] or 1.0
            best, best_by = None, 0.0
            for side in node.sides:
                share = inside(side) / here
                usual = usual_of[side.uid] / node_base
                bar = usual ** (1.0 - spread[token]) if usual > 0 else 1.0
                if share > bar and share / bar > best_by:
                    best, best_by = side, share / bar
            if best is None:
                break
            node = best
        node.tokens[token] = [inside(node) / sum(fired.values()), spread[token]]
        placed[token] = node.uid
    return placed

def fitted(node) -> list:
    """Intention: the tokens that best name a group — placed at it, most its own first (share, less spread)."""
    return sorted(node.tokens, key=lambda t: -(node.tokens[t][0] * (1.0 - node.tokens[t][1])))
