# WARP3/warp2/house/held_small/tests/test_after_the_prompt_the_floor_is_half_the_start.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_after_the_prompt_the_floor_is_half_the_start.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/house/held_small/book_linear.py (BookLinear, held_for_an_answer, AnswerHold); torch.
#  Description:
#    BUILD_LOG 2854. Three granite chats on 2026-12-10 (prompts of 3,000-5,000 tokens) held no weight at all: the
#    floor - twice the work seen for that length - was larger than the whole card, so every weight went to the
#    card again for every token (2,641 s, 1,799 s, 2,261 s). The big work is the prompt's own pass. Once a layer
#    asks for its weight a second time (the next token), each floor is no more than half the start room (or the
#    keep), never raised; the prompt pass's own work is still what is learned.
#  User intention (Andrew, 2026-11-10 20:09): "This should dramaticly shorten everything that uses them in the
#    time they take." 2026-11-09 18:37: "if it doesn't have enough, it needs to adjust. If it has more, it needs
#    to adjust to that."
# ============================================================================
"""After the prompt has been read, an answer's floor is no more than half its start room."""
import torch

from warp2.house.held_small.book_linear import AnswerHold, BookLinear, held_by


class CountingDoor:
    """Intention: a book door that gives a fixed weight and counts how often it is asked."""

    def __init__(self, weight) -> None:
        """Intention: the weight to give back; no reads yet."""
        self.weight, self.reads = weight, 0

    def tensor(self, kept):
        """Intention: the weight, counted."""
        self.reads += 1
        return self.weight.clone()


def _layer():
    """Intention: one book-backed 4x3 layer (48 bytes) with its counting door."""
    torch.manual_seed(0)
    ordinary = torch.nn.Linear(3, 4)
    door = CountingDoor(ordinary.weight.detach().clone())
    return BookLinear(door, {"place": "x"}, ordinary, torch.float32, "cpu"), door, ordinary


def _hold(expected: int) -> AnswerHold:
    """Intention: a hold on a device with 1,000 bytes free throughout, expecting `expected` bytes of work."""
    hold = AnswerHold(room=lambda device: 1000, own=None, peak=None, relief=lambda device, size: False)
    hold.ram = None   # no RAM copies: the test is the card's floor alone
    hold.expected = expected
    return hold


# Intention: a floor bigger than the card is lowered once the prompt is read.
def test_a_floor_bigger_than_the_card_is_lowered_once_the_prompt_is_read():
    layer, door, ordinary = _layer()
    hold = _hold(expected=5000)   # floor 10,000 bytes on a 1,000-byte card: the prompt pass holds nothing
    x = torch.randn(1, 3)
    with torch.no_grad(), held_by(layer, hold):
        outs = [layer(x) for _ in range(5)]
        assert hold.floor["cpu"] == 500   # half the start room
    # the prompt's read, then once more as the next token begins (held from then on): two reads, not five
    assert door.reads == 2
    for out in outs:
        assert torch.equal(out, ordinary(x).detach())


# Intention: the floor after the prompt is never raised.
def test_the_floor_after_the_prompt_is_never_raised():
    hold = _hold(expected=100)   # floor 200 bytes, under half the room
    hold.keeps("cpu", 48)
    one = object()
    hold.asks(one)
    hold.asks(one)   # asked again: the prompt has been read
    assert hold.after_prompt and hold.floor["cpu"] == 200


# Intention: the keep still holds after the prompt.
def test_the_keep_still_holds_after_the_prompt():
    layer, door, _ = _layer()
    hold = AnswerHold(room=lambda device: 1000, keep=990, own=None, peak=None, relief=lambda device, size: False)
    hold.ram = None
    with torch.no_grad(), held_by(layer, hold):
        for _ in range(3):
            layer(torch.randn(1, 3))
    assert hold.floor["cpu"] == 990 and door.reads == 3


# Intention: the prompts own work is what is learned.
def test_the_prompts_own_work_is_what_is_learned():
    hold = AnswerHold(room=lambda device: 1000, own=None, peak=None, relief=lambda device, size: False)
    peaks = iter([700, 300])   # the prompt's peak, then a lower one at the end
    hold.live = lambda device, peak=False: next(peaks)
    hold.live_start = {"cpu": 100}
    hold.floor = {"cpu": 500}
    hold.whole = {"cpu": 1000}
    hold.tally.room("cpu", 1000, 500, 0, 1000)
    hold.prompt_read()
    hold.end()
    assert hold.prompt_took == {"cpu": 600} and hold.live_took == {"cpu": 600}
    assert hold.tally.said()["rooms"]["cpu"]["after_prompt_floor_mb"] == round(500 / 2 ** 20, 1)
