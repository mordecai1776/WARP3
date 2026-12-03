# WARP3/warp2/room/tests/test_a_refusal_keeps_the_look_that_refused_it.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_refusal_keeps_the_look_that_refused_it.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/{budget,wait}.py, warp2/record/supervisor.py.
#  Description:
#    A step refused for no room must say the same look that refused it -
#    free, owed, new and what the warp held - beside its measured need, so a
#    nought room is read off the record, not guessed from later host samples
#    (Codex 626, BUILD_LOG 2276). The wait's answer carries that look too.
#  User intention (Andrew, 2026-11-09 17:45): "get it to be adaptive to what it
#    has access to." Being adaptive needs the reason a step did not start.
# ============================================================================
from __future__ import annotations

from warp2.room.budget import Budget
from warp2.room.wait import RoomWait

MB = 2 ** 20


class _Stop:
    """Intention: a stop never raised."""

    def raised(self):
        return False


def _grow():
    """Intention: a body that must never run when the room is refused."""
    raise AssertionError("ran without room")


def test_the_wait_says_the_look_it_decided_on():
    """Intention: free 900, owed 1000 -> no room, and the look is on the answer."""
    wait = RoomWait(Budget(free=lambda: 900 * MB, owed=lambda: 1000 * MB, held=lambda: 50 * MB),
                    sleep=lambda s: None, every=0)
    got = wait.wait_for(4000 * MB, _Stop())
    assert got["room"] == 0
    look = {name: got["reading"][name] for name in ("free", "owed", "held", "new")}
    assert look == {"free": 900 * MB, "owed": 1000 * MB, "held": 50 * MB, "new": 0}


def test_a_refused_step_keeps_free_owed_and_new_beside_its_need(tmp_path):
    """Intention: the refused outcome's memory names the same-call readings, in MB."""
    from warp2.record.deadline import Deadlines
    from warp2.record.supervisor import Supervisor

    class _Full:
        """Intention: a wait that refuses, with its look."""

        def wait_for(self, need, stop):
            return {"room": 0, "need": need, "waited": 5.0, "fits": False, "halted": False,
                    "reading": {"free": 1300 * MB, "owed": 1400 * MB, "held": 2000 * MB, "new": 0}}

    state = tmp_path / "state"
    sup = Supervisor(Deadlines(state / "deadlines.json"), _Stop(), state / "diagnostics", room=_Full())
    got = sup.run("refuse_test", _grow, isolate=True)
    assert got["outcome"] == "refused" and "no room" in got["error"]
    assert got["memory"]["free_mb"] == 1300 and got["memory"]["owed_mb"] == 1400
    assert got["memory"]["new_mb"] == 0 and got["memory"]["held_mb"] == 2000
    assert got["memory"]["room_mb"] == 0 and got["memory"]["fitted"] is False and got["memory"]["waited"] == 5.0
