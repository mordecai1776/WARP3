# WARP3/warp2/work/side/tests/test_volumes_are_taught_as_change_forms.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_volumes_are_taught_as_change_forms.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/ask/volume_clips.py (VolumeClips, drawn, figures); warp2/work/side/change_form.py (AsChanges);
#              warp2/work/side/media_lessons.py (lessons_of); warp2/work/side/volume_lessons.py (VolumeLessonsStep);
#              warp2/work/side/turns.py (ORDER, FOCUS_FIRST); projects/behemoth_eye/eye (EyeBook, door_count,
#              turn_clock, made_of/array_changes); numpy.
#  Description:
#    The warp's 3-D lessons: the study's 3-D figures drawn as volumes, a figure a label, the last turns held apart;
#    each volume is shown to the Eye as a picture ("picture changes", BUILD_LOG 3037) and comes back to the very point; the
#    step is the warp's own and in its focus; a real turn teaches from the 3-D door only.
#  User intention (Andrew, 2026-12-08 23:47): "We need to set dehydration as a universal input". (2026-12-09 15:01):
#    "Quit leaveing tings not done get it done" (closes 2832.9).
# ============================================================================
from __future__ import annotations

import numpy as np
import pytest

from warp2.ask.volume_clips import VolumeClips, drawn, figures


def test_the_figures_are_drawn_as_volumes_and_listed():
    """Intention: six 3-D figures; each drawn as (1, side, side, side) bytes, the same for the same turn; the taught
    and held lists share no clip."""
    assert set(figures()) == {"tetrahedron", "octahedron", "cube", "icosahedron", "dodecahedron", "sphere"}
    cube = drawn("cube", 3)
    assert cube.dtype == np.uint8 and cube.ndim == 4 and cube.shape[0] == 1 and cube.any()
    assert np.array_equal(cube, drawn("cube", 3)) and not np.array_equal(cube, drawn("cube", 4))
    clips = VolumeClips("unused")
    taught, held = clips.make_list("taught"), clips.make_list("held")
    assert not {row[1] for row in taught} & {row[1] for row in held}
    assert {row[2] for row in held} == set(figures())


def test_a_volume_goes_in_as_its_form_and_comes_back_exactly():
    """Intention: the clip is shown as a PICTURE and is the LAST input, smaller than the raw volume, and the very
    volume comes back from it. What the whole volume is like goes in first, through the web door (BUILD_LOG 3014), so
    a turn with time for one input only still sees something about the whole - that one is not what puts it back."""
    from warp2.work.side.change_form import AsChanges
    volume = drawn("octahedron", 1)
    given = AsChanges("volume").lessons(volume)
    # Intention (BUILD_LOG 3037): the clip goes through the ONE picture door now, and comes back from it whole.
    from projects.behemoth_eye.eye.made_of import picture_changes
    from projects.behemoth_eye.eye.made_of.as_a_picture import AsAPicture
    assert [row[1] for row in given] == ["web", "picture changes"]
    assert len(given[-1][0]) < volume.nbytes
    _picture, how = AsAPicture.shown(volume)
    shown = np.asarray(picture_changes.PictureForm.read(given[-1][0]))
    assert np.array_equal(AsAPicture.back(shown, how), volume)


def test_the_step_is_the_warps_own_and_in_its_focus():
    """Intention: the volume lessons are a step of the warp, taught as their own change part."""
    from warp2.work.side.media_lessons import lessons_of
    from warp2.work.side.turns import FOCUS_FIRST, ORDER
    from warp2.work.side.volume_lessons import VolumeLessonsStep
    made = lessons_of("volume", "state-that-is-not-read-here")
    assert made.part == "volumes: solids as changes" and made.as_changes and made.modality == "volume"
    assert VolumeLessonsStep in ORDER and VolumeLessonsStep.learning and "learn_volumes" in FOCUS_FIRST


def test_a_real_turn_teaches_from_the_3d_door_only(tmp_path):
    """Intention: a turn of volume lessons on a real Eye - the door sees only "picture changes", and each figure is
    the Eye's own concept."""
    pytest.importorskip("torch")
    from projects.behemoth_eye.eye import door_count
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    from warp2.work.side.media_lessons import lessons_of
    state = tmp_path / "state"
    book = EyeBook(state, device="cpu")
    with turn(90.0):
        said = lessons_of("volume", state).body(book)
    assert said["taught"] >= 1 and said["form"] == "change forms through the door" and said["classes"] == 6
    home = state / "models" / "eye"
    kept, fresh = door_count.read(home), book.warp.door.fresh
    assert kept["dehydrated"].get("picture changes", 0) + fresh["dehydrated"].get("picture changes", 0) > 0
    assert not kept["not_dehydrated"] and not fresh["not_dehydrated"]
    assert any(name.startswith("volumes: solids as changes: ") for name in book.warp.eye.concepts.pairs)
