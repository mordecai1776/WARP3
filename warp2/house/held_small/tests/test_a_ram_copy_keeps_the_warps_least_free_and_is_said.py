# WARP3/warp2/house/held_small/tests/test_a_ram_copy_keeps_the_warps_least_free_and_is_said.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_a_ram_copy_keeps_the_warps_least_free_and_is_said.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/house/held_small/book_linear.py (BookLinear, held_for_an_answer, ram_free);
#              warp2/work/memory_gate.py (MIN_FREE_MB); torch.
#  Description:
#    BUILD_LOG 2690 (Grok 1001, carried by Muse 3177). A weight's RAM copy kept RAM at half of what was free at
#    the first copy - with 2 GB free that is 1 GB, under the warp's own least free RAM (1,536 MB), so the runner
#    could be left short. Now the floor is never under that. And the residency line says the RAM side: free at
#    the first look, the floor, and the lowest free seen - the line a reader needs to see the headroom left.
#  User intention (Andrew, 2026-11-09 18:37): "if it doesn't have enough, it needs to adjust. If it has more, it
#    needs to adjust to that."
# ============================================================================
"""A RAM copy never takes RAM under the warp's own least free, and the line says the RAM it saw."""
import torch

from warp2.house.held_small import book_linear
from warp2.house.held_small.book_linear import BookLinear, held_for_an_answer
from warp2.work import memory_gate

MB = 1024 * 1024


class OneDoor:
    """Intention: a book door that gives a fixed weight and counts how often it is asked."""

    def __init__(self, weight) -> None:
        """Intention: the weight to give back; no reads yet."""
        self.weight, self.reads = weight, 0

    def tensor(self, kept):
        """Intention: the weight, counted."""
        self.reads += 1
        return self.weight.clone()


def _layer():
    """Intention: one book-backed 4x3 layer on a stand-in card, with its counting door."""
    torch.manual_seed(0)
    ordinary = torch.nn.Linear(3, 4)
    door = OneDoor(ordinary.weight.detach().clone())
    return BookLinear(door, {"place": "x"}, ordinary, torch.float32, "meta"), door


def test_with_little_free_the_floor_is_the_warps_own_least_free(monkeypatch):
    """Intention: free RAM just over the warp's least free - half of it would allow a copy; the warp's floor does
    not, so the book is read every time and the line says the floor kept."""
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)   # conftest sets it to 0 for every test; the live value
    free = 1536 * MB + 20   # the 48-byte weight would leave it 28 bytes under; half would let it
    monkeypatch.setattr(book_linear, "ram_free", lambda: free)
    layer, door = _layer()
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: 0) as hold:
        for _ in range(3):
            layer.weight
    assert door.reads == 3
    said = hold.tally.said()
    assert "from_ram" not in said
    assert said["ram"]["floor_mb"] == 1536.0


def test_the_line_says_ram_start_floor_and_lowest(monkeypatch):
    """Intention: with plenty free, the copy is kept, and the line says the first free, half of it as the floor,
    and the lowest free seen."""
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    frees = iter([8000 * MB, 7000 * MB, 6000 * MB] + [6000 * MB] * 10)
    monkeypatch.setattr(book_linear, "ram_free", lambda: next(frees))
    layer, door = _layer()
    with torch.no_grad(), held_for_an_answer(layer, room=lambda device: 0) as hold:
        for _ in range(3):
            layer.weight
    ram = hold.tally.said()["ram"]
    assert ram["start_mb"] == 8000.0 and ram["floor_mb"] == 4000.0
    assert ram["lowest_mb"] <= 8000.0
