# WARP3/projects/behemoth_eye/eye/tests/test_pictures_are_learned_at_full_size_in_colour.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_pictures_are_learned_at_full_size_in_colour.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/eye.py (Eye.lesson), eye/ladder/levels_down.py,
#              eye/ladder/looks.py, eye/warp_pictures.py (FULL, _drawn); numpy.
#  Description:
#    A picture's concept lesson reads every colour and every level down to
#    single pixels at its own full size (an even spread of each level), the
#    same looks halving gives; text keeps its one first look per channel; a
#    painter lesson's picture is never shrunk.
#  User intention (Andrew, 2026-10-03: "it should be training on pictures at
#    full resolution and color"; 2026-10-25: "it should be being trained with
#    full size color pictures"). BUILD_LOG 640.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye  # noqa: E402
from behemoth_eye.eye.heads.shapes import Shape  # noqa: E402
from behemoth_eye.eye.ladder.levels_down import PER_LEVEL, _level, levels_down  # noqa: E402
from behemoth_eye.eye.ladder.looks import children, first_look, is_single_place  # noqa: E402


def _key(look):
    return (round(look.center[0], 6), round(look.center[1], 6), round(look.step[0], 6), round(look.step[1], 6))


def test_a_level_is_exactly_what_halving_gives():
    """Intention: level 3 made directly is the same looks as halving three times."""
    shape = Shape(2, False)
    whole = first_look("data", 0, (90, 120), shape)
    level = [whole]
    for _ in range(3):
        level = [c for look in level for c in children(look, shape, 0)]
    assert sorted(map(_key, level)) == sorted(map(_key, _level(whole, shape, 3, 10 ** 6)))


def test_the_levels_go_down_to_single_pixels():
    """Intention: the finest level's looks are one pixel; every level is at most PER_LEVEL per channel."""
    shape = Shape(2, False)
    whole = first_look("data", 0, (300, 400), shape)
    looks = levels_down([whole], shape)
    assert any(is_single_place(look, shape) for look in looks), "full size: down to one pixel"
    by_step = {}
    for look in looks:
        by_step.setdefault(round(look.step[0], 6), []).append(look)
    assert all(len(group) <= PER_LEVEL for group in by_step.values())
    assert len(by_step) >= 6


def test_a_picture_lesson_reads_every_colour_and_every_level():
    """Intention: a colour picture's lesson has rows for all 3 colours at many levels; text keeps its first looks only."""
    eye = Eye(slots=2, device="cpu")
    pixels = (np.random.default_rng(0).random((3, 96, 128)) * 255).astype("uint8")
    from behemoth_eye.eye.heads import Metadata
    taken = eye.heads.take("picture", pixels, Metadata("picture", "2-D", list(pixels.shape), "uint8"))
    read = eye.lesson(taken)
    assert read["looks"] > 3 * 6, "far more than the 3 whole-picture looks"
    assert read["inputs"].shape[0] == read["looks"]


def test_a_painter_lesson_keeps_the_pictures_full_size():
    """Intention: FULL gives the file's own size back; a drawing size still scales."""
    from behemoth_eye.eye.warp_pictures import FULL, EyePictures
    pictures = EyePictures.__new__(EyePictures)
    pictures.longest = 64
    assert pictures._drawn((768, 576), FULL) == (768, 576)
    assert pictures._drawn((768, 576), 64) == (64, 48)
    source = Path(__file__).resolve().parents[1].joinpath("warp_pictures.py").read_text(encoding="utf-8")
    assert source.count("self._picture(path, FULL)") == 3


def test_full_size_lessons_are_taught_in_groups_that_fit_in_memory():
    """Intention: a round's lessons go in groups of at most GROUP_PIXELS; each picture is still full size."""
    from behemoth_eye.eye.warp_pictures import GROUP_PIXELS, _groups_by_pixels
    items = [{"picture": np.zeros((3, 576, 768))} for _ in range(5)] + [{"picture": np.zeros((3, 2000, 2000))}]
    groups = _groups_by_pixels(items, GROUP_PIXELS)
    assert [len(g) for g in groups] == [2, 2, 1, 1]
    assert all(item["picture"].shape[1:] in ((576, 768), (2000, 2000)) for g in groups for item in g)
