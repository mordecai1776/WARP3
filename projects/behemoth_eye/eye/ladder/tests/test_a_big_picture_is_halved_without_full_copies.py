# WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_big_picture_is_halved_without_full_copies.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_big_picture_is_halved_without_full_copies.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/ladder/levels.py; numpy, tracemalloc.
#  Description:
#    learn_pictures broke with MemoryError inside levels._halve on a 3 x 2460 x
#    3693 picture (2026-12-11 02:51 UTC): the old halving made a padded copy and
#    three full-size shifted copies. The halving must give the very same values
#    and must not need more than twice the picture's own size while it works.
#  User intention (Andrew, 2026-09-19): "Everything is done at a gradient that
#    can be weighted" - the levels themselves must not change.
# ============================================================================
"""A level is halved with the same values and without full-size copies."""
import tracemalloc

import numpy as np

from behemoth_eye.eye.ladder.levels import Levels, _halve


def _old_halve(array, axis):
    """Intention: the rule as it was before BUILD_LOG 2872, to check the values did not move."""
    padded = np.concatenate([np.take(array, [0], axis=axis), array, np.take(array, [-1], axis=axis)], axis=axis)
    n = array.shape[axis]
    left = np.take(padded, range(0, n), axis=axis)
    middle = np.take(padded, range(1, n + 1), axis=axis)
    right = np.take(padded, range(2, n + 2), axis=axis)
    return np.take((left + 2.0 * middle + right) / 4.0, range(0, n, 2), axis=axis)


def test_the_values_are_the_same_to_the_last_bit():
    """Intention: odd, even and one-point axes all halve exactly as before."""
    rng = np.random.default_rng(7)
    for shape in [(3, 7, 10), (1, 1, 5), (2, 2, 1), (3, 33, 18)]:
        array = rng.standard_normal(shape)
        for axis in (1, 2):
            assert np.array_equal(_halve(array, axis), _old_halve(array, axis))


def test_halving_a_picture_needs_at_most_twice_its_size():
    """Intention: the old halving needed about five times the picture; that is what ran out of memory."""
    array = np.ones((3, 600, 400))
    tracemalloc.start()
    tracemalloc.reset_peak()
    _halve(array, 1)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert peak <= 2 * array.nbytes


def test_the_levels_still_end_at_one_point():
    """Intention: the levels come until every axis is one point, as before."""
    levels = Levels(np.ones((3, 9, 5)))
    assert levels.arrays[-1].shape == (3, 1, 1)
