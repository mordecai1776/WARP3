# WARP3/warp2/house/held_small/tests/test_a_weight_the_card_cannot_hold_waits_in_ram.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_a_weight_the_card_cannot_hold_waits_in_ram.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/house/held_small/book_linear.py (BookLinear, held_for_an_answer, ram_free); torch.
#  Description:
#    BUILD_LOG 2686. make_code's granite answers (2026-12-05 12:45-13:42Z) held 251 of 280 weights on the card
#    and read the other 29 off the book again for every token: 162,980 MB read, 10 s a token. Now a weight the
#    card cannot hold keeps its read form in RAM for the rest of the answer, while RAM keeps half of what it had
#    free; later tokens take it from there. With no RAM room, or off a card, the book is read as before; all RAM
#    copies are let go when the answer ends; the answer's numbers are the same.
#  User intention (Andrew, 2026-11-09 18:37): "if it doesn't have enough, it needs to adjust. If it has more, it
#    needs to adjust to that." 2026-11-11 18:40: "the important thing is that ours are faster than normal files".
# ============================================================================
"""A weight the card has no room for is read off the book once an answer, then given from RAM."""
import torch

from warp2.house.held_small import book_linear
from warp2.house.held_small.book_linear import BookLinear, held_for_an_answer


class CountingDoor:
    """Intention: a book door that gives a fixed weight and counts how often it is asked."""

    def __init__(self, weight) -> None:
        """Intention: the weight to give back; no reads yet."""
        self.weight, self.reads = weight, 0

    def tensor(self, kept):
        """Intention: the weight, counted."""
        self.reads += 1
        return self.weight.clone()


def _layer(device):
    """Intention: one book-backed 4x3 layer on `device` (meta stands in for a card) with its counting door."""
    torch.manual_seed(0)
    ordinary = torch.nn.Linear(3, 4)
    door = CountingDoor(ordinary.weight.detach().clone())
    return BookLinear(door, {"place": "x"}, ordinary, torch.float32, device), door


def test_on_a_full_card_the_weight_is_read_once_then_given_from_ram(monkeypatch):
    """Intention: with the card full and RAM free, one book read, then the RAM copy; all let go at the end."""
    monkeypatch.setattr(book_linear, "ram_free", lambda: 10 ** 9)
    layer, door = _layer("meta")
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: 0) as hold:
        for _ in range(5):
            layer.weight   # what forward reads each token
        assert door.reads == 1
        assert hold.tally.said()["from_ram"] == 4
        assert layer.spare is not None and layer.spare.device.type == "cpu"
    assert layer.spare is None and layer.held is None


def test_with_no_ram_room_the_book_is_read_every_time(monkeypatch):
    """Intention: with RAM short too, the book is read every time, as before."""
    monkeypatch.setattr(book_linear, "ram_free", lambda: 60)   # half of 60 is the floor; 60 less 48 bytes is under it
    layer, door = _layer("meta")
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: 0) as hold:
        for _ in range(3):
            layer.weight
    assert door.reads == 3
    assert "from_ram" not in hold.tally.said()


def test_off_a_card_no_ram_copy_is_kept(monkeypatch):
    """Intention: a layer already in RAM keeps no second copy there."""
    monkeypatch.setattr(book_linear, "ram_free", lambda: 10 ** 9)
    layer, door = _layer("cpu")
    rooms = iter([1000] + [400] * 10)
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: next(rooms)):
        for _ in range(3):
            layer(torch.randn(1, 3))
    assert door.reads == 3 and layer.spare is None
