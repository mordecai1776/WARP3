# WARP3/warp2/room/tests/test_the_owed_program_names_its_parent.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_the_owed_program_names_its_parent.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/background_room.py, warp2/room/{budget,wait}.py,
#              warp2/record/supervisor.py.
#  Description:
#    The program the owed room is kept for is named with its pid, its
#    parent's pid and name, and its start time, on the refused step's own
#    line, so whether the warp started it is checked by parent, not by name
#    (Muse 3645, BUILD_LOG 2901). A part that cannot be read is None, never
#    guessed. Fails on the old code: owed_to carried only name, most, now.
#  User intention (Andrew, 2026-11-09 17:45): "get it to be adaptive to what it
#    has access to." Being adaptive needs the reason a step did not start.
# ============================================================================
from __future__ import annotations

from warp2.room.budget import Budget
from warp2.room.wait import RoomWait

MB = 2 ** 20


class _Parent:
    """Intention: a parent process that shows its name."""

    def name(self):
        """Intention: stand-in name for the test - answers as a real process would."""
        return "python.exe"


class _Proc:
    """Intention: one process that shows its parent and start time."""
    pid = 4242

    def ppid(self):
        """Intention: stand-in ppid for the test - answers as a real process would."""
        return 77

    def parent(self):
        """Intention: stand-in parent for the test - answers as a real process would."""
        return _Parent()

    def create_time(self):
        """Intention: stand-in create_time for the test - answers as a real process would."""
        return 0.0


class _Hidden:
    """Intention: a process whose parent and start cannot be read."""
    pid = 5151

    def ppid(self):
        """Intention: stand-in ppid for the test - answers as a real process would."""
        raise PermissionError("denied")

    def parent(self):
        """Intention: stand-in parent for the test - answers as a real process would."""
        raise PermissionError("denied")

    def create_time(self):
        """Intention: stand-in create_time for the test - answers as a real process would."""
        raise PermissionError("denied")


class _Look:
    """Intention: a machine with one outside program, 1 GB now, whose parent was seen."""
    seen = {"pid": 4242, "parent_pid": 77, "parent": "python.exe", "started": "1970-01-01T00:00:00Z"}

    def largest(self):
        """Intention: stand-in largest for the test - answers as a real process would."""
        return 1024 * MB, "Game.exe"

    @staticmethod
    def free():
        """Intention: stand-in free for the test - answers as a real process would."""
        return 2000 * MB, 16000 * MB


class _Stop:
    """Intention: a stop never raised."""

    def raised(self):
        """Intention: stand-in raised for the test - answers as a real process would."""
        return False


def test_who_reads_pid_parent_and_start_or_files_none():
    """Intention: what is seen is filed; what cannot be read is None, not a guess."""
    from warp2.work.background_room import OutsideLook
    # Intention (BUILD_LOG 2902): who() also files "chain" (tested in test_the_owed_program_shows_its_chain.py),
    # so these four keys are checked by subset.
    seen, hidden = OutsideLook.who(_Proc()), OutsideLook.who(_Hidden())
    assert {k: seen[k] for k in ("pid", "parent_pid", "parent", "started")} == {
        "pid": 4242, "parent_pid": 77, "parent": "python.exe", "started": "1970-01-01T00:00:00Z"}
    assert {k: hidden[k] for k in ("pid", "parent_pid", "parent", "started")} == {
        "pid": 5151, "parent_pid": None, "parent": None, "started": None}


def test_the_refused_line_names_the_owed_program_and_its_parent(tmp_path):
    """Intention: the look's who reaches the refused step's memory line beside name, most and now."""
    from warp2.record.deadline import Deadlines
    from warp2.record.supervisor import Supervisor
    from warp2.work.background_room import BackgroundRoom
    room = BackgroundRoom(None, look=_Look())
    room.peaks["game.exe"] = 7168 * MB
    room.most, room.by = 7168 * MB, "Game.exe"
    wait = RoomWait(Budget(free=lambda: 2000 * MB, owed=room.needed, held=lambda: 0, owed_to=room.owed_to),
                    sleep=lambda s: None, every=0)

    def _grow():
        """Intention: stand-in _grow for the test - answers as a real process would."""
        raise AssertionError("ran without room")

    state = tmp_path / "state"
    sup = Supervisor(Deadlines(state / "deadlines.json"), _Stop(), state / "diagnostics", room=wait)
    out = sup.run("refuse_test", _grow, isolate=True)
    assert out["outcome"] == "refused"
    said = out["memory"]["owed_to"]
    assert said["name"] == "Game.exe"
    assert said["pid"] == 4242 and said["parent_pid"] == 77 and said["parent"] == "python.exe"
    assert said["started"] == "1970-01-01T00:00:00Z"


def test_the_real_look_files_who_for_the_program_it_found():
    """Intention: on this machine, the real look's who belongs to the program it returned (or is empty with none)."""
    from warp2.work.background_room import OutsideLook
    look = OutsideLook()
    size, name = look.largest()
    if name:
        assert {"pid", "parent_pid", "parent", "started"} <= set(look.seen) and look.seen["pid"]
    else:
        assert look.seen == {}
