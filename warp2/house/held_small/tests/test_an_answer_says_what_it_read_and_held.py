# WARP3/warp2/house/held_small/tests/test_an_answer_says_what_it_read_and_held.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_an_answer_says_what_it_read_and_held.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/house/held_small/hold_tally.py (HoldTally); with torch also
#              warp2/house/held_small/book_linear.py (BookLinear, held_for_an_answer).
#  Description:
#    BUILD_LOG 2424. granite-4.1-3b streams all 280 layers from the book at 16-57 s a token, and its residency line
#    could not say whether its weights were held or read again for every token. Each answer's hold now counts what
#    it read, what it held and what it used again. The first three tests need no torch.
#  User intention (Andrew, 2026-11-10 20:09): "This should dramaticly shorten everything that uses them in the
#    time they take."
# ============================================================================
"""An answer's hold says what it read from the book, what it held, and what it used again."""
import pytest

from warp2.house.held_small.hold_tally import HoldTally

MB = 1024 * 1024


def test_reads_held_and_reuses_are_counted_with_their_bytes():
    tally = HoldTally()
    tally.read(2 * MB, kept=True)
    tally.read(3 * MB, kept=False)
    tally.reuse()
    tally.reuse()
    assert tally.said() == {"reads": 2, "read_mb": 5.0, "held": 1, "held_mb": 2.0, "reused": 2}


def test_a_new_tally_has_nothing():
    assert HoldTally().said() == {"reads": 0, "read_mb": 0.0, "held": 0, "held_mb": 0.0, "reused": 0}


def test_tallies_of_several_steps_add_up():
    one, two = HoldTally(), HoldTally()
    one.read(MB, kept=True)
    two.read(MB, kept=False)
    two.reuse()
    one.add(two)
    assert one.said() == {"reads": 2, "read_mb": 2.0, "held": 1, "held_mb": 1.0, "reused": 1}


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


def test_an_answer_with_room_reads_once_and_reuses_the_rest():
    torch = pytest.importorskip("torch")
    from warp2.house.held_small.book_linear import held_for_an_answer
    layer = _layer(torch)
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: 10 ** 9) as hold:
        for _ in range(4):
            layer(torch.randn(1, 3))
    said = hold.tally.said()
    assert (said["reads"], said["held"], said["reused"]) == (1, 1, 3)


def test_an_answer_without_room_says_every_read_and_nothing_held():
    torch = pytest.importorskip("torch")
    from warp2.house.held_small.book_linear import held_for_an_answer
    layer = _layer(torch)
    rooms = iter([1000] + [400] * 10)   # floor 500; a 48-byte weight never fits under it
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: next(rooms)) as hold:
        for _ in range(3):
            layer(torch.randn(1, 3))
    said = hold.tally.said()
    assert (said["reads"], said["held"], said["reused"]) == (3, 0, 0)
