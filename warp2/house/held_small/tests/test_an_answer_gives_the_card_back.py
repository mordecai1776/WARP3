# WARP3/warp2/house/held_small/tests/test_an_answer_gives_the_card_back.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_an_answer_gives_the_card_back.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/house/held_small/book_linear.py (BookLinear, held_for_an_answer, give_back_card); torch.
#  Description:
#    BUILD_LOG 2477. An answer let its held weights go but torch kept their card blocks reserved, and the room is
#    read as free less reserved (BUILD_LOG 2349), so the next answer began with ~0 MB room and streamed every layer
#    for every token (residency 2026-12-01: 6,331 MB room, then 191 MB 39 s later, others 0). Now when an answer's
#    layers live on a card, its cache is emptied after they are let go; layers off a card change nothing.
#  User intention (Andrew, 2026-11-09 18:37): "If it has more, it needs to adjust to that."
# ============================================================================
"""An answer whose layers live on a card gives the card's cached memory back when it ends."""
import types

import torch

from warp2.house.held_small import book_linear
from warp2.house.held_small.book_linear import BookLinear, held_for_an_answer


class Door:
    """Intention: a book door that always gives the same weight."""

    def __init__(self, weight) -> None:
        """Intention: the weight to give."""
        self.weight = weight

    def tensor(self, kept):
        """Intention: a copy of the weight."""
        return self.weight.clone()


def _layer(on_card: bool):
    """Intention: one book-backed layer; when `on_card`, it says its place is the card (no card is needed)."""
    ordinary = torch.nn.Linear(3, 4)
    layer = BookLinear(Door(ordinary.weight.detach().clone()), {"place": "x"}, ordinary, torch.float32, "cpu")
    if on_card:
        del layer._buffers["_location"]
        layer.__dict__["_location"] = types.SimpleNamespace(device=torch.device("cuda:0"), dtype=torch.float32)
    return layer


def _count_empties(monkeypatch):
    """Intention: count calls to torch's card-cache emptier."""
    calls = []
    monkeypatch.setattr(torch.cuda, "empty_cache", lambda: calls.append(1))
    return calls


def test_an_answer_on_a_card_empties_its_cache_when_it_ends(monkeypatch):
    calls = _count_empties(monkeypatch)
    layer = _layer(on_card=True)
    with held_for_an_answer(layer, room=lambda device: 10 ** 9):
        pass
    assert calls == [1, 1]   # BUILD_LOG 2657: once before its room is read, once as it ends
    assert layer.held is None and layer.hold is None


def test_an_answer_on_a_card_empties_its_cache_even_when_it_fails(monkeypatch):
    calls = _count_empties(monkeypatch)
    layer = _layer(on_card=True)
    try:
        with held_for_an_answer(layer, room=lambda device: 10 ** 9):
            raise RuntimeError("the answer failed")
    except RuntimeError:
        pass
    assert calls == [1, 1]   # BUILD_LOG 2657: before its room is read, and still as it ends when it failed


def test_an_answer_off_a_card_empties_nothing(monkeypatch):
    calls = _count_empties(monkeypatch)
    layer = _layer(on_card=False)
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: 10 ** 9):
        layer(torch.randn(1, 3))
    assert calls == []


def test_an_emptier_that_fails_leaves_the_answer_whole(monkeypatch):
    def broken():
        raise RuntimeError("no card")
    monkeypatch.setattr(torch.cuda, "empty_cache", broken)
    assert book_linear.give_back_card([_layer(on_card=True)]) is False
