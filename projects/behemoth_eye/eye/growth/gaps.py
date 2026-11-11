# WARP2/projects/behemoth_eye/eye/growth/gaps.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/growth/gaps.py
#  Used by   : eye/eye.py (Eye.grow), growth/__init__.py.
#  Uses      : the Eye's records; growth/close.py (close_gaps);
#              relations/mixes.py (between_each, read once per search).
#  Description:
#    Where growth is needed, read from what the Eye has recorded about its
#    own pairs:
#      * retire — a hidden or synthetic pair that has been activated at least
#        as often as pairs are on average, and has never once fired. (A
#        concept a person defined is never retired this way; the rules say
#        only by measured replacement.)
#      * merge  — two pairs where every time the rarer one fired, the other
#        fired on the same look too, seen more than once. The hidden or
#        synthetic one merges into the other.
#    A pair with a name given from outside goes only into a pair it has
#    always fired together with (fix 4.1, 2026-10-09).
#      * close  — two models surely closer in what they answer than the
#        closest two real concepts are (growth/close.py): one concept held
#        twice, merged in what they do.
#      * fold   — two pairs whose names are one token written differently
#        ("Data"/"data", eye/token_fold.py): one concept held twice. The one
#        that goes merges into the one kept and its name becomes a second
#        token for it (an alias). A named pair may go this way (it is the
#        same name), but a person's concept never goes.
#    Hidden, synthetic and count-pattern pairs are found as the Eye sees
#    (eye.py); meta proposals come from growth/meta.py.
#    Hidden pairs that have not earned their place are retired at a known
#    point of certainty (`_unproven`): their firing rate's high bound below
#    the usual firing rate.
#  User intention (the Eye's knowledge): creation cycle step one — "see a
#    gap". Andrew (2026-09-20): "You have to make a choice at a known point
#    of certainty."
# ============================================================================
"""Finding where the Eye should grow or shrink."""
from __future__ import annotations

import re

FOUND_KINDS = ("hidden", "synthetic")


def find_gaps(eye) -> list:
    """Intention: every retire and merge the Eye's records call for, as {kind, names, why}."""
    gaps = []
    live = {n: eye.stats.get(n, {"activated": 0, "fired": 0}) for n in eye.concepts.pairs}
    activated = [s["activated"] for s in live.values() if s["activated"] > 0]
    if activated:
        usual = sum(activated) / len(activated)
        for name, s in live.items():
            if (eye.concepts.pairs[name].kind in FOUND_KINDS and s["fired"] == 0
                    and s["activated"] >= usual and s["activated"] > 1):
                gaps.append({"kind": "retire", "names": [name],
                             "why": f"activated {s['activated']} times, never fired"})
    gaps += _unproven(eye, live)
    # Intention: AND MODELS THAT ARE ONE CONCEPT HELD TWICE — surely closer in
    # what they answer than two real concepts ever are (growth/close.py).
    from .close import close_gaps
    gaps += close_gaps(eye)
    gaps += fold_gaps(eye, {n for g in gaps if g.get("names") for n in g["names"]})
    # User intention (Andrew, 2026-09-27):
    # "also make sure all eye networks are always trying to murge into one. but always keep networks for each concept"
    # All found/hidden/synthetic networks continuously seek to merge into one (preferring concept
    # networks or aligned hidden networks), while strictly preserving dedicated networks for every concept.
    merged_sources = {g["names"][0] for g in gaps if g.get("names")}
    # Intention (2026-11-06, Claude): the relation sums are read once for the
    # whole search, not once for every two pairs (relations/mixes.py
    # between_each); nothing changes them while the gaps are read. Read only
    # when there is a found pair to place.
    gram, relation = None, None
    if any(p.kind in FOUND_KINDS for p in eye.concepts.pairs.values()):
        try:
            from ..relations.mixes import between_each
            gram = eye.concept_relations.own if eye.concept_relations.own.names else eye.concept_relations.train
            relation = between_each(gram)
        except Exception:  # Intention: the relation reading is an extra on each pair's score; without it the pairs still rank on kind and how often the two fire together.
            gram, relation = None, None
    for name, pair in eye.concepts.pairs.items():
        if pair.kind in FOUND_KINDS and name not in merged_sources:
            best_target = None
            best_score = -float("inf")
            for other_name, other_pair in eye.concepts.pairs.items():
                if other_name == name:
                    continue
                score = 0.0
                if other_pair.kind == "concept":
                    score += 10.0  # Strongly favor merging towards a real concept network
                pair_key = (name, other_name) if (name, other_name) in eye.together else (other_name, name)
                score += float(eye.together.get(pair_key, 0))
                if relation is not None and name in gram.index and other_name in gram.index:
                    score += float(relation[gram.index[name], gram.index[other_name]]) * 5.0
                if score > best_score:
                    best_score = score
                    best_target = other_name

            if best_target is not None and (not named(name) or always_together(eye, name, best_target)):
                gaps.append({
                    "kind": "merge",
                    "names": [name, best_target],
                    "why": f"active network unification: striving to merge into unified network ({best_target})",
                })
                merged_sources.add(name)

    # Invariant: "always keep networks for each concept"
    # Intention (2026-10-09, fix 4.1, check C1): a pair with a name is never
    # the one that goes on a guess. A subject learned from one confirmed
    # picture ("cat") is made as a synthetic pair, and the every-round pull
    # to unify merged it into "dark" in the same turn, with no evidence at
    # all; teaching "cat" then trained "dark". Pairs with no name yet
    # ("synthetic 3", "hidden 2") merge as before; a named one goes only into
    # a pair it has always fired together with (a synonym, "kitty" -> "cat"),
    # and is never retired or closed away.
    # Intention (Andrew, 2026-11-01): a fold is not a guess — the two names
    # are one token written differently — so it is the one way a named pair
    # goes into another without having always fired with it.
    return [g for g in gaps if g.get("kind") == "fold" or not (g.get("names") and named(g["names"][0]) and not (
        g.get("kind") == "merge" and len(g["names"]) > 1 and always_together(eye, *g["names"][:2])))]


