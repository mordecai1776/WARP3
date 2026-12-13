# WARP3/warp2/room/tests/test_a_refusal_says_whom_the_owed_room_is_for.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_a_refusal_says_whom_the_owed_room_is_for.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/background_room.py, warp2/room/{budget,wait}.py,
#              warp2/record/supervisor.py.
#  Description:
#    The room owed to the rest of the machine says whom it is kept for: the
#    program, the most it was seen to hold, and what it holds now (owed is
#    most less now). Ten refusals on 2026-12-12 carried owed 3102-6236 MB and
#    named no program (Muse 3640, BUILD_LOG 2900). Fails on the old code: no
#    owed_to anywhere.
#  User intention (Andrew, 2026-11-09 17:45): "get it to be adaptive to what it
#    has access to." Being adaptive needs the reason a step did not start.
# ============================================================================
from __future__ import annotations

from warp2.room.budget import Budget
from warp2.room.wait import RoomWait

MB = 2 ** 20


class _Look:
    """Intention: a machine with one outside program, 1 GB now."""

    def largest(self):
        """Intention: stand-in largest for the test - answers as the real part would."""
        return 1024 * MB, "Game.exe"

    @staticmethod
    def free():
        """Intention: stand-in free for the test - answers as the real part would."""
        return 2000 * MB, 16000 * MB


class _Stop:
    """Intention: a stop never raised."""

    def raised(self):
        """Intention: stand-in raised for the test - answers as the real part would."""
        return False


def _room():
    """Intention: a room that once saw Game.exe at 7 GB and now sees it at 1 GB."""
    from warp2.work.background_room import BackgroundRoom
    room = BackgroundRoom(None, look=_Look())
    room.peaks["game.exe"] = 7168 * MB
    room.most, room.by = 7168 * MB, "Game.exe"
    room.now = (1024 * MB, "Game.exe")   # the last look, whether or not a new one is due
    return room


def test_the_room_says_whom_it_is_owed_to_and_its_parts():
    """Intention: owed 6 GB is Game.exe's most 7 GB less the 1 GB it holds now."""
    room = _room()
    owed = room.needed()
    to = room.owed_to()
    assert owed == 6144 * MB
    assert {k: to[k] for k in ("name", "most", "now")} == {"name": "Game.exe", "most": 7168 * MB, "now": 1024 * MB}
    assert to["most"] - to["now"] == owed


def test_the_wait_and_the_refused_line_carry_whom_it_is_owed_to(tmp_path):
    """Intention: the look on a refused step names the program and its parts, in MB."""
    from warp2.record.deadline import Deadlines
    from warp2.record.supervisor import Supervisor
    room = _room()
    wait = RoomWait(Budget(free=lambda: 2000 * MB, owed=room.needed, held=lambda: 0, owed_to=room.owed_to),
                    sleep=lambda s: None, every=0)
    got = wait.wait_for(30000 * MB, _Stop())
    assert got["room"] == 0 and got["reading"]["owed_to"]["name"] == "Game.exe"

    def _grow():
        """Intention: stand-in _grow for the test - answers as the real part would."""
        raise AssertionError("ran without room")

    state = tmp_path / "state"
    sup = Supervisor(Deadlines(state / "deadlines.json"), _Stop(), state / "diagnostics", room=wait)
    out = sup.run("refuse_test", _grow, isolate=True)
    assert out["outcome"] == "refused"
    said = out["memory"]["owed_to"]
    assert {k: said[k] for k in ("name", "most_mb", "now_mb")} == {"name": "Game.exe", "most_mb": 7168, "now_mb": 1024}


def test_a_given_owed_names_no_program():
    """Intention: a test's own owed number has no program behind it, and says so rather than guessing."""
    reading = Budget(free=lambda: 10, owed=lambda: 5, held=lambda: 0).reading()
    assert reading["owed_to"] == {"name": None, "most": None, "now": None}
