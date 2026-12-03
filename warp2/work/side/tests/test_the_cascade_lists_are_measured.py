# WARP3/warp2/work/side/tests/test_the_cascade_lists_are_measured.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_cascade_lists_are_measured.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/picture_device.py (ListMeasure,
#              cascade_lists_of, cascade_size); stdlib sys, types.
#  Description:
#    A picture child's size line says, per list the running cascade keeps
#    between looks, how many items it holds and how much memory its tensors
#    keep alive — so the numbers, not a guess, say which list holds the
#    child's memory. A row taken out of a bigger matrix keeps the whole
#    matrix alive; the measure shows that (held above own). Uses a small
#    stand-in for torch tensors, so it runs without torch.
#  User intention (Andrew, 2026-10-16: "get everything in working order";
#    Muse, muse-424: "measure every list the cycle keeps between looks ...
#    let the numbers pick"). BUILD_LOG 482.
# ============================================================================
from __future__ import annotations

import sys
import types

from warp2.work.side import picture_device
from warp2.work.side.picture_device import ListMeasure, cascade_lists_of


class Block:
    """Intention: a stand-in memory block (torch's untyped storage): where it is and how big."""

    def __init__(self, where: int, size: int) -> None:
        """Intention: `where` stands for the block's address, `size` its bytes."""
        self.where, self.size = where, size

    def data_ptr(self) -> int:
        """Intention: the block's address, as torch gives it."""
        return self.where

    def nbytes(self) -> int:
        """Intention: the block's bytes, as torch gives them."""
        return self.size


class Tensor:
    """Intention: a stand-in tensor of float32 elements on one block — a view when it takes only part of it."""

    def __init__(self, block: Block, elements: int) -> None:
        """Intention: `elements` is how many of the block's elements this tensor itself covers."""
        self.block, self.elements = block, elements

    def numel(self) -> int:
        """Intention: this tensor's own element count."""
        return self.elements

    def element_size(self) -> int:
        """Intention: float32, four bytes each."""
        return 4

    def untyped_storage(self) -> Block:
        """Intention: the whole block this tensor keeps alive."""
        return self.block


MB = 2**20


def test_a_row_view_holds_its_whole_matrix():
    """Intention: two rows out of one 8 MB matrix own little, hold 8 MB, and the total counts the block once."""
    matrix = Block(1000, 8 * MB)
    rows = {(0, 0): Tensor(matrix, 1024), (0, 1): Tensor(matrix, 1024)}
    unexplained = [Tensor(matrix, 1024), Tensor(Block(2000, 2 * MB), 512 * 1024)]
    lists, held = ListMeasure(Tensor).held({"run.rows": rows, "run.unexplained": unexplained})
    assert lists["run.rows"] == {"n": 2, "own_mb": 0.0, "held_mb": 8.0}
    assert lists["run.unexplained"]["n"] == 2
    assert lists["run.unexplained"]["held_mb"] == 10.0
    assert lists["run.unexplained"]["own_mb"] == 2.0
    assert held == 10.0


def test_tensors_inside_tuples_and_dicts_are_found():
    """Intention: contributions (name, tensor, float) and parents {"input": tensor, "counts": {...}} are measured too."""
    block = Block(1, 4 * MB)
    named = {"run.contributions": [("cat", Tensor(block, MB), 0.5)],
             "run.parents": [{"input": Tensor(Block(2, MB), MB // 4), "counts": {"cat": 3}}],
             "fired": {"cat", "dog"}}
    lists, held = ListMeasure(Tensor).held(named)
    assert lists["run.contributions"]["held_mb"] == 4.0
    assert lists["run.parents"]["held_mb"] == 1.0
    assert lists["fired"] == {"n": 2, "own_mb": 0.0, "held_mb": 0.0}
    assert held == 5.0


def test_the_measure_is_spaced_by_its_own_cost():
    """Intention: right after a measure the next one is not due; once its spacing has passed it is, and torch missing means nothing."""
    saved_torch, saved_next = sys.modules.get("torch"), dict(picture_device._LISTS)
    try:
        sys.modules["torch"] = types.SimpleNamespace(Tensor=Tensor)
        picture_device._LISTS["next"] = 0.0
        run = types.SimpleNamespace(rows={(0, 0): Tensor(Block(9, MB), 1)}, looks=3, first_state=None)
        first = cascade_lists_of({"run": run}, now=100.0)
        assert first["cascade_lists"]["run.rows"]["held_mb"] == 1.0
        assert first["cascade_lists_held_mb"] == 1.0 and "cascade_lists_ms" in first
        assert cascade_lists_of({"run": run}, now=100.0 - 1.0) == {}
        assert cascade_lists_of({"run": run}, now=picture_device._LISTS["next"] + 0.001) != {}
        del sys.modules["torch"]
        picture_device._LISTS["next"] = 0.0
        assert cascade_lists_of({"run": run}, now=200.0) == {}
    finally:
        if saved_torch is not None:
            sys.modules["torch"] = saved_torch
        else:
            sys.modules.pop("torch", None)
        picture_device._LISTS.clear()
        picture_device._LISTS.update(saved_next)


def test_a_size_line_inside_a_cascade_carries_the_lists():
    """Intention: called from inside a running cascade (a frame named eye.concept_cycle, run), the size has the lists and the old counts."""
    saved_torch, saved_next = sys.modules.get("torch"), dict(picture_device._LISTS)
    try:
        sys.modules["torch"] = types.SimpleNamespace(Tensor=Tensor)
        picture_device._LISTS["next"] = 0.0
        place = {"__name__": "fake.eye.concept_cycle", "picture_device": picture_device,
                 "types": types, "Tensor": Tensor, "Block": Block}
        exec("def run():\n"
             "    tags = types.SimpleNamespace(tags=[1, 2], _seen={'data': [1]})\n"
             "    run = types.SimpleNamespace(unexplained=[Tensor(Block(5, 2**21), 4)])\n"
             "    looks, cycle = [1, 2, 3], 4\n"
             "    return picture_device.cascade_size()\n", place)
        sizes = place["run"]()
        assert sizes["cascade_cycle"] == 4 and sizes["cascade_tags"] == 2
        assert sizes["cascade_lists"]["run.unexplained"] == {"n": 1, "own_mb": 0.0, "held_mb": 2.0}
    finally:
        if saved_torch is not None:
            sys.modules["torch"] = saved_torch
        else:
            sys.modules.pop("torch", None)
        picture_device._LISTS.clear()
        picture_device._LISTS.update(saved_next)
