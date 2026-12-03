# WARP3/warp2/room/tests/test_a_free_of_nought_says_if_it_was_read.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_free_of_nought_says_if_it_was_read.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/{budget,wait}.py, warp2/record/supervisor.py.
#  Description:
#    A free of nought meant two things: no room, or no reading. Each reading
#    now says free_known and free_from, and a refused step carries both, so
#    every nought is told apart (Grok 803 via Muse 2495, BUILD_LOG 2282).
#  User intention (Andrew, 2026-11-09 17:45): "get it to be adaptive to what it
#    has access to." Being adaptive needs to know what could not be read.
# ============================================================================
from __future__ import annotations

from warp2.room import budget as budget_mod
from warp2.room.budget import Budget
from warp2.room.wait import RoomWait

MB = 2 ** 20


class _Stop:
    """Intention: a stop never raised."""

    def raised(self):
        return False


def test_an_unread_free_is_marked_unread_not_none(monkeypatch):
    """Intention: neither RAM nor commit readable -> free 0, free_known False, free_from None."""
    import warp2.work.memory_gate as gate
    monkeypatch.setattr(gate, "free_physical_bytes", lambda: None)
    monkeypatch.setattr(gate, "free_commit_bytes", lambda: None)
    got = Budget(owed=lambda: 0, held=lambda: 0).reading()
    assert got["free"] == 0 and got["free_known"] is False and got["free_from"] is None


def test_a_read_free_names_the_tighter_reserve(monkeypatch):
    """Intention: RAM 5000, commit 300 -> free 300 from commit headroom, known."""
    import warp2.work.memory_gate as gate
    monkeypatch.setattr(gate, "free_physical_bytes", lambda: 5000 * MB)
    monkeypatch.setattr(gate, "free_commit_bytes", lambda: 300 * MB)
    got = Budget(owed=lambda: 0, held=lambda: 0).reading()
    assert got["free"] == 300 * MB and got["free_known"] is True and got["free_from"] == "commit headroom"
    assert budget_mod._free_now() == (300 * MB, "commit headroom")


def test_a_true_nought_is_known(monkeypatch):
    """Intention: a read free of nought is known - it really was none."""
    got = Budget(free=lambda: 0, owed=lambda: 0, held=lambda: 0).reading()
    assert got["free"] == 0 and got["free_known"] is True and got["free_from"] == "given"


def test_a_refusal_says_whether_free_was_read(tmp_path, monkeypatch):
    """Intention: an unread free reaches the refused step's memory as free_known False."""
    import warp2.work.memory_gate as gate
    from warp2.record.deadline import Deadlines
    from warp2.record.supervisor import Supervisor
    monkeypatch.setattr(gate, "free_physical_bytes", lambda: None)
    monkeypatch.setattr(gate, "free_commit_bytes", lambda: None)
    wait = RoomWait(Budget(owed=lambda: 100 * MB, held=lambda: 0), sleep=lambda s: None, every=0)
    state = tmp_path / "state"
    sup = Supervisor(Deadlines(state / "deadlines.json"), _Stop(), state / "diagnostics", room=wait)

    def _grow():
        raise AssertionError("ran without room")

    got = sup.run("unread_free_test", _grow, isolate=True)
    assert got["outcome"] == "refused"
    assert got["memory"]["free_mb"] == 0 and got["memory"]["free_known"] is False
    assert got["memory"]["free_from"] is None
