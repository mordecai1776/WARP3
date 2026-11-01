# WARP2/warp2/work/side/tests/test_pass_evidence.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_pass_evidence.py
#  Used by   : pytest (warp2/run_tests.py); CHECK_FIXES.bat.
#  Uses      : warp2/work/side/pass_evidence.py.
#  Description: the pass bar as a gradient — ten straight beats pass as before; a step beating more often than not
#    over many lessons passes where a streak never came; a step beating less often than chance is set aside; the
#    measured lens case (271 of 719) is set aside, defocus (127 of 212) is still going (BUILD_LOG 945).
#  User intention (Andrew, 2026-10-29): "figure out what's keeping it from training, or why it's stalling."
# ============================================================================
"""The pass bar, as a gradient."""
from warp2.work.side.pass_evidence import GOING, PASS, SET_ASIDE, PassEvidence, tail_at_least


def test_ten_straight_beats_still_pass_and_fewer_lessons_than_the_streak_are_going():
    judge = PassEvidence(10)
    assert judge.verdict(10, 10) == PASS
    assert judge.verdict(9, 9) == GOING, "never judged on fewer lessons than the streak"
    assert abs(tail_at_least(10, 10) - 0.5 ** 10) < 1e-12


def test_beating_more_often_than_not_over_many_lessons_passes_where_a_streak_never_came():
    judge = PassEvidence(10)
    assert judge.verdict(180, 300) == PASS, "60% over 300 lessons"
    assert judge.verdict(160, 300) == GOING, "53%: not yet shown"


def test_the_measured_cases():
    judge = PassEvidence(10)
    assert judge.verdict(271, 719) == SET_ASIDE, "lens bending at -0.05: the pair does not help here now"
    assert judge.verdict(127, 212) == GOING, "defocus: 60%, still gathering"
    assert judge.verdict(0, 54) == SET_ASIDE, "colour fringing: 0 of 54"


def test_counting_the_rows_of_one_step_at_one_rung():
    rows = [{"kind": "k", "strength": 0.1, "smaller_by": 1, "rung": 3, "off_shown": 0.05, "off_corrected": 0.04, "at": 5.0},
            {"kind": "k", "strength": 0.1, "smaller_by": 1, "rung": 3, "off_shown": 0.05, "off_corrected": 0.06, "at": 6.0},
            {"kind": "k", "strength": 0.1, "smaller_by": 1, "rung": 3, "off_shown": 0.05, "off_corrected": 0.04, "at": 7.0,
             "nothing_to_see": True},
            {"kind": "k", "strength": 0.1, "smaller_by": 1, "rung": 3, "off_shown": 0.05, "off_corrected": 0.04, "at": 8.0,
             "head": "not real"},
            {"kind": "k", "strength": 0.1, "smaller_by": 1, "rung": 3, "off_shown": 0.05, "off_corrected": 0.04, "at": 9.0,
             "learned": False},
            {"kind": "k", "strength": 0.1, "smaller_by": 1, "rung": 2, "off_shown": 0.05, "off_corrected": 0.04, "at": 9.5},
            {"kind": "k", "strength": 0.1, "smaller_by": 1, "rung": 3, "off_shown": 0.05, "off_corrected": 0.04, "at": 1.0}]
    assert PassEvidence.counted(rows, "k", 0.1, 1, 3) == (2, 3)
    assert PassEvidence.counted(rows, "k", 0.1, 1, 3, since=5.5) == (0, 1), "only rows after the step came back"
