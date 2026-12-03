# WARP3/warp2/work/side/tests/test_each_kind_keeps_its_own_size_rung.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_each_kind_keeps_its_own_size_rung.py
#  Used by   : pytest (RUN_TESTS.bat, CHECK_FIXES.bat).
#  Uses      : warp2/work/side/true_image_choice.py; (stdlib) types.
#  Description:
#    Each kind keeps its own size rung and pass streak with its place
#    (BUILD_LOG 1072): a climb one kind earned is not handed to the next
#    kind chosen, and comes back when that kind is chosen again; an old
#    file's one rung stays with the kind it belonged to.
#  User intention (Andrew, 2026-10-29): each kind keeps its own place — the
#    ladder orders sizes and strengths within a kind and never gates the
#    kinds behind it.
# ============================================================================
"""Tests that each kind of error keeps its own size rung and streak."""
from __future__ import annotations

from types import SimpleNamespace

from warp2.work.side.true_image_choice import KindChoice

KINDS = ("lens bending", "defocus blur", "colour fringing", "vignetting")


def _kept():
    """Intention: a stand-in for WellPlace — a place is its plain row."""
    return SimpleNamespace(place_of=lambda row: SimpleNamespace(**{k: row[k] for k in
                                                                   ("kind", "size", "strength", "frames", "passed")}),
                           kept_of=lambda p: dict(vars(p)))


def _place(kind, strength=0):
    """Intention: a kept place row of the kind at its index."""
    return {"kind": KINDS.index(kind), "size": 0, "strength": strength, "frames": 0, "passed": []}


def test_a_climb_one_kind_earned_stays_with_it():
    """Intention: lens bending climbed to rung 2 (streak 5); defocus blur is chosen next and starts at its own rung,
    climbs to 1; lens bending chosen again is back at rung 2, streak 5."""
    kept, choice = _kept(), KindChoice(KINDS)
    progress = {"place": _place("lens bending"), "rung": 0, "streak": 0,
                "places": {"lens bending": _place("lens bending"), "defocus blur": _place("defocus blur")}}
    place = choice.place_for(progress, "lens bending", kept)
    progress["rung"], progress["streak"] = 2, 5
    choice.keep(progress, place, kept)
    place = choice.place_for(progress, "defocus blur", kept)
    assert (progress["rung"], progress["streak"]) == (0, 0), "another kind does not inherit the climb"
    progress["rung"], progress["streak"] = 1, 3
    choice.keep(progress, place, kept)
    choice.place_for(progress, "lens bending", kept)
    assert (progress["rung"], progress["streak"]) == (2, 5), "the kind's own climb comes back"
    assert progress["places"]["defocus blur"]["rung"] == 1 and progress["places"]["defocus blur"]["streak"] == 3


def test_an_old_files_one_rung_stays_with_the_kind_it_was():
    """Intention: a file from before keeps one rung; it is the kind of the place kept last — the others start small."""
    kept, choice = _kept(), KindChoice(KINDS)
    progress = {"place": _place("defocus blur"), "rung": 2, "streak": 4,
                "places": {"lens bending": _place("lens bending"), "defocus blur": _place("defocus blur")}}
    choice.place_for(progress, "defocus blur", kept)
    assert (progress["rung"], progress["streak"]) == (2, 4)
    progress = {"place": _place("defocus blur"), "rung": 2, "streak": 4,
                "places": {"lens bending": _place("lens bending"), "defocus blur": _place("defocus blur")}}
    choice.place_for(progress, "lens bending", kept)
    assert (progress["rung"], progress["streak"]) == (0, 0)
