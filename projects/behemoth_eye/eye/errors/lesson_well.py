# WARP2/projects/behemoth_eye/eye/errors/lesson_well.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/errors/lesson_well.py
#  Used by   : eye/errors/tests/test_lesson_well.py, eye/errors/error_concept.py
#              (the error concepts learn from its lessons), warp2/work/side/
#              true_image_lessons.py.
#  Uses      : eye/errors/makers.py (MAKERS, BY_NAME — every kind of error);
#              numpy, PIL.
#  Description:
#    The lessons for the true-image stage, drawn from the whole well in
#    order, simplest first, each step passing before the next:
#      1. kind after kind, every kind of picture error, in the order light
#         travels (eye/errors/makers.py: the lens, movement, the sensor,
#         processing, the file);
#      2. for each kind, the picture at its own resolution, then shown
#         smaller and smaller (half, quarter, ...) — the truth is always its
#         own full size, so it learns to see below the size it is shown at;
#      3. at each size, the kind's strongest strength first, then fainter
#         (signed kinds go both ways) — the error big and clear first, so its
#         shape is learned, then the same shape smaller (BUILD_LOG 723;
#         faintest first was smaller than the network's own mistakes, so it
#         only learned "change nothing");
#      4. frame after frame, through the whole set.
#    Where it stands is a small record kept by the caller, so a restart goes
#    on where it was. A step moves on only when the caller says it passed;
#    every step already passed is given back to be checked again (nothing
#    slips). Each lesson: what is shown, the truth at its own size, and the
#    error itself (what was shown, at the truth's size, minus the truth) —
#    the error concept's negative learns that, its positive the truth.
#  User intention (Andrew, 2026-10-26): "You could mine from that well." "In
#    order." "we have to start from base ... make adaptive enough to see the
#    resolution of things below that." "I meant upon the resolution itself,
#    not the machine." "we need to cover all error types". (On strongest
#    first: "Yes let's get it done".) BUILD_LOG 684, 714, 723.
# ============================================================================
"""The lesson well: every kind of error, every size below the picture's own, every strength, every frame — in order."""
from __future__ import annotations

import zlib
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from .makers import BY_NAME, MAKERS

# Intention: how much smaller the picture is shown at each size step (1 = its own resolution, then 1/2, 1/4, ...).
SHOWN_AT = (1, 2, 4, 8)
# Intention: the kinds of error, in the order light travels (lens bending first).
KINDS = tuple(maker.name for maker in MAKERS)


@dataclass
class Lesson:
    """Intention: one exact lesson — what is shown, the truth at its own resolution, the error itself, and where in the well it came from."""

    shown: np.ndarray
    truth: np.ndarray
    error: np.ndarray
    kind: str
    strength: float
    smaller_by: int
    frame: str
    # Intention (BUILD_LOG 783): the step's own strength when this lesson's was drawn between the steps (else None).
    step_strength: float | None = None


@dataclass
class Place:
    """Intention: where the well stands — the step (kind, size, strength) and how many frames of it were taught."""

    kind: int = 0
    size: int = 0
    strength: int = 0
    frames: int = 0
    passed: list = field(default_factory=list)


