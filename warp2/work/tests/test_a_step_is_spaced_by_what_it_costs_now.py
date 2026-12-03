# WARP3/warp2/work/tests/test_a_step_is_spaced_by_what_it_costs_now.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_a_step_is_spaced_by_what_it_costs_now.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/record/deadline.py (Deadlines.recent), warp2/work/cadence.py (Cadence.wait).
#  Description:
#    BUILD_LOG 2501. practice_centering's turn was cut from about an hour to about eight minutes, but its timing
#    record's mean (weight floored at a twentieth) still said 2,098 s after two short turns, so the cadence spaced it
#    11.7 h apart and a picture round took days. The spacing now follows what a turn costs now.
#  User intention (Andrew, 2026-09-11):
#    "adjust what fires by how much time it takes" - by what it takes, not by what it once took.
# ============================================================================
from __future__ import annotations

import json

from warp2.record.deadline import Deadlines
from warp2.work.cadence import Cadence

OLD_ROW = {"n": 2231, "mean": 2098.548385552837, "spread": 1119.691571270535, "max": 10486.5}


def _book(tmp_path, row=None):
    path = tmp_path / "deadlines.json"
    path.write_text(json.dumps({"practice_centering": dict(row or OLD_ROW)}), encoding="utf-8")
    return Deadlines(path)


def test_a_step_whose_turn_got_short_is_spaced_short_within_a_few_turns(tmp_path):
    """Intention: the live record, then three turns of 454-539 s: the wait falls under four hours (old code: 10.8 h)."""
    book = _book(tmp_path)
    for seconds in (539.2, 454.0, 500.0):
        book.observe("practice_centering", seconds)
    wait = Cadence(book, share=0.05).wait("practice_centering")
    assert wait < 4 * 3600, wait


def test_the_whole_history_cost_is_left_as_it_was(tmp_path):
    """Intention: `cost` still answers from the whole history (it decides isolation, not spacing)."""
    book = _book(tmp_path)
    book.observe("practice_centering", 500.0)
    assert book.cost("practice_centering")["seconds"] > 1900
    assert book.recent("practice_centering")["seconds"] < 1400


def test_a_row_saved_before_the_recent_cost_answers_with_its_mean(tmp_path):
    """Intention: nothing moves until the step runs again - an old row's spacing is exactly what it was."""
    book = _book(tmp_path)
    assert book.recent("practice_centering")["seconds"] == book.cost("practice_centering")["seconds"]
    assert Cadence(book, share=0.05).wait("practice_centering") == OLD_ROW["mean"] / 0.05


def test_the_recent_cost_survives_a_save(tmp_path):
    """Intention: kept in the file, so a restart does not put the old spacing back."""
    book = _book(tmp_path)
    book.observe("practice_centering", 450.0)
    book.save()
    again = Deadlines(tmp_path / "deadlines.json")
    assert again.recent("practice_centering")["seconds"] == book.recent("practice_centering")["seconds"]


def test_an_unmeasured_step_is_still_unmeasured(tmp_path):
    """Intention: fewer than three runs is not a measure, for the recent cost as for the mean."""
    book = Deadlines(tmp_path / "deadlines.json")
    book.observe("new_step", 10.0)
    assert book.recent("new_step")["basis"] == "unmeasured"
