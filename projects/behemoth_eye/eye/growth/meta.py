# WARP3/projects/behemoth_eye/eye/growth/meta.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/growth/meta.py
#  Used by   : eye/eye.py (Eye.grow), eye/keeping.py, growth/__init__.py.
#  Uses      : pairs/pop_pair.py, pairs/fronts.py, eye/space.py,
#              growth/measure.py; torch; (stdlib) math.
#  Description:
#    Meta pairs: one pair (two pop networks, like everything else) for each
#    of the Eye's changeable settings. Each reads a summary of how the Eye is
#    doing and proposes lower, keep or raise. A proposal is moved by the
#    pair's own confidence (how far "lower" or "raise" leads "keep"), so the
#    step is smooth and set by the evidence, and is tried through the
#    creation cycle. The pair then learns from the result: the direction,
#    when the change was kept; "keep", when it was undone.
#    The settings: `fire_point` (where a concept pair fires, -1..1, starts at
#    its own undecided point 0) and `activation_point` (how many even shares
#    of the layer a pair needs to be activated, above 0, starts at 1).
#  User intention (the Eye's knowledge, families table): Meta — "a mutable
#    parameter, route or layout needs an evidence-driven controller".
# ============================================================================
"""Meta pairs: evidence-driven controllers of the Eye's settings."""
from __future__ import annotations

import math

import torch

from ...pairs.fronts import VECTOR
from ...pairs.pop_pair import PopPair
from ..space import SPACE_WIDTH, names_vector
from .measure import score

DIRECTIONS = ["lower", "keep", "raise"]


def moved(setting: str, value: float, direction: str, confidence: float) -> float:
    """Intention: a setting moved in a direction by a confidence, staying inside its own range, smoothly."""
    sign = {"lower": -1.0, "keep": 0.0, "raise": 1.0}[direction]
    if setting == "fire_point":
        room = 1.0 - value if sign > 0 else 1.0 + value
        return value + sign * confidence * room / 2.0
    if setting == "outside":
        # Intention: a share, 0..1 — moved by part of the room left that way.
        room = 1.0 - value if sign > 0 else value
        return value + sign * confidence * room / 2.0
    return value * math.exp(sign * confidence)


class MetaPairs:
    """One meta pair per setting."""

    def __init__(self, settings: list, device: str = "") -> None:
        """Intention: a pair for each setting, seeded from the setting's name."""
        self.pairs = {s: PopPair(f"meta:{s}", DIRECTIONS, VECTOR, device, width=SPACE_WIDTH)
                      for s in settings}

    @staticmethod
    def summary(eye) -> torch.Tensor:
        """Intention: how the Eye is doing, as the meta pairs read it — its score, its settings and how often pairs fire."""
        right, held = score(eye)
        stats = list(eye.stats.values())
        activated = sum(s["activated"] for s in stats)
        fired = sum(s["fired"] for s in stats)
        return names_vector({"score": right if right is not None else 0.5, "held": math.log1p(held),
                             "fire_point": eye.settings["fire_point"],
                             "activation_point": math.log(eye.settings["activation_point"]),
                             "outside": eye.settings.get("outside", 0.0),
                             "fire_rate": fired / activated if activated else 0.0,
                             "pairs": math.log1p(len(eye.concepts.pairs))})

    def propose(self, eye) -> list:
        """Intention: each setting's proposal (setting, direction, confidence), leaving out "keep"."""
        inputs = self.summary(eye).reshape(1, -1)
        out = []
        for setting, pair in self.pairs.items():
            read = pair.read(inputs)[0]
            direction = max(read, key=read.get)
            if direction != "keep":
                out.append((setting, direction, float(read[direction] - read["keep"]), inputs))
        return out

    def learn(self, setting: str, inputs: torch.Tensor, direction: str) -> None:
        """Intention: the meta pair learns which way was right for that state of the Eye."""
        self.pairs[setting].learn(inputs, [direction])
