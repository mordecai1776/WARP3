# WARP2/projects/behemoth_eye/eye/errors/new_errors.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/errors/new_errors.py
#  Used by   : eye/errors/tests/test_new_errors.py only. KEPT OUT of the live
#              training (warp2/work/side/true_image_lessons.py does not use
#              it) until Andrew says the system is trained enough.
#  Uses      : eye/errors/error_concept.py (ErrorConcept), eye/errors/
#              lesson_well.py (Lesson), eye/errors/unexplained.py (Suspects,
#              leftover, ALIKE, SEEN, _cosine); numpy.
#  Description:
#    Finding new kinds of error, past the suspect check:
#      1. SuspectConcept — a suspected new error gets its own concept pair.
#         It learns what a known pair leaves wrong: shown is the known
#         pair's corrected picture, the truth is the truth, so its negative
#         learns the leftover pattern and its positive the true picture.
#      2. RealityCheck — real photos (no truth) run through the trained
#         pairs. Two things are measured without a truth: how far the pairs'
#         positives are apart (the positives should all match), and how far
#         each pair's positive + negative is from the photo (its two halves
#         should agree). Both are leftovers for the suspect check — what a
#         pair was never taught shows up there.
#      3. SplittingSuspects — the suspect groups, keeping their members, so
#         a group that is really two errors that look alike is split in two
#         (each half's middle pointing apart by more than SPLIT_APART).
#  User intention (Andrew, 2026-10-26): "There needs to be a pair for each
#    kind of error. Now is there a system to determine new kinds of error
#    yet?"; "yes but keep them out until we get the system a bit more
#    trained". BUILD_LOG 728.
# ============================================================================
"""New kinds of error: a pair for a suspect, the reality check on real photos, and splitting groups that are two errors."""
from __future__ import annotations

import numpy as np

from .error_concept import ErrorConcept
from .lesson_well import Lesson
from .unexplained import SEEN, Suspects, _cosine, leftover

# Intention: how many members each group keeps for splitting (the newest).
MEMBERS = 60
# Intention: two halves of a group whose middles point less alike than this are two errors (stricter than ALIKE, so
# leftovers that joined one group can still be told apart).
SPLIT_APART = 0.97
# Intention: rounds of sorting members between the two halves.
SPLIT_ROUNDS = 10


class SuspectConcept:
    """Intention: a suspected new error as its own concept pair — it learns what a known pair leaves wrong."""

    def __init__(self, number: int, known_kind: str, device: str = "") -> None:
        """Intention: named "suspect <number>", found after the known kind's pair; its own pair, born like every error pair."""
        self.name = f"suspect {int(number)}"
        self.known_kind = str(known_kind)
        self.concept = ErrorConcept(self.name, device=device)

    def lesson_from(self, known: ErrorConcept, lesson: Lesson) -> Lesson:
        """Intention: the lesson this pair learns — shown is the known pair's corrected picture, truth the truth."""
        truth = np.asarray(lesson.truth, dtype=np.float64)
        _, high, wide = truth.shape
        corrected = known.correct(lesson.shown, high, wide)
        return Lesson(shown=corrected, truth=truth, error=corrected - truth, kind=self.name,
                      strength=lesson.strength, smaller_by=1, frame=lesson.frame)

    def teach(self, known: ErrorConcept, lesson: Lesson, most: int = 4096, seed: int = 0) -> dict:
        """Intention: one lesson of what the known pair left, taught to this pair."""
        return self.concept.teach(self.lesson_from(known, lesson), most=most, seed=seed)

    def kept(self) -> dict:
        """Intention: its name, the known kind it came after, and its pair — kept, never thrown away."""
        return {"name": self.name, "known_kind": self.known_kind, "concept": self.concept.kept()}

    @classmethod
    def restore(cls, kept: dict, device: str = "") -> "SuspectConcept":
        """Intention: brought back as it was kept."""
        suspect = cls.__new__(cls)
        suspect.name, suspect.known_kind = str(kept["name"]), str(kept["known_kind"])
        suspect.concept = ErrorConcept.restore(kept["concept"], device)
        return suspect


