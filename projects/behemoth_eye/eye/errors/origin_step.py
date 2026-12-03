# WARP3/projects/behemoth_eye/eye/errors/origin_step.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/origin_step.py
#  Used by   : eye/errors/error_concept.py (teaching the point of origin),
#              eye/errors/tests/test_origin_step.py.
#  Uses      : eye/errors/lens_bending.py (read_planes); numpy.
#  Description:
#    How the point of origin is taught: by the result. From where the pair
#    now says a pixel came from, the step that best makes the shown picture
#    read there match the truth, worked out over a small patch from the
#    picture's slope (one Gauss-Newton step, the way optical flow is
#    solved). The step is kept small (at most MOST pixels) so the pair
#    walks towards the origin lesson by lesson. With it comes how sure the
#    step is: the patch's texture in both directions (its smaller
#    eigenvalue) — a flat patch can be read from anywhere, so it says
#    little and counts little.
#    Measured off to the side (BUILD_LOG 732): taught this way the Eye's
#    pop pair beat leaving a strong lens bend alone on held-out pictures;
#    taught from matched origins it did not (matching picks any spot that
#    looks right, often a wrong one).
#  User intention (Andrew, 2026-10-26): "the positive should be the correct
#    image, perfect, and the other one, negative, should be a point of
#    origin"; "yes to both lets get this thing working". BUILD_LOG 732.
# ============================================================================
"""The point of origin taught by the result: a small, sure step towards where each pixel came from."""
from __future__ import annotations

import numpy as np

from .lens_bending import read_planes

# Intention: the patch around each pixel the step is worked out over (5 x 5 pixels).
PATCH = np.array([(a, b) for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2)], dtype=np.float64)
# Intention: the largest step in one lesson, in pixels (it walks there, it does not jump).
MOST = 2.0
# Intention: a little added to the patch's texture so a flat patch gives a small step, not a wild one.
CALM = 1e-4


class OriginStep:
    """Intention: from where pixels are now said to come from, the step towards where they came from, and how sure it is."""

    def step(self, shown: np.ndarray, truth: np.ndarray, where: np.ndarray, moved: np.ndarray) -> tuple:
        """Intention: (step (n, 2) rows and columns, sureness (n,)) for pixels `where` (n, 2) now said to have moved by `moved` (n, 2)."""
        ty = where[:, 0:1] + PATCH[None, :, 0]
        tx = where[:, 1:2] + PATCH[None, :, 1]
        sy, sx = ty + moved[:, 0:1], tx + moved[:, 1:2]
        # Intention (BUILD_LOG 1000): every channel read at once — the places are the same for all of them.
        left = read_planes(shown, sy, sx) - read_planes(truth, ty, tx)
        gy = read_planes(shown, sy + 0.5, sx) - read_planes(shown, sy - 0.5, sx)
        gx = read_planes(shown, sy, sx + 0.5) - read_planes(shown, sy, sx - 0.5)
        a = (gy * gy).sum(axis=(0, 2))
        b = (gy * gx).sum(axis=(0, 2))
        c = (gx * gx).sum(axis=(0, 2))
        e = -(gy * left).sum(axis=(0, 2))
        f = -(gx * left).sum(axis=(0, 2))
        calm_a, calm_c = a + CALM, c + CALM
        det = calm_a * calm_c - b * b
        step = np.clip(np.stack([(calm_c * e - b * f) / det, (calm_a * f - b * e) / det], axis=1), -MOST, MOST)
        sure = (a + c - np.sqrt((a - c) ** 2 + 4.0 * b * b)) / 2.0
        return step, np.clip(sure, 0.0, None)