class Steps:
    """Intention: the steps in order — kind, then size, then the kind's strengths strongest first."""

    def __init__(self, kinds=KINDS, shown_at=SHOWN_AT, strengths=None) -> None:
        """Intention: `strengths` None takes each kind's own (makers.py); a plain tuple is used for every kind, each both ways."""
        self.kinds, self.shown_at = tuple(kinds), tuple(shown_at)
        if strengths is None:
            self.by_kind = {k: _strongest_first(BY_NAME[k].strengths) for k in self.kinds}
        else:
            both = tuple(s * sign for s in strengths for sign in (-1.0, 1.0))
            self.by_kind = {k: _strongest_first(both) for k in self.kinds}

    @property
    def strengths(self) -> tuple:
        """Intention: the first kind's strengths (kept for callers that read one list)."""
        return self.by_kind[self.kinds[0]]

    def at(self, place: Place) -> tuple:
        """Intention: (kind, smaller by, strength) for a place."""
        kind = self.kinds[place.kind]
        return kind, self.shown_at[place.size], self.by_kind[kind][place.strength]

    def drawn(self, kind: str, strength: float, frame: str) -> float:
        """Intention: a strength between this one and the next fainter one of the same sign (nought when there is
        none), drawn the same way for the same frame (seeded from its name)."""
        same = [abs(s) for s in self.by_kind[kind] if (s > 0) == (strength > 0) and abs(s) < abs(strength)]
        fainter = max(same) if same else 0.0
        draw = np.random.default_rng(zlib.crc32(f"{kind}|{strength}|{frame}".encode("utf-8"))).uniform(fainter, abs(strength))
        return float(np.sign(strength) * draw) if strength != 0 else 0.0

    def after(self, place: Place) -> Place | None:
        """Intention: the next step once this one passed, or None when every step has passed."""
        nxt = Place(place.kind, place.size, place.strength + 1, 0, place.passed + [(place.kind, place.size, place.strength)])
        if nxt.strength >= len(self.by_kind[self.kinds[nxt.kind]]):
            nxt.strength, nxt.size = 0, nxt.size + 1
        if nxt.size >= len(self.shown_at):
            nxt.size, nxt.kind = 0, nxt.kind + 1
        return nxt if nxt.kind < len(self.kinds) else None


class LessonWell:
    """Intention: the next lesson from the well, for a place and a true frame."""

    def __init__(self, steps: Steps | None = None) -> None:
        """Intention: the well walks these steps (the usual order when none are given)."""
        self.steps = steps or Steps()

    def lesson(self, place: Place, truth: np.ndarray, frame: str, between: bool = False) -> Lesson:
        """Intention: the frame given this step's error at its strength, then shown smaller by its size; the truth and the error kept at its own size.

        Intention (Andrew, 2026-10-27: "Then lets correct it"; BUILD_LOG 783): with `between`, the strength is drawn
        anywhere between this step's and the next fainter one of the same sign (or nought), the same for the same
        frame every time — real errors fall anywhere, not on a short list. Without it, the step's own strength.
        """
        kind, smaller_by, strength = self.steps.at(place)
        step_strength = None
        if between:
            step_strength, strength = strength, self.steps.drawn(kind, strength, frame)
        truth = np.asarray(truth, dtype=np.float64)
        made = BY_NAME[kind].make(truth, strength)
        shown = _smaller(made, smaller_by)
        error = to_size(shown, *truth.shape[1:]) - truth
        return Lesson(shown=shown, truth=truth, error=error, kind=kind,
                      strength=strength, smaller_by=smaller_by, frame=frame, step_strength=step_strength)

    def recheck(self, place: Place) -> list:
        """Intention: the steps already passed, to be checked again before the next one (nothing slips back)."""
        return [Place(kind=k, size=s, strength=t) for k, s, t in place.passed]


def _strongest_first(strengths) -> tuple:
    """Intention (BUILD_LOG 723): strongest first, by size; two of the same size keep their order (barrel before pincushion)."""
    return tuple(sorted(strengths, key=lambda s: -abs(float(s))))


def to_size(picture: np.ndarray, high: int, wide: int) -> np.ndarray:
    """Intention: a (channels, h, w) picture brought to high x wide by straight-line blending; its own size is left as it is."""
    picture = np.asarray(picture, dtype=np.float64)
    if picture.shape[1:] == (high, wide):
        return picture
    return np.stack([np.asarray(Image.fromarray(p.astype(np.float32)).resize((wide, high), Image.BILINEAR), dtype=np.float64)
                     for p in picture])


def _smaller(picture: np.ndarray, by: int) -> np.ndarray:
    """Intention: a picture shown `by` times smaller in each direction (area-averaged); by 1 is the picture itself."""
    if int(by) <= 1:
        return np.asarray(picture, dtype=np.float64)
    channels, high, wide = picture.shape
    size = (max(1, wide // int(by)), max(1, high // int(by)))
    return np.stack([np.asarray(Image.fromarray(np.asarray(p, dtype=np.float32)).resize(size, Image.BOX), dtype=np.float64)
                     for p in picture])
