# WARP3/warp2/corpus/tests/test_a_single_row_that_fits_is_useful_progress.py
#
# Pathway: warp2/corpus/tests/test_a_single_row_that_fits_is_useful_progress.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: warp2/corpus/convert/webs.py.
# Description: a measured turn that holds one row makes progress without an arbitrary row floor.
# User intention: work adapts to available room and time rather than waiting for a fixed batch size.
from warp2.corpus.convert import webs


def test_one_row_that_fits_is_not_refused_by_an_arbitrary_batch_floor(monkeypatch):
    """Intention: use the unmodified production floor; a whole row fits, then no whole row fits."""
    monkeypatch.setattr(webs.time, "monotonic", lambda: 100.0)
    measured = {"row_seconds": {"table": 1.0}}
    assert webs._rows_that_fit(100.0 + webs.ROOM, measured, "table") == 1
    assert webs._rows_that_fit(100.0 + webs.ROOM / 2, measured, "table") == 0
