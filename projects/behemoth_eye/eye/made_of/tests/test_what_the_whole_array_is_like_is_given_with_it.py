# WARP3/projects/behemoth_eye/eye/made_of/tests/test_what_the_whole_array_is_like_is_given_with_it.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/made_of/tests/test_what_the_whole_array_is_like_is_given_with_it.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : eye/made_of/whole_tags.py, eye/made_of/lifted.py, warp2/work/side/change_form.py.
#  Description:
#    What the whole of an array is like is worked out from the array itself, is the same tag names for every array
#    with this array's own weights, tells two shapes apart that look alike place by place, and rides with every
#    clip the lessons give the Eye. And the bands it is taken from put the array back exactly.
#  User intention (Andrew, 2026-12-16 14:33): "it might be the tag system for the modalities other than text";
#    (14:40) "yes".
# ============================================================================
from __future__ import annotations

import numpy as np

from projects.behemoth_eye.eye.made_of import lifted, whole_tags


def test_the_bands_put_the_array_back_exactly():
    """Intention: every measure of the whole is taken from numbers the array comes back from, bit for bit."""
    rng = np.random.default_rng(5)
    for data in ((np.sin(np.linspace(0, 40, 4001)) * 9000).astype(np.int16),
                 rng.integers(-300, 300, 1024).astype(np.int16),
                 np.array([7], dtype=np.int16)):
        made = lifted.bands(data)
        assert np.array_equal(np.asarray(data).astype(np.int64), lifted.back(made))
        assert lifted.laid_out(data).size == np.asarray(data).size


def test_every_array_gets_the_same_names_with_its_own_weights():
    """Intention: one concept can stand for "how full it is" in every array, because the name never changes."""
    rng = np.random.default_rng(6)
    one = whole_tags.of_the_whole(rng.integers(0, 9, (8, 8)).astype(np.uint8))
    two = whole_tags.of_the_whole(rng.integers(0, 90, (16, 16)).astype(np.uint8))
    assert one and two
    assert all(tag["name"].startswith(f"<{whole_tags.MARK}:") for tag in one)
    assert {tag["name"] for tag in one} <= {tag["name"] for tag in two} or {tag["name"] for tag in two} <= {tag["name"] for tag in one}
    for tag in one:
        assert tag["holds"] == [] and tag["made_of"] == "the whole"
    assert whole_tags.of_the_whole(np.zeros((0,), dtype=np.uint8)) == []


def test_it_tells_apart_two_shapes_that_look_alike_place_by_place():
    """Intention (BUILD_LOG 3013): a full box and a sparse one differ in what the whole is like, where place by
    place they are as far from each other as two of the same are."""
    rng = np.random.default_rng(7)
    full = (rng.random((12, 12, 12)) < 0.4).astype(np.uint8) * 255
    sparse = (rng.random((12, 12, 12)) < 0.05).astype(np.uint8) * 255
    other_full = (rng.random((12, 12, 12)) < 0.4).astype(np.uint8) * 255
    of = lambda a: {tag["name"]: tag["weight"] for tag in whole_tags.of_the_whole(a)}
    filled = f"<{whole_tags.MARK}:filled>"
    assert abs(of(full)[filled] - of(other_full)[filled]) < abs(of(full)[filled] - of(sparse)[filled])


def test_a_clip_is_given_to_the_eye_as_what_it_is_like_and_then_its_exact_form():
    """Intention: the lessons hand the Eye the whole-tags first (a short turn always looks at its first input) and
    the exact change form after them."""
    from warp2.work.side.change_form import AsChanges
    sound = (np.sin(np.linspace(0, 60, 8000)) * 6000).astype(np.int16)
    given = AsChanges("sound samples").lessons(sound)
    assert len(given) == len(("what it is like", "the exact form"))
    first, second = given
    assert first[1] == "web" and isinstance(first[0], list) and first[0][0]["name"].startswith(f"<{whole_tags.MARK}:")
    assert second[1] != "web" and isinstance(second[0], (bytes, bytearray))
