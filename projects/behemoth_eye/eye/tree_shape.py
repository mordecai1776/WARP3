# WARP3/projects/behemoth_eye/eye/tree_shape.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tree_shape.py
#  Used by   : eye/warp_eye.py (WarpEye.save writes it beside the Eye as trees.json),
#              warp2/make/training_needs.py (reads trees.json - thin trees are a need);
#              eye/tests/test_a_concept_learns_with_its_chain_held_and_free_in_equal_measure.py.
#  Uses      : eye/tree_bottom.py (is_bottom - a label a lesson gave is counted above the tokens, BUILD_LOG 2938).
#  Description:
#    HOW MUCH OF WHAT THE EYE KNOWS FUNNELS INTO SOMETHING BIGGER (a link into a token's own pair is not a
#    funnel and is not counted, BUILD_LOG 2929). Counted over every concept: how many feed a
#    concept above them (the tree's links, eye/dependencies.py, and the named parts, eye/prerequisites.py), how
#    many are above a token (not a token's own pair), and how many of those have anything feeding them. `thin`
#    is the share of all concepts that feed nothing: 1 when nothing has grown above the tokens, falling as
#    trees form (the few at the top always feed nothing). It is what the warp's chooser reads as the Eye's need
#    to grow its trees.
#  User intention (Andrew, 2026-12-13 13:51): "they should form trees that funnel into bigger concepts."
#    (18:36, to making thin trees part of what counts as worst when lessons are chosen): "do so".
# ============================================================================
"""The shape of the Eye's trees: how much funnels into something bigger."""
from __future__ import annotations

from .tree_bottom import is_bottom


def tree_shape(eye) -> dict:
    """Intention: the counts and `thin` (0..1) for this Eye as it is now; an Eye with no concepts is not thin."""
    pairs = eye.concepts.pairs
    # Intention (BUILD_LOG 2929): only a link into a concept ABOVE the tokens is a funnel. Read live 2026-12-14:
    # counted with links into tokens' own pairs (lines that crossed where a token's pair fired), 13,334 of 14,722
    # concepts "fed" something and the trees read as full with 116 concepts above the tokens.
    links = [(under, above) for (under, above), weight in eye.concept_dependencies.weights.items()
             if weight > 0.0 and under in pairs and above in pairs and not is_bottom(pairs[above])]
    feeding = {under for under, _ in links}
    fed = {above for _, above in links}
    book = getattr(eye, "prerequisites", None)
    for whole, parts in (book.links.items() if book is not None else ()):
        if whole in pairs:
            live = [part for part in parts if part in pairs]
            feeding.update(live)
            if live:
                fed.add(whole)
    above = [name for name, pair in pairs.items() if not is_bottom(pair)]
    total = len(pairs)
    shape = {"concepts": total, "feed_something": len(feeding), "above_tokens": len(above),
             "above_tokens_fed": sum(1 for name in above if name in fed),
             "thin": (total - len(feeding)) / total if total else 0.0}
    # Intention (BUILD_LOG 2929): beside the shape, what the trees did and where exploring and the chain lessons
    # stand - so one small file beside the Eye says how the live Eye is doing without opening it.
    tally, trials, turns = (getattr(eye, name, None) for name in ("tree_tally", "tree_trials", "chain_turns"))
    if tally is not None:
        shape["did"] = tally.kept()
    if trials is not None:
        shape["trials"] = {"open": len(trials.links), "proven": trials.proven, "dropped": trials.dropped,
                           "pays": round(trials.pay(), 4), "quiet_reads": trials.all[0], "quiet_fired": trials.all[1]}
    if turns is not None:
        shape["chain_lessons"] = {"concepts": len(turns.turns), "held": sum(t[0] for t in turns.turns.values()),
                                  "free": sum(t[1] for t in turns.turns.values())}
    return shape
