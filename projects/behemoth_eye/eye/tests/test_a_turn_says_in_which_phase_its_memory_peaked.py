# WARP3/projects/behemoth_eye/eye/tests/test_a_turn_says_in_which_phase_its_memory_peaked.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_turn_says_in_which_phase_its_memory_peaked.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : projects/behemoth_eye/eye/phase_peaks.py (PhasePeaks - BUILD_LOG 2914),
#              warp2/work/side/media_lessons.py (MediaLessons.body, a sound turn: needs torch), numpy.
#  Description:
#    A media lesson turn's receipt says how much each of its phases raised the process's memory high, and which
#    phase raised it most - so the 34 GB / 38.5 GB peaks of learn_sounds / learn_pictures (journal 26497, 26501)
#    can be put on one piece. Where no peak can be read, the receipt says None, not a made-up number.
#  User intention (Andrew): "should not ever have to pause for ram".
# ============================================================================
from __future__ import annotations

import pytest

# BUILD_LOG 2915: test_a_climb_under_an_old_high_is_still_named added (Muse 3707).
# BUILD_LOG 2916: test_each_clip_says_its_own_memory and the sound-turn check of it added (Muse 3710).

from projects.behemoth_eye.eye.phase_peaks import PhasePeaks


def test_each_phase_owns_the_rise_of_the_high_inside_it():
    """Intention: the high only rises; what it rose by between two changes belongs to the phase that ran."""
    readings = iter([1000, 1500, 1500, 9000, 9100])
    peaks = PhasePeaks("ready", read=lambda: next(readings))
    for phase in ("looking", "held", "saving", "done"):
        peaks.into(phase)
    said = peaks.said()
    assert said["rose_mb"] == {"ready": 500, "looking": 0, "held": 7500, "saving": 100}
    assert said["at_start_mb"] == 1000 and said["peak_mb"] == 9100 and said["most_in"] == "held"


def test_no_reading_is_unknown_never_a_number():
    """Intention: a system that cannot say its peak gives None and no phase is blamed."""
    peaks = PhasePeaks("ready", read=lambda: None, read_now=lambda: None)
    peaks.into("looking")
    assert peaks.said() == {"rose_mb": {}, "at_start_mb": None, "peak_mb": None, "most_in": None,
                            "now_mb": {}, "climbed_mb": {}, "most_climbed_in": None}


def test_a_climb_under_an_old_high_is_still_named():
    """Intention (BUILD_LOG 2915, Muse 3707): fails on the old code. Saving climbs 6 GB but stays under the 9 GB high
    set while looking, so the high blames looking alone; the current commit names saving's climb, and that it fell
    back after (a working copy, not held)."""
    highs = iter([9000, 9000, 9000, 9000])
    nows = iter([2000, 8000, 3000, 9000, 3500])
    peaks = PhasePeaks("looking", read=lambda: next(highs), read_now=lambda: next(nows))
    for phase in ("growing", "saving", "done"):
        peaks.into(phase)
    said = peaks.said()
    assert said["rose_mb"] == {"looking": 0, "growing": 0, "saving": 0}
    assert said["now_mb"] == {"looking": [2000, 8000], "growing": [8000, 3000], "saving": [3000, 9000]}
    assert said["climbed_mb"] == {"looking": 6000, "growing": -5000, "saving": 6000}
    assert said["most_climbed_in"] in ("looking", "saving")


def test_a_sound_turn_puts_its_peaks_by_phase_on_its_receipt(tmp_path):
    """Intention: fails on the old code (no "peak_by_phase"); every phase the seconds clock names is a phase the
    peaks were told about, so the two split the turn at the same places."""
    pytest.importorskip("torch")
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    from warp2.work.side.media_lessons import MediaLessons
    from warp2.work.side.tests.test_sound_lessons_are_taught_as_web_tags_through_the_door import _clips
    state = tmp_path / "state"
    book = EyeBook(state, device="cpu")
    with turn(60.0):
        said = MediaLessons(state, _clips(state), "sounds: esc50 as web tags", "sound samples",
                            "progress_web_tags.json", as_web_tags=True).body(book)
    peaks = said["peak_by_phase"]
    assert set(peaks) == {"rose_mb", "at_start_mb", "peak_mb", "most_in", "now_mb", "climbed_mb", "most_climbed_in"}
    if peaks["peak_mb"] is not None:
        assert set(peaks["rose_mb"]) == set(said["phases"]) - {"done"}


def test_each_clip_says_its_own_memory():
    """Intention (BUILD_LOG 2916, Muse 3710): fails on the old code (no ClipMemory). One clip's line: commit at start
    and end, what it kept, how much the high rose in it, and its size; unknown readings stay None."""
    import numpy as np
    from projects.behemoth_eye.eye.phase_peaks import ClipMemory
    nows, highs = iter([2000, 2600]), iter([9000, 9400])
    clip = ClipMemory(read=lambda: next(highs), read_now=lambda: next(nows))
    clip.start()
    line = clip.end([(np.zeros(2 ** 18, dtype=np.float32), "sound samples")])
    assert line == {"mb_start": 2000, "mb_end": 2600, "kept_mb": 600, "high_rose_mb": 400, "size_mb": 1.0}
    blind = ClipMemory(read=lambda: None, read_now=lambda: None)
    blind.start()
    assert blind.end(object()) == {"mb_start": None, "mb_end": None, "kept_mb": None, "high_rose_mb": None,
                                   "size_mb": None}


def test_a_sound_turn_puts_a_memory_line_on_each_clip(tmp_path):
    """Intention (BUILD_LOG 2916): fails on the old code - every "looked" line of a turn carries its clip's memory."""
    pytest.importorskip("torch")
    from projects.behemoth_eye.eye.turn_clock import turn
    from projects.behemoth_eye.eye.warp_eye import EyeBook
    from warp2.work.side.media_lessons import MediaLessons
    from warp2.work.side.tests.test_sound_lessons_are_taught_as_web_tags_through_the_door import _clips
    state = tmp_path / "state"
    book = EyeBook(state, device="cpu")
    with turn(60.0):
        said = MediaLessons(state, _clips(state), "sounds: esc50 as web tags", "sound samples",
                            "progress_web_tags.json", as_web_tags=True).body(book)
    assert said["looked"]
    for line in said["looked"]:
        assert set(line["memory"]) == {"mb_start", "mb_end", "kept_mb", "high_rose_mb", "size_mb"}
