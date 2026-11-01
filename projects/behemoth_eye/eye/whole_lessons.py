# WARP2/projects/behemoth_eye/eye/whole_lessons.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/whole_lessons.py
#  Used by   : eye/warp_pictures.py (train_example: every picture taught to
#              its subject is taught as all it is not, too).
#  Uses      : eye/eye.py (Eye.lesson, Eye.teach), eye/concepts.py
#              (ConceptPair.strength), eye/random_pictures.py (three random
#              pictures made from the picture).
#  Description:
#    A picture's whole lesson, weighed by how wrong the Eye is on each part:
#      * the picture, as its subject;
#      * three random pictures made from it (a void, a smooth random field and
#        a near miss), as not it — new ones every lesson;
#      * the picture, as not each other subject the Eye draws whose concept
#        claims it now (fires on it).
#    Each part's rate is the lesson's weight times its mistake: how far the
#    concept's strength on that piece is from what it should be, 0..1. A
#    piece the concept already answers right teaches it little; one it gets
#    wrong teaches it fully. Nothing is a set amount.
#  User intention (Andrew, 2026-10-03): "It should use everything for
#    training"; "We should add randomly generated images to the training as
#    well"; "we need to weight the negative and random in the training block
#    as well". Measured (build log 243).
# ============================================================================
"""A picture taught as its subject and as everything it is not, weighed by mistake."""
from __future__ import annotations

import numpy as np

from .random_pictures import random_pieces


def mistake(eye, name: str, ready: dict, is_it: bool) -> float:
    """How wrong the concept is on a piece now, 0..1.

    Intention: its strength is -1..1 ("is" over "is not"); for a piece that
    is it, the mistake is how far below 1 it is, halved; for one that is not,
    how far above -1.
    """
    # Intention (2026-10-04): a measure, not a look — nothing set aside for self-training.
    got = float(eye.concepts.pairs[name].strength(ready["inputs"], aside=False).mean())
    wrong = (1.0 - got) / 2.0 if is_it else (1.0 + got) / 2.0
    return max(0.0, min(1.0, wrong))


def taught_by_mistake(eye, name: str, taken, is_it: bool, weight: float, ready: dict | None = None) -> float:
    """One piece taught to one concept at its weight times its mistake; the rate it was taught at."""
    ready = ready if ready is not None else eye.lesson(taken)
    rate = max(0.0, float(weight)) * mistake(eye, name, ready, is_it)
    if rate > 0.0:
        eye.teach(name, taken, bool(is_it), rate=rate, ready=ready)
    return rate


def whole_lesson(eye, subject: str, taken, weight: float, others: list) -> dict:
    """The picture as its subject, three random pictures as not it, and the picture as not each of `others`; each part's rate.

    Intention: the picture is read once and that reading serves its own
    lesson and every "not" lesson on it; each random picture is read once.
    The measured arm (build log 243) — the same three kinds, each part
    weighed by its mistake.
    """
    ready = eye.lesson(taken)
    said = {"subject": taught_by_mistake(eye, subject, taken, True, weight, ready), "random": [], "not": {}}
    pieces = random_pieces(eye, taken)
    valid = [p for p in pieces if not np.array_equal(p.data, taken.data)]
    r_weight = weight / max(1, len(valid))
    for piece in valid:
        said["random"].append(taught_by_mistake(eye, subject, piece, False, r_weight))
    # Intention (measured 2026-10-03: a lesson to every one of ninety other
    # subjects took 40-50 s a picture): the picture is taught as "not" to each
    # other subject whose concept claims it now — fires on it, strength above
    # the Eye's own fire point — which are the lessons its mistake weighs
    # most; one that already says "not" is left as it is.
    fire = float(eye.settings.get("fire_point", 0.0))
    for other in others:
        if other != subject and other in eye.concepts.pairs:
            if float(eye.concepts.pairs[other].strength(ready["inputs"], aside=False).mean()) > fire:
                said["not"][other] = taught_by_mistake(eye, other, taken, False, weight, ready)
    return said
