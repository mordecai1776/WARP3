# WARP3/warp2/house/held_small/tests/test_weights_read_for_one_answer_stay_held_for_the_next.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_weights_read_for_one_answer_stay_held_for_the_next.py
#  Used by   : pytest (run_tests.py), CHECK_FIXES.bat.
#  Uses      : warp2/house/held_small/book_linear.py (BookLinear, Carried, held_for_an_answer); torch.
#  Description:
#    BUILD_LOG 2635. A model's weights read off the book for one answer stay held for its next answer: the next
#    answer reads nothing again. They are handed on only while the device keeps its floor (only as much is let go
#    as the floor needs); they are let go once unused for longer than reading them again would take; and with no
#    Carried given, every answer lets go at its end as it always did.
#  User intention (Andrew, 2026-11-12 09:09): the models are "stored and working from the dehydrated tag form";
#    2026-12-04 16:13: fix the slow answers, do not report them.
# ============================================================================
"""Weights read for one answer stay held for the next, while there is room and while it is worth it."""
import pytest

torch = pytest.importorskip("torch")

from warp2.house.held_small.book_linear import BookLinear, Carried, held_for_an_answer  # noqa: E402


class CountingDoor:
    """Intention: a book door that gives a fixed weight and counts how often it is asked."""

    def __init__(self, weight) -> None:
        """Intention: the weight to give back; no reads yet."""
        self.weight, self.reads = weight, 0

    def tensor(self, kept):
        """Intention: the weight, counted."""
        self.reads += 1
        return self.weight.clone()


def _model(layers: int = 3):
    """Intention: a few book-backed 4x3 layers in one model, with their counting doors."""
    torch.manual_seed(0)
    made, doors = [], []
    for _ in range(layers):
        ordinary = torch.nn.Linear(3, 4)
        door = CountingDoor(ordinary.weight.detach().clone())
        made.append(BookLinear(door, {"place": "x"}, ordinary, torch.float32, "cpu"))
        doors.append(door)
    return torch.nn.ModuleList(made), doors


def _answer(model, carried, room) -> object:
    """Intention: one answer - every layer used once - and its hold."""
    with torch.no_grad(), held_for_an_answer(model, room=room, carried=carried) as hold:
        for layer in model:
            layer(torch.randn(1, 3))
    return hold


BIG = 10 ** 9   # fault: ok a stand-in room far larger than the 48-byte weights


def test_the_next_answer_reads_nothing_again():
    """Intention: three weights read once; the second and third answers read none and say what they were handed."""
    model, doors = _model()
    carried = Carried()
    first = _answer(model, carried, lambda device: BIG)
    assert [door.reads for door in doors] == [1, 1, 1] and first.brought == 0
    second = _answer(model, carried, lambda device: BIG)
    third = _answer(model, carried, lambda device: BIG)
    assert [door.reads for door in doors] == [1, 1, 1], "a weight was read off the book again"
    assert second.brought == 3 * 48 and third.tally.reads == 0 and third.tally.reused == 3


def test_with_no_carried_every_answer_lets_go_as_before():
    """Intention: the old way is untouched - an answer with no Carried holds nothing after it."""
    model, doors = _model()
    _answer(model, None, lambda device: BIG)
    assert all(layer.held is None for layer in model)
    _answer(model, None, lambda device: BIG)
    assert [door.reads for door in doors] == [2, 2, 2]


def test_only_as_much_is_let_go_as_the_floor_needs():
    """Intention: with room for one weight beside the floor, the weights read last are let go and the first is
    handed on - not all of them dropped."""
    model, doors = _model()
    carried = Carried()
    _answer(model, carried, lambda device: BIG)
    assert carried.bytes() == 3 * 48
    # Intention: 60 bytes free with 144 held - the floor is half the whole, so held must come down to what is free.
    free = {"now": 60}

    def room(device):
        return free["now"]

    with torch.no_grad(), held_for_an_answer(model, room=room, carried=carried) as hold:
        assert sum(layer.held is not None for layer in model) < 3, "nothing was let go for the floor"
        assert model[0].held is not None, "the first weight read was let go before the last"
        assert hold.brought > 0


def test_weights_unused_longer_than_reading_them_again_takes_are_not_worth_keeping():
    """Intention: the cost is this answer's own pace; inside it they are kept, past it they are not, and letting
    go leaves nothing held."""
    now = {"t": 0.0}
    model, _doors = _model()
    carried = Carried(clock=lambda: now["t"])
    layers = list(model)
    for layer in layers:
        layer.held = torch.zeros(4, 3)
    carried.take(layers, seconds=10.0, read_bytes=2 * carried_bytes(layers))
    assert carried.cost == pytest.approx(5.0), "half the bytes read are held, so reading them again is half the time"
    now["t"] = 4.0
    assert carried.worth_keeping()
    now["t"] = 6.0
    assert not carried.worth_keeping()
    assert carried.let_go() == 3 * 48 and all(layer.held is None for layer in model) and carried.bytes() == 0


