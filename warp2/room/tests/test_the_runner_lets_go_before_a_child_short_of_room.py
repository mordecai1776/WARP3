# WARP3/warp2/room/tests/test_the_runner_lets_go_before_a_child_short_of_room.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/
#              test_the_runner_lets_go_before_a_child_short_of_room.py
#  Used by   : pytest (and CHECK_FIXES.bat).
#  Uses      : warp2/room/by_itself.py (room_for); warp2/room/wait.py
#              (RoomWait).
#  Description:
#    WHEN A CHILD STEP IS SHORT OF ROOM, THE RUNNER LETS GO FIRST. Seen live
#    2026-12-11/12: learn_the_dehydrated_form (sizes itself, measured to need
#    ~21 GB) was handed 320-599 MB of room while the runner held 21-33 GB, and
#    its child died loading the Eye (exit 3221225477) three times. Now, when
#    the room there is is below the step's measured need, the runner's
#    give-back (its Eye, saved first) runs once before the room is handed out;
#    when the room is enough, nothing is let go. Nothing waits that did not.
#  User intention (Andrew, 2026-11-29 19:00): "the memory should not work like
#    that it should adapt to what is there with what it is doing."
#    BUILD_LOG 2895.
# ============================================================================
"""Short of a step's measured need, the runner gives back before the child starts; with room, it does not."""
from warp2.room import by_itself
from warp2.room.wait import RoomWait

MB = 2 ** 20


class _Budget:
    """Intention: stands in for the room system; giving back raises the room by what was let go."""

    def __init__(self, new: int) -> None:
        """Intention: how much a new piece of work may take now, in bytes."""
        self.new = new

    def reading(self, held: bool = True) -> dict:
        """Intention: one look at the stand-in machine."""
        return {"free": max(0, self.new), "owed": 0, "held": 0, "new": self.new, "free_known": True,
                "free_from": "test"}


def _giver(budget: _Budget, frees: int):
    """Intention: a give-back that counts its calls and frees `frees` bytes in the stand-in machine."""
    calls = []

    def give_back() -> None:
        """Intention: stand-in give_back for the test - answers as the real part would."""
        calls.append(1)
        budget.new += frees
    return give_back, calls


def test_a_self_sizing_step_short_of_its_need_gets_the_room_the_give_back_made(monkeypatch):
    """Intention: 320 MB there, 21 GB needed, 18 GB let go - the child is handed the room after letting go."""
    monkeypatch.setattr(by_itself, "sizes_itself", lambda verb: True)
    budget = _Budget(320 * MB)
    give_back, calls = _giver(budget, 18_000 * MB)
    given = by_itself.room_for("learn_the_dehydrated_form", RoomWait(budget=budget, sleep=lambda s: None), None,
                               21_000 * MB, give_back=give_back)
    assert calls == [1]
    assert given["gave_back_first"] is True
    assert given["room"] == 18_320 * MB
    assert given["waited"] == 0.0


def test_a_step_with_room_enough_lets_nothing_go(monkeypatch):
    """Intention: when the room already holds the need, the runner keeps what it holds."""
    monkeypatch.setattr(by_itself, "sizes_itself", lambda verb: False)
    budget = _Budget(30_000 * MB)
    give_back, calls = _giver(budget, 1)
    given = by_itself.room_for("train_eye", RoomWait(budget=budget, sleep=lambda s: None), None, 21_000 * MB,
                               give_back=give_back)
    assert calls == []
    assert given["gave_back_first"] is False
    assert given["fits"] is True
