# WARP2/warp2/store/tests/test_a_view_read_survives_one_disk_error.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/tests/test_a_view_read_survives_one_disk_error.py
#  Used by   : CHECK_FIXES.bat; the test suite.
#  Uses      : warp2/store/projection.py (Projection, ViewReopen).
#  Description:
#    A read of the store view that meets SQLite's "disk I/O error" once reopens
#    the connection and reads again; a second failure, or any other error, is
#    raised plainly (BUILD_LOG 1476).
#  User intention (Andrew, 2026-08-27):
#    "Projection — rebuildable from the record." A copy that can be rebuilt
#    should not throw away half an hour of work over one bad read.
# ============================================================================
import sqlite3

import pytest

from warp2.store.projection import Projection


class FailingDb:
    """Intention: a stand-in connection that fails its first `times` executes, then passes to the real one."""

    def __init__(self, real, times, message="disk I/O error"):
        self.real, self.times, self.message, self.closed = real, times, message, False

    def execute(self, *args):
        if self.times > 0:
            self.times -= 1
            raise sqlite3.OperationalError(self.message)
        return self.real.execute(*args)

    def close(self):
        self.closed = True
        self.real.close()


def _view(tmp_path):
    view = Projection(tmp_path / "view.sqlite")
    view.db.execute("INSERT OR REPLACE INTO meta(name, value) VALUES('probe', 'yes')")
    view.db.commit()
    return view


def test_query_reopens_once_on_disk_error(tmp_path):
    view = _view(tmp_path)
    bad = FailingDb(view.db, 1)
    view.db = bad
    rows = view.query("SELECT value FROM meta WHERE name='probe'")
    assert rows == [{"value": "yes"}]
    assert bad.closed and view.db is not bad


def test_one_and_rows_reopen_too(tmp_path):
    view = _view(tmp_path)
    view.db = FailingDb(view.db, 1)
    assert view.one("SELECT value FROM meta WHERE name='probe'") == {"value": "yes"}
    view.db = FailingDb(view.db, 1)
    assert view.rows("SELECT value FROM meta WHERE name='probe'") == [("yes",)]


def test_two_disk_errors_are_raised_not_looped(tmp_path):
    view = _view(tmp_path)
    failing = FailingDb(view.db, 1)
    view.db = failing
    original_connect = view._connect

    def connect_bad():
        original_connect()
        view.db = FailingDb(view.db, 5)
    view._connect = connect_bad
    with pytest.raises(sqlite3.OperationalError, match="disk I/O"):
        view.query("SELECT 1")


def test_other_errors_are_not_retried(tmp_path):
    view = _view(tmp_path)
    bad = FailingDb(view.db, 1, message="no such table: nope")
    view.db = bad
    with pytest.raises(sqlite3.OperationalError, match="no such table"):
        view.query("SELECT 1")
    assert not bad.closed
