# WARP3/warp2/work/side/tests/test_size_that_fits.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_size_that_fits.py
#  Used by   : pytest (warp2/run_tests.py); CHECK_FIXES.bat.
#  Uses      : warp2/work/side/size_that_fits.py.
#  Description: the ladder's top is the biggest rung whose measured lesson cost fits a turn; an unmeasured rung fits;
#    the saved rung is lowered to one that fits (BUILD_LOG 954).
#  User intention (Andrew, 2026-10-29): "We need to work with what we have here ... we have to deal with what we have
#    until we can fit it in."
# ============================================================================
"""The rung the machine can train at."""
from warp2.work.side.size_that_fits import SizeThatFits


def _rows(rung, seconds, n=5):
    return [{"why": "lesson", "rung": rung, "seconds": {"pair": seconds, "activation": 0.1}} for _ in range(n)]


def test_the_top_is_the_biggest_rung_whose_lessons_fit_the_turn():
    judge = SizeThatFits(turn_seconds=600.0, lessons_needed=10)
    rows = _rows(0, 2.0) + _rows(1, 5.0) + _rows(2, 20.0) + _rows(3, 200.0)
    assert judge.fits(rows, 2) and not judge.fits(rows, 3), "ten lessons at 200 s do not fit 600 s"
    assert judge.rung_for(rows, saved_rung=3, top_rung=3) == 2, "the saved rung is lowered to one that fits"
    assert judge.is_top(rows, 2, 3) and not judge.is_top(rows, 1, 3)
    assert judge.is_top(rows, 3, 3), "the last rung is the top when it is reached"


def test_an_unmeasured_rung_fits_and_readings_count_against_the_turn():
    judge = SizeThatFits(turn_seconds=600.0, lessons_needed=10)
    assert judge.fits([], 3), "nothing measured: fits, and is measured by being taught"
    rows = _rows(2, 20.0)
    assert judge.fits(rows, 2, read_seconds=100.0) and not judge.fits(rows, 2, read_seconds=500.0)
    assert judge.rung_for(_rows(1, 100.0), saved_rung=1, top_rung=3) == 0, "rung 0 is never lowered further"
    assert SizeThatFits.cost_at(rows, 2) == 20.1 and SizeThatFits.cost_at(rows, 0) is None
    assert SizeThatFits(0.0, 10).fits(_rows(3, 1000.0), 3), "a turn with no set time has no ground to refuse"
