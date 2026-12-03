# WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_levels_looks_are_sampled_together.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_levels_looks_are_sampled_together.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : eye/ladder/glimpse.py (sample, sample_many), eye/ladder/levels.py,
#              eye/ladder/looks.py, eye/heads/shapes.py, eye/painter.py (read as
#              text only); numpy.
#  Description:
#    Reading many looks' values at once (`sample_many`) gives every look
#    exactly what `sample` gives it, channel after channel, bit for bit -
#    on whole full-size pictures of odd sizes, every level, and on odd looks
#    hanging off the picture's edge. And the painter reads a level's looks
#    together: it no longer calls `sample` once per look and channel (that
#    is where practice_centering spent over 80 minutes on 2026-11-14).
#  User intention (Andrew): "full size color pictures" - the picture is
#    read at full size; this changes how fast, never what is read.
# ============================================================================
"""A level's looks are sampled together, with the very numbers sampled one by one."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.heads.shapes import Shape  # noqa: E402
from behemoth_eye.eye.ladder.glimpse import sample, sample_many  # noqa: E402
from behemoth_eye.eye.ladder.levels import Levels  # noqa: E402
from behemoth_eye.eye.ladder.looks import Look, children, first_look  # noqa: E402

PICTURE = Shape(2, False)
PAINTER = Path(__file__).resolve().parents[2] / "painter.py"


def _every_level(size: tuple) -> list:
    """Intention: every look of a picture, coarse to fine, as the painter makes them."""
    out, now = [], [first_look("canvas", 0, size, PICTURE)]
    while now:
        out.append(now)
        now = [child for look in now if max(look.step) > 1.0 for child in children(look, PICTURE, 0)]
    return out


def _one_by_one(levels: Levels, looks: list, channels: int) -> np.ndarray:
    """Intention: the old reading, a look and a channel at a time."""
    return np.stack([np.concatenate([sample(levels, look, PICTURE, ch, flower=True) for ch in range(channels)])
                     for look in looks])


def test_every_level_of_a_whole_picture_reads_the_same_numbers():
    """Intention: odd full sizes, three channels, every level - identical arrays."""
    rng = np.random.default_rng(3)
    for size in [(37, 53), (96, 70)]:
        levels = Levels(rng.uniform(-1.0, 1.0, (3, *size)))
        for looks in _every_level(size):
            assert np.array_equal(sample_many(levels, looks, PICTURE, 3, flower=True),
                                  _one_by_one(levels, looks, 3))


def test_looks_off_the_edge_and_mixed_levels_read_the_same_numbers():
    """Intention: looks of many sizes in one call, some hanging off the picture, keep their own order and numbers."""
    rng = np.random.default_rng(11)
    levels = Levels(rng.uniform(-1.0, 1.0, (2, 40, 33)))
    looks = [Look("canvas", 0, (float(rng.uniform(-8, 48)), float(rng.uniform(-8, 41))),
                  (float(rng.uniform(0.3, 12.0)), float(rng.uniform(0.3, 12.0))), 0) for _ in range(120)]
    assert np.array_equal(sample_many(levels, looks, PICTURE, 2, flower=True), _one_by_one(levels, looks, 2))


def test_the_painter_reads_a_levels_looks_together():
    """Intention: no call of `sample` is left in the painter - every read goes through `sample_many`."""
    tree = ast.parse(PAINTER.read_text(encoding="utf-8"))
    called = {node.func.id for node in ast.walk(tree)
              if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert "sample" not in called
    assert "sample_many" in called
