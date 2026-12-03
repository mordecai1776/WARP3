# WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_look_is_laid_row_part_times_column_part.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_look_is_laid_row_part_times_column_part.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : ladder/flower.py (laid); numpy; (stdlib) tracemalloc.
#  Description:
#    A look laid back onto the canvas (flower.laid) works its smooth kernel
#    as a row part times a column part, never one number per pixel and
#    point. Each pixel's paint is the same as the kernel worked whole (to
#    rounding), and even one band for everything never builds the
#    (rows, columns, points) kernel. practice_centering had grown from about
#    2 minutes to 2.8 hours (seq 17592) with the child's stack in this
#    laying (state/diagnostics/late_practice_centering_1794659005.txt).
#    BUILD_LOG 1646.
#  User intention (Andrew, 2026-10-25): "it should be being trained with
#    full size color pictures" - the picture stays full size; only the work
#    per pixel gets smaller.
# ============================================================================
from __future__ import annotations

import sys
import tracemalloc
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.ladder.flower import laid, spacing  # noqa: E402

RETINA = (8, 8)


def _look(n=64, seed=1):
    """Intention: a look's 64 points spread over the canvas and their 3 colour values, made the same each time."""
    rng = np.random.default_rng(seed)
    return rng.uniform(0.0, 400.0, size=(n, 2)), rng.normal(size=(3, n))


def _whole_kernel_paint(points, values, step, ys, xs):
    """Intention: the paint worked the plain way, one kernel number per pixel and point — what laid() must equal."""
    gap = spacing(RETINA)
    yy, xx = np.meshgrid(ys.astype(np.float64), xs.astype(np.float64), indexing="ij")
    du = (yy[..., None] - points[:, 0]) / (step[0] * gap)
    dv = (xx[..., None] - points[:, 1]) / (step[1] * gap)
    kernel = np.exp(-0.5 * (du ** 2 + dv ** 2))
    return np.einsum("hwn,cn->chw", kernel, values) / np.maximum(kernel.sum(axis=-1), 1e-12)[None]


def test_each_pixel_gets_the_same_paint_as_the_whole_kernel():
    """Intention: row part times column part paints what the whole kernel paints, to rounding, in any band size."""
    points, values = _look()
    ys, xs = np.arange(10, 130), np.arange(40, 190)
    want = _whole_kernel_paint(points, values, (16.0, 12.0), ys, xs)
    for band_bytes in (1, 1 << 16, 1 << 40):
        patch, weight = laid(points, values, (70.0, 110.0), (16.0, 12.0), RETINA, ys, xs, band_bytes=band_bytes)
        assert patch.shape == want.shape and weight.shape == want.shape[1:]
        assert np.allclose(patch, want, rtol=1e-12, atol=1e-12)


def test_one_band_for_everything_never_builds_a_pixel_by_point_kernel():
    """Intention: a 400x400 look in one band — the whole kernel would be 82 MB; the row and column parts keep it far under."""
    points, values = _look()
    ys = xs = np.arange(0, 400)
    tracemalloc.start()
    try:
        patch, _ = laid(points, values, (200.0, 200.0), (50.0, 50.0), RETINA, ys, xs, band_bytes=1 << 40)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert np.isfinite(patch).all()
    assert peak < 30 * 1024 * 1024, f"peak {peak / 2**20:.0f} MB"
