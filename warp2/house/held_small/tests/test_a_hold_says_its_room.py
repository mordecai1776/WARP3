# WARP3/warp2/house/held_small/tests/test_a_hold_says_its_room.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_a_hold_says_its_room.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/house/held_small/hold_tally.py (HoldTally); with torch also
#              warp2/house/held_small/book_linear.py (BookLinear, held_for_an_answer).
#  Description:
#    BUILD_LOG 2430. The half-the-room floor turned 175 of qwen3-1.7b's 346 reads away (21:17Z). Before the
#    floor is lowered to the attention keep, the margin must be measured (Muse 2724). Each hold now says, per
#    device, its start room, floor, keep, lowest room seen, and what the answer's own work took beyond the
#    weights it held. The first three tests need no torch.
#    BUILD_LOG 2431 (Muse 2726): each look also reads what this process holds there, so the room's fall is
#    split into the answer's own work and what others took (an Eye child) - the split tests need no torch.
#    BUILD_LOG 2435 (Muse 2730): where the card keeps a true peak count it is reset at the first look and read at
#    the end, so a peak between looks counts; elsewhere the line says the own work is a lower bound.
#  User intention (Andrew, 2026-11-10 20:09): "This should dramaticly shorten everything that uses them in the
#    time they take."
# ============================================================================
"""An answer's hold says each device's room: start, floor, keep, lowest, and the work beyond held weights."""
import pytest

from warp2.house.held_small.hold_tally import HoldTally

MB = 1024 * 1024


def test_the_room_is_said_with_the_work_beyond_held_weights():
    tally = HoldTally()
    tally.room("cuda:0", 1000 * MB, 500 * MB, 200 * MB, 1000 * MB)
    tally.held_on("cuda:0", 300 * MB)
    tally.room("cuda:0", 0, 0, 0, 600 * MB)
    assert tally.said()["rooms"] == {"cuda:0": {"start_mb": 1000.0, "floor_mb": 500.0, "keep_mb": 200.0,
                                                "lowest_mb": 600.0, "work_mb": 100.0}}


def test_a_tally_with_no_looks_says_no_rooms():
    assert "rooms" not in HoldTally().said()


def test_steps_put_together_keep_the_first_start_and_the_lowest_low():
    one, two = HoldTally(), HoldTally()
    one.room("cpu", 900 * MB, 450 * MB, 0, 800 * MB)
    two.room("cpu", 700 * MB, 350 * MB, 0, 300 * MB)
    one.add(two)
    said = one.said()["rooms"]["cpu"]
    assert (said["start_mb"], said["lowest_mb"]) == (900.0, 300.0)


def _layer(torch):
    """Intention: one book-backed 4x3 float layer whose door gives a fixed weight."""
    from warp2.house.held_small.book_linear import BookLinear

    class Door:
        def __init__(self, weight):
            self.weight = weight

        def tensor(self, kept):
            return self.weight.clone()

    ordinary = torch.nn.Linear(3, 4)
    return BookLinear(Door(ordinary.weight.detach().clone()), {"place": "x"}, ordinary, torch.float32, "cpu")


def test_a_real_hold_says_its_start_floor_and_lowest():
    torch = pytest.importorskip("torch")
    from warp2.house.held_small.book_linear import held_for_an_answer
    layer = _layer(torch)
    rooms = iter([1000, 900] + [400] * 10)   # start 1000, floor 500; 900 then 400 seen; 48 bytes held once
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: next(rooms) * MB) as hold:
        for _ in range(3):
            layer(torch.randn(1, 3))
    said = hold.tally.said()["rooms"]["cpu"]
    assert (said["start_mb"], said["floor_mb"], said["lowest_mb"]) == (1000.0, 500.0, 900.0)


def test_the_fall_in_room_is_split_into_own_work_and_others():
    """BUILD_LOG 2431: room 1000 -> 400 (600 fell); own 100 -> 450 (350 grew), 300 of it held weights."""
    tally = HoldTally()
    tally.room("cuda:0", 1000 * MB, 500 * MB, 200 * MB, 1000 * MB, 100 * MB)
    tally.held_on("cuda:0", 300 * MB)
    tally.room("cuda:0", 0, 0, 0, 400 * MB, 450 * MB)
    said = tally.said()["rooms"]["cuda:0"]
    assert (said["own_work_mb"], said["others_mb"], said["work_mb"]) == (50.0, 250.0, 300.0)


def test_a_room_with_no_own_count_says_no_split():
    tally = HoldTally()
    tally.room("cpu", 900 * MB, 450 * MB, 0, 800 * MB)
    assert "own_work_mb" not in tally.said()["rooms"]["cpu"]


def test_steps_put_together_keep_the_first_own_start_and_the_largest_peak():
    one, two = HoldTally(), HoldTally()
    one.room("cuda:0", 900 * MB, 450 * MB, 0, 900 * MB, 100 * MB)
    two.room("cuda:0", 700 * MB, 350 * MB, 0, 600 * MB, 300 * MB)
    one.add(two)
    said = one.said()["rooms"]["cuda:0"]
    assert (said["own_work_mb"], said["others_mb"]) == (200.0, 100.0)


def test_a_real_hold_reads_its_own_count_at_each_look():
    torch = pytest.importorskip("torch")
    from warp2.house.held_small.book_linear import held_for_an_answer
    layer = _layer(torch)
    rooms = iter([1000] + [400] * 10)   # start 1000, floor 500; at 400 nothing is held, so each pass looks again
    owns = iter([100, 160] + [160] * 10)
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: next(rooms) * MB,
                                             own=lambda device: next(owns) * MB) as hold:
        for _ in range(3):
            layer(torch.randn(1, 3))
    said = hold.tally.said()["rooms"]["cpu"]
    assert (said["own_work_mb"], said["others_mb"]) == (60.0, 540.0)


def test_a_true_peak_between_looks_is_counted_and_said():
    """BUILD_LOG 2435: looks saw own 100 -> 160, but the true peak was 400; 50 held -> own work 250, read true."""
    tally = HoldTally()
    tally.room("cuda:0", 1000 * MB, 500 * MB, 0, 1000 * MB, 100 * MB)
    tally.held_on("cuda:0", 50 * MB)
    tally.room("cuda:0", 0, 0, 0, 500 * MB, 160 * MB)
    tally.peak("cuda:0", 400 * MB)
    said = tally.said()["rooms"]["cuda:0"]
    assert (said["own_work_mb"], said["own_read"]) == (250.0, "true peak")


def test_own_read_only_at_looks_says_it_is_a_lower_bound():
    tally = HoldTally()
    tally.room("cpu", 900 * MB, 450 * MB, 0, 800 * MB, 100 * MB)
    tally.peak("cpu", None)
    assert tally.said()["rooms"]["cpu"]["own_read"].startswith("looks: lower bound")


def test_a_real_hold_resets_the_peak_at_its_first_look_and_reads_it_at_the_end():
    torch = pytest.importorskip("torch")
    from warp2.house.held_small.book_linear import held_for_an_answer
    layer = _layer(torch)
    calls = []

    def peak(device, reset=False):
        calls.append("reset" if reset else "read")
        return None if reset else 900 * MB

    rooms = iter([1000] + [400] * 10)
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: next(rooms) * MB,
                                             own=lambda device: 100 * MB, peak=peak) as hold:
        for _ in range(3):
            layer(torch.randn(1, 3))
    said = hold.tally.said()["rooms"]["cpu"]
    assert calls == ["reset", "read"]
    assert (said["own_work_mb"], said["own_read"]) == (800.0, "true peak")