class RealityCheck:
    """Intention: a real photo (no truth) through the trained pairs — where they disagree is what they were never taught."""

    def __init__(self, concepts: dict) -> None:
        """Intention: the trained pairs, by kind."""
        self.concepts = dict(concepts)

    def look(self, photo: np.ndarray) -> dict:
        """Intention: how far apart the positives are, and each pair's two halves against the photo, as leftovers."""
        photo = np.asarray(photo, dtype=np.float64)
        _, high, wide = photo.shape
        positives, halves = {}, {}
        for kind, concept in self.concepts.items():
            positive = concept.correct(photo, high, wide)
            positives[kind] = positive
            halves[kind] = photo - (positive + concept.negative(photo))
        stack = np.stack(list(positives.values()))
        middle = stack.mean(axis=0)
        apart = (stack - middle[None]).mean(axis=0) if len(stack) > 1 else np.zeros_like(photo)
        return {"positives_apart": round(float(np.abs(stack - middle[None]).mean()), 6),
                "apart": leftover(apart),
                "halves": {kind: leftover(split) for kind, split in halves.items()},
                "claimed": {kind: round(float(np.abs(photo - p).mean()), 6) for kind, p in positives.items()}}

    def offer(self, suspects: Suspects, photo: np.ndarray, name: str) -> dict:
        """Intention: a photo looked at, and every leftover it gave offered to the suspect check (kind "reality ...")."""
        seen = self.look(photo)
        if len(self.concepts) > 1:
            suspects.offer(seen["apart"], "reality: positives apart", name)
        for kind, left in seen["halves"].items():
            suspects.offer(left, f"reality: {kind} halves", name)
        return seen


class SplittingSuspects(Suspects):
    """Intention: the suspect groups, each keeping its newest members, so a group that is two errors can be split."""

    def offer(self, left: dict, kind: str, frame: str) -> int:
        """Intention: joined as before, and kept as a member of its group."""
        number = super().offer(left, kind, frame)
        group = self.groups[number] if number < len(self.groups) else None
        if group is not None:
            member = {"signature": [float(v) for v in left["signature"]], "size": float(left["size"]),
                      "kind": str(kind), "frame": str(frame)}
            group["members"] = (group.get("members", []) + [member])[-MEMBERS:]
        return number

    def split(self) -> int:
        """Intention: every group with enough members whose two halves point apart becomes two groups; how many were split."""
        out, split = [], 0
        for group in self.groups:
            halves = _two_halves(group.get("members", []))
            if halves is None:
                out.append(group)
                continue
            out += [_group_of(half) for half in halves]
            split += 1
        self.groups = out
        return split


def _two_halves(members: list):
    """Intention: the members sorted into two halves (two-means, from the two that point most apart), or None when they are one."""
    if len(members) < SEEN:
        return None
    signs = np.array([m["signature"] for m in members], dtype=np.float64)
    far = min(((i, j) for i in range(len(signs)) for j in range(i + 1, len(signs))),
              key=lambda ij: _cosine(signs[ij[0]], signs[ij[1]]))
    middles = [signs[far[0]], signs[far[1]]]
    for _ in range(SPLIT_ROUNDS):
        sides = [int(_cosine(s, middles[1]) > _cosine(s, middles[0])) for s in signs]
        for side in (0, 1):
            chosen = signs[[k for k, x in enumerate(sides) if x == side]]
            if len(chosen):
                middles[side] = chosen.mean(axis=0)
    halves = [[m for m, x in zip(members, sides) if x == side] for side in (0, 1)]
    if min(len(h) for h in halves) < SEEN // 2 or _cosine(middles[0], middles[1]) >= SPLIT_APART:
        return None
    return halves


def _group_of(members: list) -> dict:
    """Intention: a group made from members — their middle signature, how many, their sizes, kinds and frames."""
    signs = np.array([m["signature"] for m in members], dtype=np.float64)
    return {"signature": signs.mean(axis=0).round(6).tolist(), "seen": len(members),
            "sizes": [m["size"] for m in members], "kinds": sorted({m["kind"] for m in members}),
            "frames": [m["frame"] for m in members][-10:], "members": list(members)}
