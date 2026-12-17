# WARP3/projects/behemoth_eye/eye/concept_blocks.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/concept_blocks.py
#  Used by   : eye/warp_pictures.py (EyePictures.block_lesson — a picture
#              round's block part), eye/eye.py (Eye.block_set — a set the
#              tensegrity map ran out of time on).
#  Uses      : eye/concepts.py (ConceptPair: strength, learn_block), eye/eye.py
#              (Eye.lesson); torch.
#  Description:
#    A weighted training block for one concept: every piece in the block
#    (what it is and what it is not), each weighted by how wrong the concept
#    is on it now, the two sides weighing the same in all, taught together in
#    one step — and again while the block's mean mistake still falls. No
#    count of steps is set: it stops the first step that does not lower the
#    mistake. It says how much of the block is right (mistake under a half)
#    before and after.
#  User intention (Andrew, 2026-10-03): "It should be training in weighted
#    blocks already"; "is there anything we can do to improve the block
#    system"; "Then lets get it all in". Measured (build log 250): on held-out
#    pictures the fitted block lifted the mean over 8 subjects from 0.49-0.55
#    to 0.52-0.64, cat 0.63-0.75, at a few seconds a block — where the
#    tensegrity map took 70-1014 s a round and did no better.
# ============================================================================
"""A concept taught a weighted block of pieces at once, until it stops improving."""
from __future__ import annotations

import torch


def mistakes(pair, block: list) -> list:
    """Intention: how wrong the concept is on each piece now, 0..1 ("is" below 1, "not" above -1)."""
    out = []
    for read, is_it in block:
        # Intention (2026-10-04): a measure, not a look — nothing set aside for self-training.
        got = float(pair.strength(read["inputs"], aside=False).mean())
        out.append(max(0.0, min(1.0, (1.0 - got) / 2.0 if is_it else (1.0 + got) / 2.0)))
    return out


def weighted(block: list, wrong: list) -> tuple:
    """The block's rows, their is/is-not, and each row's weight: its piece's mistake, the two sides scaled to weigh the same.

    Intention: a side with no mistake left gives no weight; the other side
    is not scaled by a side that is empty.
    """
    pos = sum(w for w, (_, is_it) in zip(wrong, block) if is_it)
    neg = sum(w for w, (_, is_it) in zip(wrong, block) if not is_it)
    total = pos + neg
    rows, labels, weights = [], [], []
    for w, (read, is_it) in zip(wrong, block):
        side = pos if is_it else neg
        share = w * total / (2.0 * side) if side > 0 else 0.0
        rows.append(read["inputs"])
        labels += [bool(is_it)] * int(read["looks"])
        weights += [share] * int(read["looks"])
    return torch.cat(rows), labels, weights


def fitted_block(eye, name: str, block: list) -> dict:
    """The named concept taught `block` — [(Eye.lesson reading, is it)] — until its mean mistake stops falling.

    Intention: each step is measured before the next is taken; the step
    that does not lower the mean mistake is the last. What the pair was
    before that step is kept as it learned (the pair keeps every step, as
    the one-at-a-time lessons do).
    """
    pair = eye.concepts.pairs[name]
    if not block or not any(is_it for _, is_it in block) or all(is_it for _, is_it in block):
        return {"concept": name, "steps": 0, "why": "a block needs both what it is and what it is not",
                "right_before": 0.0, "right_after": 0.0, "mistakes": [0.0] * len(block)}
    # Intention (2026-10-04, review): the shared picture scale is moved by the
    # block once, before it is measured, and then held while the block is
    # fitted — so every step's mistake is read through the same scale, and the
    # other concepts' inputs are not pulled toward this round's pictures again
    # and again.
    # Intention (Andrew, muse-463; BUILD_LOG 589): a labeled pair with a
    # subnetwork trains with that subnetwork held still — its pairs frozen, and
    # the shared scale they all read through not moved by this block.
    from .subnetwork_hold import SubnetworkHold
    hold = SubnetworkHold(eye, name)
    if pair.scale is not None and not hold.holds_any():
        pair.scale.learn(torch.cat([read["inputs"].reshape(-1, read["inputs"].shape[-1]) for read, _ in block]))
    with hold:
        return _fitted(pair, name, block, clock=getattr(eye, "clock", None))


def _fitted(pair, name: str, block: list, clock=None) -> dict:
    """Intention: the stepping itself — each step measured; a step that does not lower the mean mistake is the last
    only once the concept has nothing left to get right, or once as many such steps have been taken in a row as the
    block has rows.

    Intention (BUILD_LOG 3021; Andrew's mastery-first directive, "repeat until mastered"): ONE FLAT STEP USED TO END
    THE FIT. Measured 2026-12-16 on the study's solids through the real lesson path: fits ran 1, 2 and 61 steps and
    the concept came out right on NONE of the rows it had just been fitted on, every time, in every look - while the
    very same pair, stepped by hand on the very same kind of rows, was right on 3 of 12 at step 50 and on 12 of 12 by
    step 200 (BUILD_LOG 3018). The mistake does not fall step after step; it wobbles, and the first wobble ended the
    lesson long before anything was learned. So a flat step is now only the last when there is nothing left to learn
    here, or when the block has been flat for as many steps in a row as it has rows - the block's own size is the
    patience, so no number is set. The turn's end still ends it, as before, and a block whose weights have gone to
    nothing still ends.

    Intention (BUILD_LOG 3038): AND IT STOPS THE MOMENT IT IS WORSE THAN IT STARTED. Measured 2026-12-17 on sound
    lessons: a fit ran 32 steps and came out with 0.5228 of its rows right where it began with 0.7046 - the patience
    let it wander away, and the pair keeps every step it takes. A fit that has gone past where it began is not
    learning this block, so it ends there: one step's worth of harm instead of thirty.
    """
    wrong = mistakes(pair, block)
    before = last = sum(wrong) / len(wrong)
    right_before = sum(w < 0.5 for w in wrong) / len(wrong)
    steps, flat, why = 0, 0, ""
    while True:
        inputs, labels, weights = weighted(block, wrong)
        if sum(weights) <= 0.0:
            why = "nothing left to weigh"
            break
        pair.learn_block(inputs, labels, weights, scale=False)
        steps += 1
        wrong = mistakes(pair, block)
        now = sum(wrong) / len(wrong)
        # Intention: a step that lowered the mistake clears the patience - the fit is moving again.
        flat = flat + 1 if now >= last else 0
        last = now
        if all(w < 0.5 for w in wrong):
            why = "every row right"
            break
        if now > before:
            why = "it went worse than it started"
            break
        if flat >= len(block):
            why = "flat for as many steps as the block has rows"
            break
        # Intention (2026-11-01, measured on the 20:39 turn: out-of-time blocks ran 1-17 s past their part's end): the
        # stepping stops at the turn's end once a step is taken, keeping it (eye/turn_clock.py).
        from .turn_clock import over
        if over(clock):
            why = "the turn ended"
            break
    return {"concept": name, "steps": steps, "pieces": len(block), "before": round(before, 4), "after": round(last, 4),
            "right_before": round(right_before, 4), "right_after": round(sum(w < 0.5 for w in wrong) / len(wrong), 4),
            "why": why, "mistakes": [round(w, 4) for w in wrong]}
