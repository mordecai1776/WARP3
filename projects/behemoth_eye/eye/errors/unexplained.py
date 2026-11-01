# WARP2/projects/behemoth_eye/eye/errors/unexplained.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/errors/unexplained.py
#  Used by   : eye/errors/error_concept.py (leftover), warp2/work/side/
#              true_image_lessons.py (Suspects), eye/errors/tests/
#              test_unexplained.py.
#  Uses      : numpy.
#  Description:
#    Finding errors no concept names yet. After a concept corrects a
#    picture, what is still wrong (its leftover) is described by a short
#    signature: how much is left, its colour cast, where it sits (middle,
#    between, edges) and at what scale (single pixels, small patches,
#    broad areas) — every part worked out from the leftover itself.
#    Suspects keeps a running group for each kind of leftover it meets
#    (leftovers whose signatures point the same way, by cosine, join one
#    group). A group becomes a suspected new error when it keeps coming
#    back (at least SEEN lessons) and does not get smaller as lessons go on
#    — the same thing left wrong again and again is a pattern the known
#    concepts do not explain. Each suspect keeps its signature, how often it
#    came, how big it is, and which kinds and frames it came with, so it can
#    be named, made exactly, and given a concept pair of its own.
#  User intention (Andrew, 2026-10-26): "we need to be able to sus out more";
#    "as soon as something is different you will start to see"; "That way we
#    can deduce hidden networks in the system." BUILD_LOG 714.
# ============================================================================
"""Finding errors no concept names yet: what is left wrong, grouped, and the groups that keep coming back."""
from __future__ import annotations

import math

import numpy as np

# Intention: how alike two leftovers' signatures must point to be the same kind of leftover.
ALIKE = 0.9
# Intention: how many lessons a group must come back in before it is a suspect.
SEEN = 20
# Intention: the most groups kept (the smallest, least seen go first when full).
MOST_GROUPS = 64


def _blurred(plane: np.ndarray, radius: int) -> np.ndarray:
    """Intention: a box average of a plane over (2 radius + 1) squared pixels, same size (running sums)."""
    if radius <= 0:
        return plane
    padded = np.pad(plane, radius, mode="edge")
    summed = padded.cumsum(axis=0).cumsum(axis=1)
    summed = np.pad(summed, ((1, 0), (1, 0)))
    size = 2 * radius + 1
    high, wide = plane.shape
    total = (summed[size:size + high, size:size + wide] - summed[:high, size:size + wide]
             - summed[size:size + high, :wide] + summed[:high, :wide])
    return total / float(size * size)


def leftover(residual: np.ndarray) -> dict:
    """Intention: what is left wrong, as its size and a signature (colour cast, where it sits, at what scale)."""
    residual = np.asarray(residual, dtype=np.float64)
    channels, high, wide = residual.shape
    size = float(np.abs(residual).mean())
    cast = residual.reshape(channels, -1).mean(axis=1)
    grey = np.abs(residual).mean(axis=0)
    half = 0.5 * math.hypot(high - 1, wide - 1)
    yy, xx = np.mgrid[0:high, 0:wide]
    r = np.hypot(yy - (high - 1) / 2.0, xx - (wide - 1) / 2.0) / half
    rings = [float(grey[(r >= a) & (r < b)].mean()) if np.any((r >= a) & (r < b)) else 0.0
             for a, b in ((0.0, 0.4), (0.4, 0.75), (0.75, 9.0))]
    plain = residual.mean(axis=0)
    small_r, broad_r = max(1, int(half / 200)), max(2, int(half / 25))
    fine = float(np.abs(plain - _blurred(plain, small_r)).mean())
    patches = float(np.abs(_blurred(plain, small_r) - _blurred(plain, broad_r)).mean())
    broad = float(np.abs(_blurred(plain, broad_r)).mean())
    signature = [*cast.tolist(), *rings, fine, patches, broad]
    return {"size": round(size, 6), "signature": [round(float(v), 6) for v in signature]}


class Suspects:
    """Intention: running groups of leftovers that point the same way, and the ones that keep coming back without shrinking."""

    def __init__(self, kept: dict | None = None) -> None:
        """Intention: the groups as they were kept (plain numbers, so they live in the progress file)."""
        self.groups = list((kept or {}).get("groups", []))

    def offer(self, left: dict, kind: str, frame: str) -> int:
        """Intention: one lesson's leftover joined to the group it points with (or a new group); the group's number."""
        sign = np.asarray(left["signature"], dtype=np.float64)
        best, best_alike = -1, -1.0
        for i, group in enumerate(self.groups):
            alike = _cosine(sign, np.asarray(group["signature"], dtype=np.float64))
            if alike > best_alike:
                best, best_alike = i, alike
        if best < 0 or best_alike < ALIKE:
            self.groups.append({"signature": sign.tolist(), "seen": 0, "sizes": [], "kinds": [], "frames": []})
            best = len(self.groups) - 1
        group = self.groups[best]
        group["seen"] += 1
        weight = 1.0 / group["seen"]
        group["signature"] = ((1.0 - weight) * np.asarray(group["signature"]) + weight * sign).round(6).tolist()
        group["sizes"] = (group["sizes"] + [float(left["size"])])[-200:]
        group["kinds"] = sorted(set(group["kinds"]) | {str(kind)})
        group["frames"] = (group["frames"] + [str(frame)])[-10:]
        if len(self.groups) > MOST_GROUPS:
            self.groups.sort(key=lambda g: (g["seen"], float(np.mean(g["sizes"]) if g["sizes"] else 0.0)), reverse=True)
            self.groups = self.groups[:MOST_GROUPS]
        return best

    def suspected(self) -> list:
        """Intention: the groups that came back at least SEEN times and are not getting smaller — suspected new errors."""
        out = []
        for i, group in enumerate(self.groups):
            sizes = group["sizes"]
            if group["seen"] < SEEN or len(sizes) < 4:
                continue
            first, last = np.mean(sizes[: len(sizes) // 2]), np.mean(sizes[len(sizes) // 2:])
            if last >= 0.9 * first:
                out.append({"group": i, "seen": group["seen"], "size": round(float(last), 6),
                            "signature": group["signature"], "kinds": group["kinds"], "frames": group["frames"][-3:]})
        return out

    def kept(self) -> dict:
        """Intention: the groups as plain numbers."""
        return {"groups": self.groups}


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    """Intention: how alike two signatures point, -1..1 (nought when either is all nought)."""
    na, nb = float(np.linalg.norm(a)), float(np.linalg.norm(b))
    return float(a @ b / (na * nb)) if na > 0 and nb > 0 else 0.0
