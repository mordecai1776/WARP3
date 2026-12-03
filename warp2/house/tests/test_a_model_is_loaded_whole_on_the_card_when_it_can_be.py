# WARP3/warp2/house/tests/test_a_model_is_loaded_whole_on_the_card_when_it_can_be.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/tests/test_a_model_is_loaded_whole_on_the_card_when_it_can_be.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/keeper.py, warp2/room/budget.py.
#  Description:
#    Seen 2026-11-25 19:23-20:38 UTC (state/house/residency): granite was
#    loaded while qwen3 was held on the card, so granite was split between the
#    card and memory, and every granite ask failed at once with "Expected all
#    tensors to be on the same device, cuda:0 and cpu". Before a load, the
#    others are put down until the model fits the card's free memory - only at
#    a load; a model already held keeps the models beside it (BUILD_LOG 2246).
#  User intention (Andrew, 2026-11-09 19:05): "holds models like ollama ...
#    inside the warp" - kept while there is room. 18:37: "if it doesn't have
#    enough, it needs to adjust." (BUILD_LOG 1484, 1487, 2246, 2248.)
# ============================================================================
from __future__ import annotations

from warp2.house.keeper import Keeper
from warp2.room.budget import Budget

GB = 2 ** 30


class Card:
    """Intention: a card with `free` bytes, given back as models on it are put down."""

    def __init__(self, free: int, on_card: dict) -> None:
        """Intention: free bytes now, and what each held model takes on the card."""
        self.free = free
        self.on_card = on_card

    def __call__(self) -> int:
        """Intention: the card's free bytes now."""
        return self.free


def _keeper(card):
    """Intention: a keeper with room to spare in memory, its card read from `card`, put-downs giving card back."""
    ticks = iter(range(100))
    keeper = Keeper(budget=Budget(free=lambda: 64 * GB, owed=lambda: 0, held=lambda: 0),
                    own=lambda: 0, clock=lambda: next(ticks), card=card)

    def gives_back(name):
        """Intention: the model's card bytes freed as it is put down."""
        if card is not None:
            card.free += card.on_card.get(name, 0)
        return Keeper.put_down(keeper, name)
    keeper.put_down = gives_back
    return keeper


def _hold(keeper, name, size):
    """Intention: a model held, as the house holds one."""
    keeper.held[name] = {"thing": object(), "bytes": size, "need": size, "used": keeper.clock()}


def test_a_model_too_big_for_the_cards_free_room_puts_the_others_down_to_load_whole():
    """Intention: card 8 GB with 4 GB free, qwen3 holds 4 GB of it; granite needs 6.6 GB - qwen3 is put down first."""
    card = Card(4 * GB, {"qwen3": 4 * GB})
    keeper = _keeper(card)
    _hold(keeper, "qwen3", 4 * GB)
    keeper.load("granite", int(6.6 * GB), lambda: "granite")
    assert sorted(keeper.held) == ["granite"]


def test_a_model_that_fits_the_card_leaves_the_others_held():
    """Intention: 4 GB free, the coder needs 3 GB - nothing is put down."""
    card = Card(4 * GB, {"qwen3": 4 * GB})
    keeper = _keeper(card)
    _hold(keeper, "qwen3", 4 * GB)
    keeper.load("coder", 3 * GB, lambda: "coder")
    assert sorted(keeper.held) == ["coder", "qwen3"]


def test_with_no_card_nothing_is_put_down_for_the_card():
    """Intention: a machine with no card (nought free, or no reader) puts nothing down for one."""
    for card in (Card(0, {}), None):
        keeper = _keeper(card)
        _hold(keeper, "qwen3", 4 * GB)
        keeper.load("granite", int(6.6 * GB), lambda: "granite")
        assert sorted(keeper.held) == ["granite", "qwen3"]


def test_a_held_model_keeps_the_models_beside_it():
    """Intention (BUILD_LOG 2246): the card is looked at only at a load - an answer by a held model puts nothing down."""
    card = Card(1 * GB, {"coder": 1 * GB})
    keeper = _keeper(card)
    _hold(keeper, "coder", 1 * GB)
    _hold(keeper, "granite", int(6.6 * GB))
    assert keeper.ready("granite") == []
    assert sorted(keeper.held) == ["coder", "granite"]
