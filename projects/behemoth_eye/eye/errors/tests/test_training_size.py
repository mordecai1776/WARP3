# WARP3/projects/behemoth_eye/eye/errors/tests/test_training_size.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/errors/tests/test_training_size.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/errors/training_size.py; numpy.
#  Description:
#    The size ladder starts small and ends at the frame's own full size;
#    its rungs come from the frame's own size (a small frame skips the
#    rungs that would make it too small); the truth at a rung is the frame
#    area-averaged to that size. BUILD_LOG 738: one rung is one size for
#    every frame; a small frame waits at its smallest size, never ahead.
#  User intention (Andrew, 2026-10-26): "have a system to keep training with
#    the larger things as it gets better". BUILD_LOG 716.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.errors.training_size import TrainingSize  # noqa: E402


def test_the_rungs_go_small_to_full_from_the_frames_own_size():
    """Intention: a 1024 x 768 frame goes 1/8, 1/4, 1/2, full; a small frame only the rungs it can; full size last."""
    size = TrainingSize()
    assert size.rungs(768, 1024) == (8, 4, 2, 1)
    assert size.rungs(200, 300) == (2, 1) and size.rungs(24, 32) == (1,)
    assert size.factor(0, 768, 1024) == 8 and size.factor(9, 768, 1024) == 1
    assert not size.is_full(2, 768, 1024) and size.is_full(3, 768, 1024)


def test_the_truth_at_a_rung_is_the_frame_made_that_much_smaller():
    """Intention: rung 0 of a 3 x 512 x 768 frame is 3 x 64 x 96, each pixel the mean of its 8 x 8 block; the top rung is the frame."""
    frame = np.random.default_rng(0).random((3, 512, 768))
    size = TrainingSize()
    small = size.truth(frame, 0)
    assert small.shape == (3, 64, 96)
    assert np.allclose(small[:, 0, 0], frame[:, :8, :8].mean(axis=(1, 2)), atol=1e-5)
    assert np.allclose(size.truth(frame, 3), frame)


def test_a_small_frame_waits_at_its_smallest_size_and_never_runs_ahead_of_the_rung():
    """Intention (BUILD_LOG 738): at the 1/4 rung a 480 x 640 frame is taught at 1/4 (not 1/2), a 200 x 300 frame at
    1/2 (its smallest); a tiny frame at full size does not make rung 0 the top; the ladder's own size is the same for all."""
    size = TrainingSize()
    assert size.factor(1, 480, 640) == 4 and size.factor(0, 480, 640) == 4
    assert [size.factor(r, 200, 300) for r in range(4)] == [2, 2, 2, 1]
    assert [size.nominal(r) for r in range(5)] == [8, 4, 2, 1, 1]
    assert not size.is_full(0, 24, 32) and size.is_full(3, 24, 32)
    for high, wide in ((768, 1024), (480, 640), (200, 300), (24, 32)):
        for rung in range(4):
            assert size.factor(rung, high, wide) <= size.nominal(rung)


def test_a_faint_bend_is_shown_at_a_size_where_it_still_moves_pixels():
    """Intention (Andrew, 2026-10-28: "then lets do all of them"; BUILD_LOG 876): the rung's own size when the error moves
    pixels by SHOWS_PX there; else the smallest size where it does — bigger than the rung; full size when none does;
    an error that moves no pixel keeps the rung's own size."""
    from behemoth_eye.eye.errors.makers import BY_NAME
    from behemoth_eye.eye.errors.training_size import SHOWS_PX
    size, lens = TrainingSize(), BY_NAME["lens bending"]
    moves = lambda strength, high, wide: (lambda f: lens.moves_px(strength, high // f, wide // f))  # noqa: E731
    assert size.showing(0, 1360, 2040, moves(-0.35, 1360, 2040)) == 8, "a strong bend shows at 1/8"
    faint = size.showing(0, 1360, 2040, moves(-0.02, 1360, 2040))
    assert faint < 8 and lens.moves_px(-0.02, 1360 // faint, 2040 // faint) >= SHOWS_PX
    assert lens.moves_px(-0.02, 1360 // (faint * 2), 2040 // (faint * 2)) < SHOWS_PX, "the smallest size that shows"
    assert size.showing(0, 192, 192, moves(-0.02, 192, 192)) <= 2, "nothing shows: full size"
    assert size.showing(1, 480, 640, None) == size.factor(1, 480, 640)
    assert BY_NAME["white balance"].moves_px(0.1, 100, 100) is None
    assert abs(lens.moves_px(0.2, 101, 101) - abs(sum(lens.lens(0.2)[:2])) * 0.5 * np.hypot(100, 100)) < 1e-6 or \
        lens.moves_px(0.2, 101, 101) >= abs(sum(lens.lens(0.2)[:2])) * 0.5 * np.hypot(100, 100)