def fold_gaps(eye, busy: set = frozenset()) -> list:
    """Every pair whose name is another pair's written differently, as {kind: fold, names: [goes, kept], why}.

    Intention (Andrew, 2026-11-01): "a system to fold capital letter
    duplicates and things like that as 2 different tokens for the same
    concept"; "it is probably meant to happen through concept pair merging".
    The kept one is a person's concept; else the one that fired more; else
    the spelling equal to the fold key ("data" over "Data"); else the older
    (growth/close.py which_way, with the spelling before age). A person's
    concept never goes (growth/retire.py): two concepts written alike are
    left for a person. Numbered names ("synthetic 3") are not words and are
    never folded.
    """
    from ..token_fold import fold, groups
    pairs = eye.concepts.pairs
    words = [n for n in pairs if named(n)]
    out = []
    for key, names in groups(words).items():
        def rank(n, key=key):
            p = pairs[n]
            return (p.kind == "concept", eye.stats.get(n, {}).get("fired", 0), n == key, -int(getattr(p, "born", 0)))
        names = sorted(names, key=rank, reverse=True)
        kept = names[0]
        for goes in names[1:]:
            if pairs[goes].kind == "concept" or goes in busy or kept in busy:
                continue
            out.append({"kind": "fold", "names": [goes, kept],
                        "why": f"'{goes}' and '{kept}' are one token written two ways ('{key}')"})
    return out


# Intention: the merge rule this file was written with — every time the rarer
# one fired the other fired on the same look too, seen more than once.
def always_together(eye, a: str, b: str) -> bool:
    """Whether a and b have fired together every time the rarer of them fired, more than once."""
    together = eye.together.get((a, b), eye.together.get((b, a), 0))
    fired = min(eye.stats.get(a, {}).get("fired", 0), eye.stats.get(b, {}).get("fired", 0))
    return fired > 1 and together >= fired


# Intention: the names growth gives pairs it made itself; any other name was
# given from outside — a subject, a tag, a person's word — and is a concept.
_UNNAMED = re.compile(r"(synthetic|hidden) \d+")


def named(name: str) -> bool:
    """Whether the pair has a name given from outside, so it is never merged or retired away."""
    return not _UNNAMED.fullmatch(str(name))


def _unproven(eye, live: dict) -> list:
    """Hidden pairs that have not earned their place, at a known point of certainty.

    Intention: a hidden pair's firing rate is how often it fired over the
    pieces the Eye has seen since it was made. It is retired (through the
    creation cycle, so it stays if the Eye does worse without it) when even
    the high bound of that rate — one standard error above it, the
    standard error taken with one firing and one miss added so that a pair
    that never fired is not judged on nothing — is below the usual firing
    rate of every pair seen since it was made. Below two pieces nothing is
    known, and nothing is retired.
    """
    import math
    rates = {}
    for name, stats in live.items():
        seen = eye.pieces - eye.concepts.pairs[name].born
        if seen >= 1:
            rates[name] = (stats["fired"] / seen, seen, stats["fired"])
    if not rates:
        return []
    usual = sum(r for r, _, _ in rates.values()) / len(rates)
    out = []
    for name, (rate, seen, fired) in rates.items():
        if eye.concepts.pairs[name].kind != "hidden" or seen < 2:
            continue
        smooth = (fired + 1.0) / (seen + 2.0)
        high = rate + math.sqrt(smooth * (1.0 - smooth) / seen)
        if high < usual:
            out.append({"kind": "retire", "names": [name],
                        "why": f"fired {fired} times in {seen} pieces; at most {high:.3f} against the usual {usual:.3f}"})
    return out
