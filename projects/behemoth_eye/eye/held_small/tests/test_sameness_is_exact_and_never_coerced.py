# WARP3/projects/behemoth_eye/eye/held_small/tests/test_sameness_is_exact_and_never_coerced.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/held_small/tests/test_sameness_is_exact_and_never_coerced.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : numpy, eye/held_small/same.py.
#  Description:
#    same.parts compares numpy scalars by kind and bytes, and refuses (says,
#    never crashes) a thing whose == gives many answers. Fails on the old
#    same.py: a float32 NaN read as different, and an array-like crashed.
#  User intention (Andrew, 2026-11-10 20:03): "It should not change what it
#    sees just make it all in dehydrated tag forms." Muse-2146 asked for exact,
#    element by element, with no scalar truth coercion.
# ============================================================================
"""A saved thing's sameness is exact and never coerced to one yes/no."""
import numpy as np

from eye.held_small.same import parts


class _Many:
    """Intention: a saved thing with no __dict__ whose == answers per element (like an array)."""

    __slots__ = ()

    def __eq__(self, other):
        return np.array([True, False])


del _Many.__slots__  # no __dict__ and no __slots__: parts must fall to ==


def test_a_numpy_nan_equals_the_same_nan():
    assert parts(np.float32("nan"), np.float32("nan")) == ""


def test_negative_zero_is_not_zero():
    assert parts(np.float32(-0.0), np.float32(0.0)) != ""


def test_scalar_kinds_must_match():
    assert parts(np.float32(1.0), np.float64(1.0)) != ""


def test_many_answers_are_refused_and_said_not_crashed():
    assert "no single yes or no" in parts(_Many(), _Many())


def test_arrays_still_compare_by_bytes():
    assert parts(np.array([1.0, 2.0]), np.array([1.0, 2.0])) == ""
    assert parts(np.array([1.0, 2.0]), np.array([1.0, 3.0])) != ""
