# WARP2/projects/behemoth_eye/eye/errors/tests/test_unexplained.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/errors/tests/test_unexplained.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/unexplained.py; numpy.
#  Description:
#    A leftover's signature says how much is left, its colour cast, where
#    it sits and at what scale; leftovers that point the same way join one
#    group; a group that keeps coming back without shrinking is a suspected
#    new error, and one that shrinks (being learned) is not.
#  User intention (Andrew, 2026-10-26): "we need to be able to sus out more".
#    BUILD_LOG 714.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.unexplained import SEEN, Suspects, leftover  # noqa: E402


def test_the_signature_says_cast_place_and_scale():
    """Intention: a red cast only at the edges reads as red, at the edges, broad."""
    residual = np.zeros((3, 60, 80))
    yy, xx = np.mgrid[0:60, 0:80]
    edge = np.hypot((yy - 29.5) / 49.9, (xx - 39.5) / 49.9) >= 0.75
    residual[0][edge] = 0.2
    left = leftover(residual)
    cast, rings = left["signature"][:3], left["signature"][3:6]
    assert cast[0] > 0 and cast[1] == 0 and cast[2] == 0
    assert rings[2] > rings[1] >= rings[0] == 0
    assert left["size"] > 0


def test_a_leftover_that_keeps_coming_back_without_shrinking_is_suspected():
    """Intention: the same kind of leftover SEEN times, not shrinking, is a suspect; a different, shrinking one is not."""
    rng = np.random.default_rng(0)
    suspects = Suspects()
    base = np.zeros((3, 40, 40))
    base[2] += 0.05
    for i in range(SEEN + 2):
        suspects.offer(leftover(base + rng.normal(0, 0.001, base.shape)), "lens bending", f"f{i}")
    shrinking = np.zeros((3, 40, 40))
    shrinking[:, ::2, ::2] = 0.3
    for i in range(SEEN + 2):
        suspects.offer(leftover(shrinking * (0.9 ** i)), "defocus blur", f"g{i}")
    found = suspects.suspected()
    assert len(found) == 1 and found[0]["kinds"] == ["lens bending"] and found[0]["seen"] >= SEEN
    again = Suspects(suspects.kept())
    assert len(again.suspected()) == 1