def carried_bytes(layers: list) -> int:
    """Intention: the bytes of the weights held on these layers."""
    return sum(layer.held.numel() * layer.held.element_size() for layer in layers)


def test_room_torch_only_keeps_for_itself_is_given_back_before_a_weight_is_refused():
    """Intention: a weight that does not fit is held after all when the relief gives the room back; when it gives
    none, the weight is read every time as before."""
    from warp2.house.held_small.book_linear import AnswerHold, held_by
    model, doors = _model(1)
    free = {"now": 1000}
    asked = []

    def relief(device, size):
        asked.append(size)
        free["now"] = 1000
        return True

    hold = AnswerHold(room=lambda device: free["now"], relief=relief)
    with torch.no_grad(), held_by(model, hold):
        hold.keeps("cpu", 0)      # the first look sets the floor at half of 1000
        free["now"] = 520         # the answer's own work has taken the room
        model[0](torch.randn(1, 3))
        model[0](torch.randn(1, 3))
    assert asked == [48] and doors[0].reads == 1, "the room was given back, so the weight was read once and held"
    model, doors = _model(1)
    none = AnswerHold(room=lambda device: 520 if doors[0].reads or none.floor else 1000, relief=lambda device, size: False)
    with torch.no_grad(), held_by(model, none):
        none.keeps("cpu", 0)
        model[0](torch.randn(1, 3))
        model[0](torch.randn(1, 3))
    assert doors[0].reads == 2


def test_the_room_kept_free_is_what_the_work_was_seen_to_take_not_half():
    """Intention (BUILD_LOG 2639): with nothing seen, half the room is kept; once an answer to a prompt that long
    has been seen, only what its work took is kept - and a longer prompt than any seen keeps half again."""
    from warp2.house.held_small.book_linear import AnswerHold
    from warp2.house.held_small.hold_tally import HoldTally
    carried = Carried()
    assert carried.expected(20) is None
    hold = AnswerHold(room=lambda device: 1000)
    assert hold.floor_of(1000) == 500
    tally = HoldTally()
    tally.room("cuda:0", 1000, 500, 0, 1000, own=100)
    tally.room("cuda:0", 0, 0, 0, 700, own=400)
    tally.held_on("cuda:0", 250)
    carried.learn(30, tally)
    assert carried.seen == {30: 50}, "own peak 400 less own start 100 less the 250 held is the work"
    assert carried.expected(20) == 50 and carried.expected(30) == 50
    assert carried.expected(60) == 100 and carried.stretches(60) and not carried.stretches(30)   # BUILD_LOG 2653
    hold.expected = carried.expected(20)
    assert hold.floor_of(1000) == 100, "the work seen, and as much again"
    hold.keep = 120
    assert hold.floor_of(1000) == 120, "the answer's own stated need still stands when it is more"


def test_a_short_prompt_is_never_expected_to_need_less_than_a_shorter_one_took():
    """Intention: the expectation is the most seen up to the next longer prompt - never under what a shorter took."""
    carried = Carried()
    carried.seen = {10: 90, 40: 30, 200: 500}
    assert carried.expected(5) == 90 and carried.expected(25) == 90 and carried.expected(200) == 500
    assert carried.expected(120) == 295   # BUILD_LOG 2659: half way from 40 to 200, so half way from 90 to 500
    assert carried.expected(400) == 1000   # BUILD_LOG 2653: by the longest seen, 500 for 200, so 1000 for 400
    assert carried.expected(201) == 503    # rounded up


def test_with_the_work_known_every_weight_is_held_and_the_next_answer_reads_none():
    """Intention: a room of four weights with half kept holds two; with the work known to be small all three are
    held, and the next answer reads nothing."""
    model, doors = _model()
    free = {"now": 4 * 48}

    def room(device):
        return free["now"] - sum(48 for layer in model if layer.held is not None)

    carried = Carried()
    with torch.no_grad(), held_for_an_answer(model, room=room, own=None, peak=None, carried=carried, tokens=10):
        for layer in model:
            layer(torch.randn(1, 3))
    assert sum(layer.held is not None for layer in model) == 2, "half the room kept: two of three held"
    carried.seen = {10: 0}
    with torch.no_grad(), held_for_an_answer(model, room=room, own=None, peak=None, carried=carried, tokens=10):
        for layer in model:
            layer(torch.randn(1, 3))
    assert all(layer.held is not None for layer in model)
    before = [door.reads for door in doors]
    with torch.no_grad(), held_for_an_answer(model, room=room, own=None, peak=None, carried=carried, tokens=10) as hold:
        for layer in model:
            layer(torch.randn(1, 3))
    assert [door.reads for door in doors] == before and hold.tally.reused == 3
