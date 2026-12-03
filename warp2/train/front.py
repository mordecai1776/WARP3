# WARP3/warp2/train/front.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/front.py
#  Used by   : warp2/train/worst_first.py; warp2/work/side/turns.py;
#              warp2/work/side/true_image_choice.py;
#              warp2/train/tests/test_worst_first.py.
#  Uses      : warp2/train/closeness.py (RINGS — the order of the training
#              steps, front first); (stdlib) nothing else.
#  Description:
#    THE FRONT. One order of things to learn, the most basic first. A thing's
#    weight is how near the front it is: (N - position) / N, so the first
#    thing weighs 1 and the last weighs 1/N. Nothing here is a set number —
#    every weight comes from the order's own length. A name not in the
#    order is not a thing to learn here and weighs 0.
#    The training steps' front is the rings of closeness.py read out flat
#    (the true image first, then what feeds it, then the rest of the Eye,
#    then the models and the graph, then code, logic, maths and games). The
#    true-image well's front is its kinds in the order light travels
#    (eye/errors/lesson_well.py KINDS); it builds its own Front from them.
#  User intention (Andrew, 2026-10-29): "set up the trainer to train the most
#    basic concepts first. The most basic concepts in the front of the header.
#    That way it learns the most basic concepts and folds out from there, and
#    actually is able to do the more complex concepts when it gets to it."
# ============================================================================
"""The front: one order of things to learn, the most basic first."""
from __future__ import annotations


class Front:
    """One order of names, the most basic first, and each name's weight from its place in it."""

    def __init__(self, order) -> None:
        """Intention: keep the order once, without repeats, as given."""
        seen, kept = set(), []
        for name in order:
            if str(name) not in seen:
                seen.add(str(name))
                kept.append(str(name))
        self.order = tuple(kept)
        self._at = {name: i for i, name in enumerate(self.order)}

    def position(self, name: str) -> int | None:
        """Intention: where a name stands, 0 the front; None when it is not in the order."""
        return self._at.get(str(name))

    def weight(self, name: str) -> float:
        """Intention: (N - position) / N — the front weighs 1, the last 1/N, a name not here 0."""
        at = self.position(name)
        if at is None or not self.order:
            return 0.0
        return (len(self.order) - at) / len(self.order)

    def __contains__(self, name) -> bool:
        """Intention: whether a name has a place on this front."""
        return str(name) in self._at

    def __len__(self) -> int:
        """Intention: how many places the front has."""
        return len(self.order)


def training_front() -> Front:
    """Intention: the training steps' front — closeness.py's rings read out flat, the first ring first."""
    from warp2.train.closeness import RINGS
    return Front(verb for ring in RINGS for verb in ring)
