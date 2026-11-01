# WARP2/projects/behemoth_eye/eye/true_input/makers.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/true_input/makers.py
#  Used by   : eye/errors/makers.py (the picture makers are these, with the
#              picture's own extras), eye/sound_head/makers.py, the makers
#              of every head to come; the heads' books (Travel — the order
#              exact lessons come in).
#  Uses      : numpy; (stdlib) zlib, dataclasses.
#  Description:
#    What every maker is, whatever the modality: a kind of thing done to a
#    TRUE piece, made exactly by arithmetic so each lesson's answer is exact
#    — a name, its strengths (signed ones go both ways), `make(true,
#    strength)`, the exact numbers of what was done (`parameters`) that a
#    reading pair is taught to see, and what it destroyed (`lost`) so nothing
#    is guessed there. Where a maker needs randomness it is seeded from the
#    kind and strength (`seeded`), so the same lesson is always the same.
#    `Travel` is the order the thing travels — the stages, each with its
#    makers — which is the order the lesson well takes the kinds in
#    (errors/lesson_well.py: "kind after kind, in the order light travels").
#    A maker is one SOURCE of exact lessons for a concept of its name; the
#    head's concepts are not confined to the makers (true_input/book.py).
#  User intention (Andrew, 2026-10-26): "we need to cover all error types";
#    2026-10-29: the picture head's shape "for each modality".
# ============================================================================
"""A maker of one kind of error, and the order the kinds travel in — for any modality."""
from __future__ import annotations

import zlib
from dataclasses import dataclass, field

import numpy as np


def seeded(name: str, strength: float) -> np.random.Generator:
    """Intention: the same random choices for the same kind and strength, every time."""
    return np.random.default_rng(zlib.crc32(f"{name}|{float(strength):.9f}".encode()))


def strongest_first(strengths) -> tuple:
    """Intention (BUILD_LOG 723): the strengths biggest first (by size, whichever way), so the error's shape is learned
    big and clear first, then the same shape fainter."""
    return tuple(sorted((float(s) for s in strengths), key=lambda s: (-abs(s), s)))


class Maker:
    """Intention: one kind of error — its name, its strengths, and how it is made, for any modality."""

    name = ""
    strengths: tuple = ()
    # Intention (BUILD_LOG 803): the names of this error's exact numbers, and how big each usually is (so a reading
    # of them is near -1..1). Every kind has at least its strength.
    readings: tuple = ("strength", "how much")

    def make(self, true: np.ndarray, strength: float) -> np.ndarray:
        """Intention: the true piece with this error at this strength (channels first, in the modality's own range)."""
        raise NotImplementedError

    def parameters(self, strength: float) -> tuple:
        """Intention (BUILD_LOG 803): the exact numbers of the error made at this strength, scaled near -1..1 — what a
        reading pair is taught to see in a piece. By default the strength over the kind's strongest, and how much
        there is of it (its size, whichever way)."""
        top = max((abs(float(s)) for s in self.strengths), default=1.0) or 1.0
        return (float(strength) / top, abs(float(strength)) / top)

    def moves(self, strength: float, *size: int):
        """Intention (Andrew, 2026-10-28: count the bend in pixels; BUILD_LOG 876): the most this error moves any
        element of a piece of this size, in elements (pixels, samples, tokens), or None for an error that moves none
        (its strength is not a distance)."""
        return None

    def lost(self, true: np.ndarray, strength: float):
        """Intention (Andrew, 2026-10-27: "we need to leave some parts unknown so we dont have it feed weird answers";
        BUILD_LOG 822): True where this error destroyed what was there, so nothing can know it — the shape of one
        channel — or None when it destroys nothing. Those elements are left as shown, never guessed."""
        return None


@dataclass
class Stage:
    """Intention: one place on the way the thing travels (the lens; the room; typing) and the makers that act there."""

    name: str
    makers: tuple = ()


@dataclass
class Travel:
    """Intention: the whole way, stage after stage — the order the lesson well takes the kinds in."""

    stages: tuple = field(default_factory=tuple)

    def makers(self) -> tuple:
        """Intention: every maker in travel order."""
        return tuple(maker for stage in self.stages for maker in stage.makers)

    def by_name(self) -> dict:
        """Intention: each maker by its kind's name."""
        return {maker.name: maker for maker in self.makers()}

    def stage_of(self, kind: str) -> str:
        """Intention: the name of the stage a kind acts at, or "" for a kind not on this way."""
        for stage in self.stages:
            if any(maker.name == kind for maker in stage.makers):
                return stage.name
        return ""
