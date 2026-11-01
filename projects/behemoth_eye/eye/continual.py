# WARP2/projects/behemoth_eye/eye/continual.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/continual.py
#  Used by   : eye/eye.py (Eye.stream); eye/tests.
#  Uses      : torch; (stdlib) dataclasses, math.
#  Description:
#    Continual input from a source, in stages. Continual input does not
#    settle into one final answer. Each piece is compared with the stage it
#    would continue: while it is about the same thing it continues that
#    stage, and the stage's conclusion (its own prime space) settles by the
#    evidence of each piece. When a piece is less alike to its stage than
#    pieces usually are to theirs, by more than that usually varies, a new
#    stage starts. If the new stage is about the same thing as an earlier
#    one, it is marked as that thing and carries on that thing's
#    conclusion, so stages about the same thing can be separated out
#    together (`of_thing`). "Usual" is learned from what was seen, never a
#    set number; until there is anything to go by, a piece continues.
#  User intention (Andrew, 2026-09-19): "it dose not but most things dont
#    however it will go in stages that we can seprate out into if we are
#    talking about the same thing". The activation layer "takes the
#    continual input from a source and allows that to settle".
# ============================================================================
"""Continual input as stages, grouped by the thing they are about."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import torch


def _alike(a: torch.Tensor, b: torch.Tensor) -> float:
    """Intention: how alike two readings are, -1..1 (cosine)."""
    size = float(a.norm() * b.norm())
    return float((a * b).sum()) / size if size > 0 else 1.0


@dataclass
class Stage:
    """One stage: its pieces, what it is about, and its own conclusion.

    Intention: `thing` is shared by stages about the same thing; `settled`
    and `mass` are its prime space's conclusion and evidence.
    """

    number: int
    thing: int
    pieces: list = field(default_factory=list)
    mean: torch.Tensor = None
    settled: torch.Tensor = None
    mass: float = 0.0

    def take(self, piece: str, reading: torch.Tensor) -> None:
        """Intention: a piece joins; the stage's reading is the running mean of its pieces'."""
        self.pieces.append(str(piece))
        n = len(self.pieces)
        self.mean = reading.clone() if self.mean is None else self.mean + (reading - self.mean) / n


class Continual:
    """The stages of one source's continual input."""

    def __init__(self) -> None:
        """Intention: a new source starts with no stages; nothing from another source is left in it."""
        self.stages: list = []
        self.current = None
        self.count, self.usual, self.square = 0, 0.0, 0.0

    @property
    def spread(self) -> float:
        """Intention: how much a piece's likeness to its stage usually varies."""
        return math.sqrt(self.square / self.count) if self.count > 1 else 0.0

    def _learn(self, value: float) -> None:
        """Intention: the usual likeness and its spread, updated exactly (Welford's way)."""
        self.count += 1
        before = self.usual
        self.usual += (value - before) / self.count
        self.square += (value - before) * (value - self.usual)

    def _same(self, value: float) -> bool:
        """Intention: about the same thing unless less alike than usual by more than the usual spread."""
        return self.count < 2 or value >= self.usual - self.spread

    def place(self, reading: torch.Tensor) -> tuple:
        """Which stage a piece belongs to: (stage, how) — "continues", "new stage" or "back to thing N".

        Intention: the piece is compared with the current stage; if it has
        moved on, with every earlier thing, and the most alike one it is
        still about the same as is resumed as a new stage of that thing.
        """
        reading = reading.detach().float()
        if self.current is not None and self.current.mean is None:
            return self.current, "continues"
        if self.current is not None:
            value = _alike(reading, self.current.mean)
            same = self._same(value)
            self._learn(value)
            if same:
                return self.current, "continues"
        earlier = {}
        for stage in self.stages:
            if stage.mean is not None and (self.current is None or stage.thing != self.current.thing):
                earlier[stage.thing] = stage
        best, best_value = None, None
        for stage in earlier.values():
            value = _alike(reading, stage.mean)
            if self._same(value) and self.count >= 2 and (best is None or value > best_value):
                best, best_value = stage, value
        thing = best.thing if best is not None else len({s.thing for s in self.stages})
        stage = Stage(len(self.stages), thing)
        if best is not None:
            stage.settled, stage.mass = best.settled, best.mass
        self.stages.append(stage)
        self.current = stage
        return stage, (f"back to thing {thing}" if best is not None else "new stage")

    def of_thing(self, thing: int) -> list:
        """Intention: every stage about one thing, in order."""
        return [s for s in self.stages if s.thing == int(thing)]
