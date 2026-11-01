# WARP2/projects/behemoth_eye/eye/picture_head/reality_gate.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_head/reality_gate.py
#  Used by   : picture_head/head.py (PictureHead.reality, teach_reality),
#              picture_head/through.py (the gate before anything else),
#              warp2/work/side/true_image_lessons.py (which lessons are real).
#  Uses      : picture_head/firing.py (the picture read whole); the head's
#              book (a concept pair, "real").
#  Description:
#    Reality first. "real" is a concept of the picture head's book: is this a
#    photograph of the real world? It is taught from pictures whose answer is
#    known by where they came from — real: DIV2K, Flickr2K, Urban100, NYU;
#    not real: Blender and Hypersim renders — and nothing else (a source whose
#    answer is not known is not taught from). Read like every concept: above
#    nought it fires; known only when it has been taught and its two halves
#    agree. A picture said not real goes to the head's other half, the not-real
#    head, with its own concepts, errors and functions.
#  User intention (Andrew, 2026-10-28): "The main thing is that we need to sit
#    there and build all of the concepts that we need in order to get reality
#    and reality detection ... it needs to be able to determine whether it's
#    actually looking at something real or whether it's looking at something
#    else, and then shovel it to an alternate version of the head that can
#    handle that with its own concepts, its own errors, and its own
#    functions." BUILD_LOG 878.
# ============================================================================
"""Reality first: is this a photograph of the real world, and which head takes it."""
from __future__ import annotations

# Intention: the concept's name in the head's book, and what it is.
REAL = "real"
DEFINITION = "a photograph of the real world (not a render, a drawing, a screenshot or a made picture)"
# Intention: the sources whose answer is known, by the start of a lesson's frame name.
REAL_SOURCES = ("div2k", "flickr2k", "urban100", "nyu")
NOT_REAL_SOURCES = ("blender", "ai_")  # Hypersim frames are named "ai_<scene> frame <n>"


def source_reality(frame: str):
    """Intention: True for a frame from a real source, False for a render, None when its source does not say."""
    name = str(frame).lower()
    if name.startswith(NOT_REAL_SOURCES):
        return False
    if name.startswith(REAL_SOURCES):
        return True
    return None


class RealityGate:
    """Intention: the "real" concept read and taught, and the answer said known or unknown."""

    def __init__(self, head) -> None:
        """Intention: the head whose book holds the concept (defined there the first time)."""
        self.head = head

    def concept(self):
        """Intention: the book's "real" concept (made the first time)."""
        book = self.head.book
        if REAL not in book.pairs:
            book.define(REAL, DEFINITION, "the picture head (Andrew, 2026-10-28)")
            self.head.changed = True
        return book.pairs[REAL]

    def taught(self) -> bool:
        """Intention: whether the concept has had any lesson (until then it says unknown and sends nothing away)."""
        return REAL in self.head.book.pairs and int(self.head.book.pairs[REAL].pair.normal.batches) > 0

    def read(self, picture, told=None) -> dict:
        """Intention: how much it says real (-1..1), how sure (its halves agreeing), and the answer — "real",
        "not real", or unknown (not taught, or its halves disagree)."""
        from .known import halves, said
        if not self.taught():
            return {"answer": None, "known": False, "why": "never taught"}
        state = self.head.firing.state(picture, told)
        strength = self.head.firing.strength(self.concept(), state)
        _, sure = halves(self.concept().pair, self.head.book.pairs[REAL].seen(state))
        one = said(strength, float(sure[0].min()), True)
        one["answer"] = (REAL if strength > 0.0 else "not real") if one["known"] else None
        one["strength"] = round(float(strength), 4)
        return one

    def teach(self, picture, real: bool, told=None) -> dict:
        """Intention: one picture of known reality taught — measured first, then taught with the concept's recent
        pictures (REPLAY), ROUNDS times, as the head's concepts are (picture_head/firing.py)."""
        import torch

        from .firing import REPLAY, ROUNDS
        concept = self.concept()
        state = self.head.firing.state(picture, told)
        before = self.head.firing.strength(concept, state)
        self.recent = (getattr(self, "recent", []) + [(state[0], bool(real))])[-2 * REPLAY:]
        states, is_it = torch.stack([r[0] for r in self.recent]), [r[1] for r in self.recent]
        for _ in range(ROUNDS):
            concept.learn(states, is_it)
        self.head.changed = True
        return {"real": bool(real), "said": round(float(before), 4), "right": (before > 0.0) == bool(real),
                "steps": int(concept.pair.normal.batches)}
