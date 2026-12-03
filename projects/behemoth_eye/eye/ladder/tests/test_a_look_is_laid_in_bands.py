# WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_look_is_laid_in_bands.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_look_is_laid_in_bands.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : ladder/flower.py (laid); numpy; (stdlib) tracemalloc.
#  Description:
#    A look laid back onto the canvas (flower.laid) is worked a band of rows
#    at a time: the numbers are exactly the same as laying it all at once,
#    and the working memory stays small however large the picture is.
#    On 2026-11-13 02:09 UTC practice_centering stopped with MemoryError:
#    an 8000x8000 picture's coarsest look asked for a (8000, 8000, 64)
#    float64 kernel, 30.5 GiB (state/diagnostics/
#    late_practice_centering_1794534250.txt).
#  User intention (Andrew, 2026-10-25): "it should be being trained with
#    full size color pictures" - so the picture is never shrunk; only the
#    working memory is bounded.
# ============================================================================
from __future__ import annotations

import sys
import tracemalloc
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.ladder.flower import laid  # noqa: E402

RETINA = (8, 8)


def _look(n=64, seed=0):
    """Intention: a look's 64 points spread over the canvas and their 3 colour values, made the same each time."""
    rng = np.random.default_rng(seed)
    points = rng.uniform(0.0, 400.0, size=(n, 2))
    values = rng.normal(size=(3, n))
    return points, values


def test_banded_laying_gives_the_same_numbers_as_all_at_once():
    """Intention: bands of one row and one band for everything give the very same patch and window."""
    points, values = _look()
    ys, xs = np.arange(0, 120), np.arange(30, 170)
    one_row = laid(points, values, (60.0, 90.0), (16.0, 16.0), RETINA, ys, xs, band_bytes=1)
    whole = laid(points, values, (60.0, 90.0), (16.0, 16.0), RETINA, ys, xs, band_bytes=1 << 40)
    assert one_row[0].shape == (3, 120, 140) and one_row[1].shape == (120, 140)
    assert np.array_equal(one_row[0], whole[0])
    assert np.array_equal(one_row[1], whole[1])


def test_a_large_look_is_laid_without_a_whole_canvas_kernel():
    """Intention: a 400x400 look (whole-canvas kernel 82 MB, three such arrays at once before) peaks well under that."""
    points, values = _look()
    ys = xs = np.arange(0, 400)
    tracemalloc.start()
    try:
        patch, weight = laid(points, values, (200.0, 200.0), (50.0, 50.0), RETINA, ys, xs)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert patch.shape == (3, 400, 400) and np.isfinite(patch).all()
    assert peak < 80 * 1024 * 1024, f"peak {peak / 2**20:.0f} MB"
