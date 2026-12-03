# WARP3/warp2/work/side/tests/test_each_overrun_line_says_if_it_was_the_tight_test.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_each_overrun_line_says_if_it_was_the_tight_test.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/true_image_lessons.py (GuaranteedOverrun,
#              ReadBudget).
#  Description:
#    Every guaranteed frame's overrun line carries tight_test True or False
#    as a field of its own, so one overrun history can hold natural and
#    tight-test lines together and a count can filter them apart, even
#    after a line is lifted out of its reading.
#  User intention: Andrew: "keep everything"; "temperatures not bars".
#    Muse-1127 (its view): same list, labelled "in the record itself".
#    BUILD_LOG 1146.
# ============================================================================
from __future__ import annotations

from warp2.work.side.true_image_lessons import GuaranteedOverrun, ReadBudget


def _lines():
    """Intention: the two guaranteed frames' lines, one over and one that fit."""
    return [GuaranteedOverrun.line("held", "held-apart", 0.0), GuaranteedOverrun.line("b1", "beside", 0.3)]


def test_a_tight_test_reading_labels_every_line():
    """Intention: when the time was cut on purpose, every line says tight_test True."""
    out = GuaranteedOverrun.filed({"said": "x"}, _lines(), ReadBudget(1.0), tight_test=True)
    assert [x["tight_test"] for x in out["guaranteed_over_budget"]] == [True, True]


def test_a_natural_reading_labels_every_line_false():
    """Intention: a normal turn's lines say tight_test False, not nothing, so a filter never guesses."""
    out = GuaranteedOverrun.filed({"said": "x"}, _lines(), ReadBudget(1.0))
    assert [x["tight_test"] for x in out["guaranteed_over_budget"]] == [False, False]


def test_one_history_filters_natural_from_tight():
    """Intention: lines from both kinds of reading kept in one list can be counted apart by the field alone."""
    history = (GuaranteedOverrun.filed({"said": ""}, _lines(), ReadBudget(1.0))["guaranteed_over_budget"]
               + GuaranteedOverrun.filed({"said": ""}, _lines(), ReadBudget(1.0), True)["guaranteed_over_budget"])
    natural = [x for x in history if not x["tight_test"] and x["over_seconds"]]
    tight = [x for x in history if x["tight_test"] and x["over_seconds"]]
    assert len(natural) == 1 and len(tight) == 1
