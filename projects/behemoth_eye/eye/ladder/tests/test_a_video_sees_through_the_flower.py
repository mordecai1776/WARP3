# WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_video_sees_through_the_flower.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/ladder/tests/test_a_video_sees_through_the_flower.py
#  Used by   : CHECK_FIXES.bat, pytest.
#  Uses      : eye/ladder/flower.py (unit_points, offsets, window, sees_by_flower), eye/ladder/glimpse.py (_grid,
#              glimpse, glimpse_many), eye/ladder/two_reads.py (two_ways), eye/concept_cycle.py (first_looks,
#              line_of, lines_of, sides_of), heads/shapes.py, eye/eye.py; numpy.
#  Description:
#    A video look (2-D in time) sees each of its moments through the same three flowers a picture look sees through
#    - the same points across space at every point along time, turned by the look's level in space - with the round
#    window times the time window; as many points as its grid had, so the adapter's width is the grid's. It is read
#    two ways (flower and square) like a picture; sound and a video's record side are read once on their grid. A
#    picture's flower is what it was. Reading many video looks at once gives each what reading it alone gives.
#  User intention (Andrew, 2026-11-23 11:53: "so no. Fix it" - the flower of life was on still pictures only).
#    BUILD_LOG 2211.
# ============================================================================
"""A video's frames are seen through the flower of life, as a picture is."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.concept_cycle import first_looks, line_of, lines_of, sides_of  # noqa: E402
from behemoth_eye.eye.heads.shapes import Shape  # noqa: E402
from behemoth_eye.eye.ladder.flower import offsets, sees_by_flower, unit_points, window  # noqa: E402
from behemoth_eye.eye.ladder.glimpse import _grid, glimpse, glimpse_many  # noqa: E402
from behemoth_eye.eye.ladder.looks import Look, children  # noqa: E402
from behemoth_eye.eye.ladder.two_reads import two_ways  # noqa: E402

VIDEO, PICTURE, SOUND = Shape(2, True), Shape(2, False), Shape(0, True)


def test_each_moment_sees_the_same_flowers_and_the_count_is_the_grid_s():
    points, win = unit_points(VIDEO.retina, True, 1.5)
    across = offsets(VIDEO.retina[:2], 1.5)
    moments = VIDEO.retina[2]
    assert points.shape == (int(np.prod(VIDEO.retina)), 3) and win.shape == (len(points),)
    for k, flower_point in enumerate(across):
        mine = points[k * moments:(k + 1) * moments]
        assert np.array_equal(mine[:, :2], np.repeat(flower_point[None, :], moments, axis=0))
        assert np.array_equal(mine[:, 2], np.arange(moments) - (moments - 1) / 2.0)
    assert np.allclose(win.reshape(len(across), moments)[:, 0] / win.reshape(len(across), moments)[0, 0],
                       window(VIDEO.retina[:2], across) / window(VIDEO.retina[:2], across)[0])


def test_a_video_look_is_placed_and_turned_by_its_level_in_space():
    look = Look("data", 0, (5.0, 6.0, 2.0), (2.0, 2.0, 1.0), 0)
    points, _ = _grid(look, VIDEO, flower=True)
    unit, _ = unit_points(VIDEO.retina, True, 1.0)
    assert np.allclose(points, np.array([5.0, 6.0, 2.0]) + unit * np.array([2.0, 2.0, 1.0]))
    square, _ = _grid(look, VIDEO, flower=False)
    assert square.shape == points.shape and not np.allclose(np.sort(square[:, 0]), np.sort(points[:, 0]))


def test_a_picture_s_flower_is_what_it_was():
    look = Look("data", 0, (9.0, 7.0), (3.0, 1.5), 0)
    points, win = _grid(look, PICTURE, flower=True)
    unit = offsets(PICTURE.retina, float(np.mean(np.log2([3.0, 1.5]))))
    assert np.array_equal(points, np.array([9.0, 7.0]) + unit * np.array([3.0, 1.5]))
    assert np.array_equal(win, window(PICTURE.retina, unit))


def test_video_is_read_two_ways_and_sound_once():
    assert sees_by_flower("video") and sees_by_flower("picture") and not sees_by_flower("sound samples")
    assert two_ways("video", VIDEO) and two_ways("picture", PICTURE)
    assert not two_ways("sound samples", SOUND) and not two_ways("video", Shape(1, False))


def _video_sides(seed: int):
    """Intention: a small random video's sides, with every look down to a couple of thousand."""
    eye = Eye(slots=4, device="cpu")
    rng = np.random.default_rng(seed)
    taken = eye.heads.take("video", rng.integers(0, 255, (3, 12, 10, 5), dtype=np.uint8), Metadata("video"))
    sides = sides_of(taken)
    looks, every = first_looks(sides), []
    while looks and len(every) < 2000:
        every += looks
        nxt = []
        for look in looks:
            side = sides[look.side]
            nxt += children(look, side.shape, side.ladder.most_rungs(look.channel))
        looks = nxt
    rng.shuffle(every)
    return sides, every


def test_reading_many_video_looks_is_reading_each_alone():
    sides, every = _video_sides(3)
    data = sides["data"]
    mine = [look for look in every if look.side == "data"]
    assert data.shape.space == 2 and data.shape.timed
    many = glimpse_many(data.levels, data.ladder.rung, mine, data.shape, flower=True)
    for k, look in enumerate(mine):
        assert np.array_equal(many[k], glimpse(data.levels, data.ladder.rung, look, data.shape, flower=True))
    rows = lines_of(data, mine[:50])
    for k, look in enumerate(mine[:50]):
        assert np.array_equal(rows[k], line_of(data, look))
    assert len(rows[0]) > 2 * (int(np.prod(data.shape.retina)) + 1)
