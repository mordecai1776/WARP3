# WARP3/warp2/house/held_small/tests/test_a_ram_fall_is_split_into_own_and_others.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_a_ram_fall_is_split_into_own_and_others.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/house/held_small/book_linear.py (BookLinear, held_for_an_answer, ram_free, own_ram);
#              warp2/house/held_small/hold_tally.py (HoldTally); warp2/work/memory_gate.py; torch.
#  Description:
#    BUILD_LOG 2699 (Codex 808, carried by Muse 3191). A residency line said free RAM fell to 58 MB while the
#    house kept RAM copies, but nothing said how much of that fall was the house's own and how much was other work
#    on the machine; `from_ram_mb` (620,570 MB) counts each copy again for every token, so it is not what was held.
#    BUILD_LOG 2700 corrects that attribution: private commit and free physical RAM are different metrics.
#    Keep `copies_mb`, the process-counter observation and physical free fall separately; no RAM `others_mb`.
#  User intention (Andrew, 2026-11-09 18:37): "if it doesn't have enough, it needs to adjust. If it has more, it
#    needs to adjust to that."
# ============================================================================
"""Free physical RAM and process memory observations remain separate; they do not identify other work."""
import torch

from warp2.house.held_small import book_linear
from warp2.house.held_small.book_linear import BookLinear, held_for_an_answer
from warp2.house.held_small.hold_tally import HoldTally
from warp2.work import memory_gate

MB = 1024 * 1024


def test_private_commit_growth_does_not_attribute_a_physical_ram_fall():
    """Intention (2700): private commit can change independently of resident/free RAM; do not invent an owner."""
    tally = HoldTally()
    tally.ram(8000 * MB, 4000 * MB, 500 * MB)
    tally.ram(5000 * MB, 4000 * MB, 1500 * MB)
    ram = tally.said()["ram"]
    assert "others_mb" not in ram
    assert ram["physical_free_fall_mb"] == 3000.0
    assert ram["own_grew_mb"] == 1000.0
    assert ram["own_metric"] == "private_bytes_when_available_else_rss"


class OneDoor:
    """Intention: a book door that gives a fixed weight."""

    def __init__(self, weight) -> None:
        """Intention: the weight to give back."""
        self.weight = weight

    def tensor(self, kept):
        """Intention: a fresh copy of the weight."""
        return self.weight.clone()


def _layers(n):
    """Intention: `n` book-backed 4x3 layers on a stand-in card."""
    torch.manual_seed(0)
    model = torch.nn.Sequential()
    for i in range(n):
        ordinary = torch.nn.Linear(3, 4)
        model.add_module(str(i), BookLinear(OneDoor(ordinary.weight.detach().clone()), {"place": i}, ordinary,
                                            torch.float32, "meta"))
    return model


def test_the_line_says_the_copies_kept_and_who_took_the_fall(monkeypatch):
    """Intention (2700): record the 3,000 MB physical fall and 1,000 MB process-counter growth separately,
    alongside the copies kept at the lowest look; no other-process attribution is measured."""
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 0)
    frees = iter([8000 * MB, 6000 * MB, 5000 * MB] + [5000 * MB] * 20)
    owns = iter([500 * MB, 1000 * MB, 1500 * MB] + [1500 * MB] * 20)
    monkeypatch.setattr(book_linear, "ram_free", lambda: next(frees))
    monkeypatch.setattr(book_linear, "own_ram", lambda: next(owns))
    model = _layers(3)
    with torch.no_grad(), held_for_an_answer(model, room=lambda device: 0) as hold:
        for layer in model:
            layer.weight
    ram = hold.tally.said()["ram"]
    assert ram["start_mb"] == 8000.0 and ram["lowest_mb"] == 5000.0
    assert ram["own_start_mb"] == 500.0 and ram["own_grew_mb"] == 1000.0
    assert ram["physical_free_fall_mb"] == 3000.0 and "others_mb" not in ram
    assert ram["copies_mb"] == round(2 * 48 / MB, 1)
    assert hold.tally.copies_most == 3 * 48


def test_a_copy_put_on_the_card_is_no_longer_counted_kept():
    """Intention: a RAM copy that later goes to the card for good is taken off the copies kept."""
    tally = HoldTally()
    tally.ram_copy(48)
    tally.ram_copy(48)
    tally.ram_copy(-48)
    assert tally.copies == 48 and tally.copies_most == 96


def test_without_an_own_reading_only_the_copies_are_said():
    """Intention: when this process's RAM cannot be read, the line says the copies, never a made-up split."""
    tally = HoldTally()
    tally.ram_copy(2 * MB)
    tally.ram(4000 * MB, 2000 * MB, None)
    ram = tally.said()["ram"]
    assert ram["copies_mb"] == 2.0 and "others_mb" not in ram


def test_put_together_the_lowest_look_keeps_its_own_split():
    """Intention: two holds put together - the lower look's own and copies are the ones said."""
    one, two = HoldTally(), HoldTally()
    one.ram(8000 * MB, 4000 * MB, 500 * MB)
    two.ram(3000 * MB, 1500 * MB, 2500 * MB)
    one.add(two)
    ram = one.said()["ram"]
    assert ram["lowest_mb"] == 3000.0 and ram["own_grew_mb"] == 2000.0
    assert ram["physical_free_fall_mb"] == 5000.0 and "others_mb" not in ram
