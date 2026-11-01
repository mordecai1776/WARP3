# WARP2/projects/behemoth_eye/eye/picture_head/firing.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/picture_head/firing.py
#  Used by   : picture_head/head.py, picture_head/through.py.
#  Uses      : eye/errors/picture_reading.py (PictureWide), eye/concepts.py
#              (ConceptPair); numpy, torch.
#  Description:
#    The is / is-not side of a picture-head concept: the picture read whole
#    (with its metadata numbers when it has any), the concept's pair says how
#    much more "is" than "is not" — it fires above nought, its own undecided
#    point, as every concept does — and it is taught: the picture as shown is
#    this concept, the true picture is not. Each lesson is measured first,
#    then taught with the last REPLAY lessons of the kind, ROUNDS times (one
#    picture is one small row; taught once a lesson it took hundreds to
#    learn, as the reading pair did — BUILD_LOG 803).
#  User intention (Andrew, 2026-10-27): "these should act as the picture
#    head" — as concept pairs. BUILD_LOG 816.
# ============================================================================
"""A picture-head concept's is / is-not pair: read the picture, fire above nought, taught shown is it, true is not."""
from __future__ import annotations

import numpy as np
import torch

from ..errors.picture_reading import PictureWide

# Intention: how many recent lessons of a kind are taught together.
REPLAY = 32
# Intention: times they are gone over each lesson.
ROUNDS = 4
# Intention: the longest side a picture is read at — a 2K photo read whole took about 1 s, brought to 512 about 0.03 s,
# and the whole-picture numbers barely change (measured 2026-10-27, BUILD_LOG 805).
READ_LONGEST = 512


class HeadFiring:
    """Intention: how much a head concept fires on a picture, and its is / is-not lesson."""

    def __init__(self) -> None:
        """Intention: each kind's recent lessons (in memory only; a restart starts them again)."""
        self.recent: dict = {}

    @staticmethod
    def state(picture: np.ndarray, metadata=None) -> torch.Tensor:
        """Intention: (1, WIDTH) — the picture read whole (brought to READ_LONGEST when bigger), with its metadata
        numbers when given."""
        picture = np.asarray(picture, dtype=np.float64)
        _, high, wide = picture.shape
        if max(high, wide) > READ_LONGEST:
            from ..errors.lesson_well import to_size
            share = READ_LONGEST / float(max(high, wide))
            picture = to_size(picture, max(1, round(high * share)), max(1, round(wide * share)))
        return PictureWide().of(picture, metadata).reshape(1, -1)

    @staticmethod
    def strength(concept, state: torch.Tensor) -> float:
        """Intention: -1..1 — how much more the concept says "is" than "is not"; above nought it fires."""
        return float(concept.strength(state, aside=False)[0])

    def teach(self, concept, shown: np.ndarray, truth: np.ndarray, learn: bool = True) -> dict:
        """Intention: one lesson — measured first, then the shown picture taught as the concept, the true one as not.
        With `learn` False (BUILD_LOG 907) it is measured only: the concept holds still while another part learns."""
        shown_state, truth_state = self.state(shown), self.state(truth)
        on_shown, on_truth = self.strength(concept, shown_state), self.strength(concept, truth_state)
        if not learn:
            return {"right_shown": on_shown > 0.0, "right_truth": on_truth <= 0.0,
                    "on_shown": round(on_shown, 4), "on_truth": round(on_truth, 4),
                    "steps": int(concept.pair.normal.batches), "learned": False}
        held = (self.recent.get(concept.name, []) + [(shown_state[0], True), (truth_state[0], False)])[-2 * REPLAY:]
        self.recent[concept.name] = held
        states, is_it = torch.stack([h[0] for h in held]), [h[1] for h in held]
        for _ in range(ROUNDS):
            concept.learn(states, is_it)
        return {"right_shown": on_shown > 0.0, "right_truth": on_truth <= 0.0,
                "on_shown": round(on_shown, 4), "on_truth": round(on_truth, 4),
                "steps": int(concept.pair.normal.batches)}
