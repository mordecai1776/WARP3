# WARP2/projects/behemoth_eye/eye/count_finder.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/count_finder.py
#  Used by   : eye/eye.py.
#  Uses      : torch.
#  Description:
#    Hidden concepts from patterns in the tags, not from looks alone. When
#    the Eye looks at a thing's smaller parts, it counts how many parts each
#    concept fired on. The shape of those counts — "three of one thing",
#    "two of one and one of another" — is the same whatever the parts are.
#    That is where numbers and arrangements come from. A count shape that
#    comes back in more than one piece of data, and that no hidden concept
#    holds yet, becomes one: taught the looks that had it as what it is, and
#    the looks with other shapes as what it is not. Because hidden concepts
#    are concepts too, count shapes of hidden concepts give hidden concepts
#    of hidden concepts — levels of hidden.
#    A shape seen in only one piece is let go by the next piece but one, so
#    nothing old crowds what is new.
#  User intention (Andrew, 2026-09-19):
#    "A number is a concept it learns concepts and should have a entire
#    detailed system to derive out hidden concepts from the data".
# ============================================================================
"""Hidden concepts from recurring count patterns in the tags."""
from __future__ import annotations

import torch


def signature(counts: dict) -> tuple:
    """Intention: the shape of the counts, whatever the concepts were — largest first."""
    return tuple(sorted((int(n) for n in counts.values() if n > 0), reverse=True))


class CountFinder:
    """The count shapes being watched, and those already made into hidden concepts."""

    def __init__(self) -> None:
        """Intention: nothing watched and nothing made yet."""
        self.watching: dict = {}
        self.made: set = set()
        self.pieces_seen: list = []

    def offer(self, piece: str, parents: list) -> list:
        """Every count shape now ready to be a hidden concept, with what to teach it.

        Intention: returns (shape, pieces, inputs that had it, inputs that
        did not). A look whose parts nothing fired on has no shape.
        """
        piece = str(piece)
        self.pieces_seen = (self.pieces_seen + [piece])[-2:]
        here: dict = {}
        for parent in parents:
            shape = signature(parent["counts"])
            # Intention (2026-10-31): a parent whose input the cascade had no room to keep (concept_cycle.kept_rows)
            # is counted there but cannot be taught on, so it is passed by here.
            if shape and parent.get("input") is not None:
                here.setdefault(shape, []).append(parent["input"])
        for shape, inputs in here.items():
            if shape in self.made:
                continue
            self.watching.setdefault(shape, {})[piece] = inputs
        for shape in list(self.watching):
            kept = {p: v for p, v in self.watching[shape].items() if p in self.pieces_seen}
            if kept:
                self.watching[shape] = kept
            else:
                del self.watching[shape]
        ready = []
        for shape, by_piece in list(self.watching.items()):
            if len(by_piece) < 2:
                continue
            positives = [x for rows in by_piece.values() for x in rows]
            negatives = [parent["input"] for parent in parents
                         if signature(parent["counts"]) != shape and parent.get("input") is not None]
            ready.append((shape, sorted(by_piece),
                          torch.stack([p.to(positives[0].device) for p in positives]),
                          torch.stack([n.to(positives[0].device) for n in negatives]) if negatives else None))
            self.made.add(shape)
            del self.watching[shape]
        return ready
