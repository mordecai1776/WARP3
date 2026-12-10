# WARP3/projects/behemoth_eye/eye/growth/gaps.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/growth/gaps.py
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
    # what they answer than two real concepts ever are (growth/close.py), plus
    # four-way measured synonyms (same_concept.py), guarded against broader/
    # narrower asymmetry, and homonym splits (same name covering two concepts).
    from .close import close_gaps
    from .same_concept import homonym_splits, relation_readings, synonym_merges
    fw_gram, fw_read = relation_readings(eye)
    gaps += close_gaps(eye, gram=fw_gram, read=fw_read)
    busy = {n for g in gaps if g.get("names") for n in g["names"]}
    gaps += synonym_merges(eye, busy=busy, gram=fw_gram, read=fw_read)
    busy = {n for g in gaps if g.get("names") for n in g["names"]}
    gaps += fold_gaps(eye, busy)
    busy = {n for g in gaps if g.get("names") for n in g["names"]}
    gaps += homonym_splits(eye, busy=busy)
    # User intention (Andrew, 2026-09-27 & 2026-12-09):
    # "also make sure all eye networks are always trying to murge into one. but always keep networks for each concept"
    # "The synthetic pairs should have a system to merge them into concept pairs and if there are none there it just
    # means they have not been found yet"
    # Unnamed found pairs actively unify toward real concepts (when concepts exist);
    # synthetic pairs with no concept present yet stay unmerged unless measured alike above.
    merged_sources = {g["names"][0] for g in gaps if g.get("names")}
    all_names = list(eye.concepts.pairs.keys())
    has_concepts = any(p.kind == "concept" for p in eye.concepts.pairs.values())
    unnamed_found = [
        name for name, pair in eye.concepts.pairs.items()
        if pair.kind in FOUND_KINDS and name not in merged_sources and not named(name)
        and (pair.kind != "synthetic" or has_concepts)
    ]
    # Named found pairs that always fired together with another pair (sparse scan over eye.together).
    if eye.together:
        name_to_pair = eye.concepts.pairs
        for (a, b), count in eye.together.items():
            if count <= 1 or a not in name_to_pair or b not in name_to_pair:
                continue
            for src, tgt in ((a, b), (b, a)):
                if (name_to_pair[src].kind in FOUND_KINDS and src not in merged_sources
                        and named(src) and always_together(eye, src, tgt)):
                    if name_to_pair[tgt].kind == "concept" or not has_concepts:
                        gaps.append({
                            "kind": "merge",
                            "names": [src, tgt],
                            "why": f"always fired together ({count} looks) with ({tgt})",
                        })
                        merged_sources.add(src)
                        break

    # Vectorized target selection for unnamed found pairs (avoids O(N^2) Python loop).
    if unnamed_found and len(all_names) > 1:
        import torch
        gram, relation = None, None
        try:
            from ..relations.mixes import between_each
            gram = eye.concept_relations.own if eye.concept_relations.own.names else eye.concept_relations.train
            relation = between_each(gram)
        except Exception:  # fault: ok - relation bonus is optional; pairs still rank on kind and co-firing
            gram, relation = None, None

        idx_of = {n: i for i, n in enumerate(all_names)}
        base_concept = torch.tensor(
            [10.0 if eye.concepts.pairs[n].kind == "concept" else 0.0 for n in all_names],
            dtype=torch.float64,
        )
        # Pre-index sparse co-firing counts per pair.
        together_by: dict = {}
        for (a, b), count in eye.together.items():
            if a in idx_of and b in idx_of:
                together_by.setdefault(a, []).append((idx_of[b], float(count)))
                together_by.setdefault(b, []).append((idx_of[a], float(count)))
        gram_col = [gram.index[n] if (gram is not None and n in gram.index) else -1 for n in all_names]
        valid_cols = [i for i, gi in enumerate(gram_col) if gi >= 0]
        valid_gidx = [gram_col[i] for i in valid_cols]

        for name in unnamed_found:
            if name in merged_sources:
                continue
            scores = base_concept.clone()
            for j, cval in together_by.get(name, ()):
                scores[j] += cval
            if relation is not None and gram is not None and name in gram.index and valid_cols:
                row = relation[gram.index[name], valid_gidx].detach().cpu().double() * 5.0
                scores[valid_cols] += row
            scores[idx_of[name]] = -float("inf")
            best_j = int(torch.argmax(scores).item())
            if float(scores[best_j]) > -float("inf"):
                best_target = all_names[best_j]
                gaps.append({
                    "kind": "merge",
                    "names": [name, best_target],
                    "why": f"active network unification: striving to merge into unified network ({best_target})",
                })
                merged_sources.add(name)

    # Invariant: "always keep networks for each concept"
    # Intention (2026-10-09, fix 4.1, check C1; updated 2026-12-09 for Andrew's
    # synthetic-merge & same-concept rule): a named pair is never merged or
    # retired away on a guess. It MAY merge when there is measured evidence:
    #   * `fold` (same token written two ways, e.g. "Data"/"data");
    #   * `close` (measured closer than real concepts or standing four-way
    #     synonym with no broader/narrower asymmetry);
    #   * `same_concept` (two real concepts linked non-destructively);
    #   * `split_homonym` (one name covering two distinct clusters);
    #   * `merge` with `always_together` (100% co-firing over >1 looks).
    measured_kinds = ("fold", "close", "same_concept", "split_homonym")
    return [g for g in gaps if g.get("kind") in measured_kinds or not (g.get("names") and named(g["names"][0]) and not (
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
            """Intention: order a fold group so the pair kept is a concept, the most fired, the group's own word, then the oldest."""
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
