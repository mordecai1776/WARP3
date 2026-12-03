# WARP3/warp2/graph_play/tests/test_a_right_answer_is_scored_right_however_its_name_is_marked.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/graph_play/tests/test_a_right_answer_is_scored_right_however_its_name_is_marked.py
#  Used by   : pytest, CHECK_FIXES.bat.
#  Uses      : warp2/graph_play/play.py (f1, plain_name).
#  Description:
#    A graph-play answer that names the right thing is scored right even when
#    the name carries marks that are not part of it: a leading colon or
#    space (names made from ids like "x::_journal"), wrapping quotes, a space
#    after a dot. A wrong name is still wrong. Fails on the old f1: these
#    were scored 0 (BUILD_LOG 2445; 35 right tries of 69 in rounds.jsonl).
#  User intention (Andrew, 2026-10-16): get everything in working order;
#    (2026-10-28) "Evolve on graph ... just get it all in there".
# ============================================================================
"""Tests that a right graph-play answer is scored right however its name is marked."""
from __future__ import annotations

from warp2.graph_play.play import f1, plain_name


def test_a_leading_colon_or_space_does_not_make_a_right_answer_wrong():
    """Intention: ':journal' and 'journal' answer ': journal'; seen in the kept rounds."""
    assert f1([":journal"], [": journal"]) == 1.0
    assert f1(["journal"], [": journal"]) == 1.0
    assert f1(["Evidence.get", "Journal.append"], [":Evidence.get", ":Journal.append"]) == 1.0


def test_wrapping_quotes_and_a_space_after_a_dot_are_not_the_name():
    """Intention: "':look'" answers ':look'; 'Evidence.raw' answers ':Evidence. raw'."""
    assert f1(["':look'"], [":look"]) == 1.0
    assert f1(["Evidence.raw"], [":Evidence. raw"]) == 1.0
    assert plain_name("  ': Journal. last entry'  ") == "journal.last entry"


def test_a_wrong_name_is_still_wrong_and_part_right_is_part():
    """Intention: the matching is no looser than the marks: other names stay wrong, half right stays half."""
    assert f1(["Fleet.standing"], [":asked as"]) == 0.0
    assert abs(f1([":gate", ":other"], [": gate"]) - 2 / 3) < 1e-9
    assert f1([], [":x"]) == 0.0
