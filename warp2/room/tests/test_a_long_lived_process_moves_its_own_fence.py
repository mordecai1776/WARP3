# WARP2/warp2/room/tests/test_a_long_lived_process_moves_its_own_fence.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/room/tests/test_a_long_lived_process_moves_its_own_fence.py
#  Used by   : pytest.
#  Uses      : warp2/room/{own_fence,moving}.py, warp2/app/main.py (_own_fence).
#  Description:
#    The window and the model house fence themselves: what they hold plus the
#    room there is. When the machine has more free the fence widens; when a
#    game takes memory it tightens. Where nothing can be capped, nothing is
#    set. The window makes its fence, and a fence that cannot be made leaves
#    the window running as before.
#  User intention (Andrew, 2026-11-09 17:45): "adapt this to the gui and all of
#    the models". 18:37: "if it doesn't have enough, it needs to adjust. If it
#    has more, it needs to adjust to that." (BUILD_LOG 1485.)
# ============================================================================
from __future__ import annotations

from warp2.room.budget import Budget
from warp2.room.own_fence import OwnFence

MB = 2 ** 20


class _Job:
    """Intention: a fence that remembers every cap it was given."""

    capped = True

    def __init__(self, pid, cap):
        self.caps = [cap]

    def cap(self, size):
        self.caps.append(size)


def test_the_fence_follows_what_is_free():
    """Intention: 500 MB held; 2 GB free then 6 GB then 1 GB (a game opened): the fence is 2.5, 6.5, 1.5 GB."""
    free = {"now": 2048 * MB}
    fenced = OwnFence(budget=Budget(free=lambda: free["now"], owed=lambda: 0, held=lambda: 0),
                      held=lambda: 500 * MB, make=_Job)
    free["now"] = 6144 * MB
    assert fenced.again() == 6644 * MB
    free["now"] = 1024 * MB
    assert fenced.again() == 1524 * MB
    assert fenced.fence.caps == [2548 * MB, 6644 * MB, 1524 * MB]


def test_with_no_room_at_all_the_fence_stays_where_it_was():
    """Intention (BUILD_LOG 1487): no room is no fence at the start, and no move later - never a cap at exactly what
    the process holds."""
    free = {"now": 0}
    fenced = OwnFence(budget=Budget(free=lambda: free["now"], owed=lambda: 0, held=lambda: 0),
                      held=lambda: 500 * MB, make=_Job)
    assert fenced.fence.caps == [0]
    free["now"] = 1024 * MB
    assert fenced.again() == 1524 * MB
    free["now"] = 0
    assert fenced.again() == 0 and fenced.fence.caps == [0, 1524 * MB]


def test_where_nothing_can_be_capped_nothing_is_set():
    """Intention: a looking fence (not Windows) is left alone."""
    looked = type("Looked", (), {"capped": False})
    fenced = OwnFence(budget=Budget(free=lambda: MB, owed=lambda: 0, held=lambda: 0), held=lambda: MB,
                      make=lambda pid, cap: looked())
    assert fenced.again() == 0


def test_the_window_makes_its_fence_and_runs_without_one_when_it_cannot(monkeypatch):
    """Intention: the window's fence is an OwnFence; a fence that raises is noted and the window goes on."""
    import pytest
    pytest.importorskip("PySide6")
    from warp2.app import main
    assert isinstance(main._own_fence(), OwnFence)
    import warp2.room.own_fence as own
    monkeypatch.setattr(own, "OwnFence", lambda: (_ for _ in ()).throw(OSError("no job")))
    assert main._own_fence() is None


def test_a_childs_fence_moves_with_the_machine():
    """Intention (BUILD_LOG 1487): started with 3 GB of room; 8 GB frees and the fence widens to what the child's tree
    holds plus 8 GB; with no room at all it stays; where nothing is capped nothing is set."""
    from warp2.room.moving import MovingFence
    free = {"now": 3072 * MB}

    class _Always:
        """Intention: a pace that is always due."""

        def due(self):
            return True

        def began(self):
            return 0.0

        def ended(self, started):
            return None

    class _ChildJob(_Job):
        def look(self):
            return None

        def peak(self):
            return 7 * MB

        def close(self):
            return None
    fenced = MovingFence(1, 3072 * MB, budget=Budget(free=lambda: free["now"], owed=lambda: 0, held=lambda: 0),
                         make=_ChildJob, held=lambda pid: 900 * MB, pace=_Always())
    free["now"] = 8192 * MB
    fenced.look()
    assert fenced.fence.caps == [3072 * MB, 9092 * MB] and fenced.peak() == 7 * MB
    free["now"] = 0
    fenced.look()
    assert fenced.fence.caps == [3072 * MB, 9092 * MB]
    looked = type("Looked", (), {"capped": False, "look": lambda self: None})
    plain = MovingFence(1, MB, budget=Budget(free=lambda: MB, owed=lambda: 0, held=lambda: 0),
                        make=lambda pid, cap: looked(), pace=_Always())
    plain.look()
    assert plain.capped is False
