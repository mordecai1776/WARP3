# WARP3/warp2/house/held_small/tests/test_an_answer_leaves_room_for_its_attention.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_an_answer_leaves_room_for_its_attention.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/house/held_small/book_linear.py (room_on, AnswerHold, held_for_an_answer),
#              warp2/house/text_runner.py (attention_room, _attention_keep); torch.
#  Description:
#    BUILD_LOG 2349. granite-4.1-3b ran out of card memory in its attention after 617 s (2026-11-28 00:21Z:
#    "Tried to allocate 1.40 GiB ... 0 bytes is free ... 12.38 GiB is allocated by PyTorch" on a 7.96 GiB card).
#    The weights held for an answer now leave the room the prompt's attention needs, and memory torch holds past
#    the card's size is not counted as room on it.
#  User intention (Andrew, 2026-11-09 18:37): "if it doesn't have enough, it needs to adjust. If it has more, it
#    needs to adjust to that."
# ============================================================================
"""Held weights leave room for the answer's attention; spilled memory is not room."""
import types

import torch

from warp2.house.held_small import book_linear
from warp2.house.held_small.book_linear import AnswerHold, BookLinear, held_for_an_answer
from warp2.house.text_runner import _attention_keep, attention_room


class Door:
    """Intention: a book door that gives a fixed weight and counts how often it is asked."""

    def __init__(self, weight) -> None:
        """Intention: the weight to give back; no reads yet."""
        self.weight, self.reads = weight, 0

    def tensor(self, kept):
        """Intention: the weight, counted."""
        self.reads += 1
        return self.weight.clone()


def test_the_floor_is_never_under_what_the_answer_keeps():
    hold = AnswerHold(room=lambda device: 1000, keep=990)
    assert hold.keeps("cpu", 5)          # 995 left, at or over 990
    assert not hold.keeps("cpu", 48)     # 952 left, under 990 - the old half-of-start floor (500) would hold it


def test_a_weight_is_read_again_when_holding_it_would_eat_the_attention_room():
    torch.manual_seed(0)
    ordinary = torch.nn.Linear(3, 4)       # a 48-byte weight
    door = Door(ordinary.weight.detach().clone())
    layer = BookLinear(door, {"place": "x"}, ordinary, torch.float32, "cpu")
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: 1000, keep=990):
        for _ in range(3):
            layer(torch.randn(1, 3))
    assert door.reads == 3


def test_memory_past_the_card_is_not_room_on_it(monkeypatch):
    gib = 1024 ** 3
    monkeypatch.setattr(torch.cuda, "mem_get_info", lambda device=None: (5 * gib, 8 * gib))
    monkeypatch.setattr(torch.cuda, "memory_reserved", lambda device=None: 10 * gib)
    assert book_linear.room_on("cuda") == 0
    monkeypatch.setattr(torch.cuda, "memory_reserved", lambda device=None: 2 * gib)
    assert book_linear.room_on("cuda") == 5 * gib
    monkeypatch.setattr(torch.cuda, "memory_reserved", lambda device=None: 6 * gib)
    assert book_linear.room_on("cuda") == 2 * gib


def test_attention_room_is_scores_and_softmax_for_every_head():
    assert attention_room(types.SimpleNamespace(num_attention_heads=24), 100, 2) == 2 * 24 * 100 * 100 * 2
    assert attention_room(types.SimpleNamespace(), 100, 2) == 0
    assert attention_room(None, 100, 2) == 0


def test_the_keep_uses_the_models_own_heads_and_kind_of_numbers():
    model = torch.nn.Linear(2, 2).to(torch.bfloat16)
    model.config = types.SimpleNamespace(num_attention_heads=8)
    assert _attention_keep(model, 50) == 2 * 8 * 50 * 50 * 2
