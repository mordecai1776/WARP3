# WARP3/warp2/room/tests/test_the_owed_program_shows_its_chain.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_owed_program_shows_its_chain.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/background_room.py (OutsideLook.chain, who).
#  Description:
#    The program the owed room is kept for is filed with the whole chain of its
#    parents, each with pid, name and start time, up to the top (Muse 3648,
#    BUILD_LOG 2902). A step that cannot be read is filed with None and the walk
#    stops there; a "parent" that started after its child is a reused pid and
#    stops the walk too. Fails on the old code: there was no chain.
#  User intention (Andrew, 2026-11-09 17:45): "get it to be adaptive to what it
#    has access to." Being adaptive needs the reason a step did not start.
# ============================================================================
from __future__ import annotations

from warp2.work.background_room import OutsideLook


class _P:
    """Intention: one process with a name and a start time; None start means unreadable."""

    def __init__(self, name, started):
        """Intention: stand-in __init__ for the test - answers as a real process would."""
        self._name, self._started = name, started

    def name(self):
        """Intention: stand-in name for the test - answers as a real process would."""
        return self._name

    def create_time(self):
        """Intention: stand-in create_time for the test - answers as a real process would."""
        if self._started is None:
            raise PermissionError("denied")
        return self._started


def _opener(table):
    """Intention: psutil.Process stand-in over a small table; a missing pid is gone."""
    def open_proc(pid):
        """Intention: stand-in open_proc for the test - answers as a real process would."""
        if pid not in table:
            raise LookupError("gone")
        return table[pid]
    return open_proc


def test_the_chain_walks_up_to_the_top():
    """Intention: program -> python -> runner -> top, each with name and start time, from one parent map."""
    table = {30: _P("photo.exe", 300.0), 20: _P("python.exe", 200.0), 10: _P("WARP3.bat", 100.0)}
    steps = OutsideLook.chain(30, parents={30: 20, 20: 10, 10: 0}, open_proc=_opener(table))
    assert [s["pid"] for s in steps] == [30, 20, 10]
    assert [s["name"] for s in steps] == ["photo.exe", "python.exe", "WARP3.bat"]
    assert all(s["started"] for s in steps)


def test_an_unreadable_step_is_none_and_the_walk_stops():
    """Intention: the gap is filed as None, never jumped over."""
    table = {30: _P("photo.exe", 300.0), 20: _P("hidden.exe", None), 10: _P("WARP3.bat", 100.0)}
    steps = OutsideLook.chain(30, parents={30: 20, 20: 10}, open_proc=_opener(table))
    assert steps[-1] == {"pid": 20, "name": None, "started": None}
    assert len(steps) == 2


def test_a_parent_younger_than_its_child_is_a_reused_pid():
    """Intention: the pid of a dead parent taken by a newer program is not the parent."""
    table = {30: _P("photo.exe", 300.0), 20: _P("new.exe", 999.0)}
    steps = OutsideLook.chain(30, parents={30: 20}, open_proc=_opener(table))
    assert steps[-1] == {"pid": 20, "name": None, "started": None}


def test_who_carries_the_chain():
    """Intention: who() files the chain beside pid, parent and start."""
    class _Proc:
        """Intention: stand-in _Proc for the test - answers as the real part would."""
        pid = 0

        def ppid(self):
            """Intention: stand-in ppid for the test - answers as a real process would."""
            return 0

        def parent(self):
            """Intention: stand-in parent for the test - answers as a real process would."""
            return None

        def create_time(self):
            """Intention: stand-in create_time for the test - answers as a real process would."""
            return 0.0
    assert who_has_chain(OutsideLook.who(_Proc()))


def who_has_chain(said):
    """Intention: the chain key is present (empty for pid 0, which has no chain)."""
    return "chain" in said and said["chain"] == []
