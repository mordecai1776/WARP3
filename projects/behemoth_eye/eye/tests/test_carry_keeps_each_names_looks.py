# Pathway: projects/behemoth_eye/eye/tests/test_carry_keeps_each_names_looks.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: eye/hierarchy/carry.py, eye/hierarchy/summary.py, eye/save_pace.py, warp2/record/kept_file.py; torch.
# Description: After a save, only the names whose own looks moved come due - the carry keeps each name's looks.
# User intention: Andrew, 2026-11-08: "It says its still not running fix it" (BUILD_LOG 1445, 1721, 2207).
import importlib
from types import SimpleNamespace

import torch

from projects.behemoth_eye.eye.hierarchy.carry import Carry
from projects.behemoth_eye.eye.save_pace import ChangedFiles
from warp2.record.kept_file import write_kept
summary = importlib.import_module("projects.behemoth_eye.eye.hierarchy.summary")


class SmallBook:
    """Intention: the least book mixes() reads - names, sets, each name's look count, and a mix per name."""

    def __init__(self, counts, sets):
        names = list(counts)
        self.train = SimpleNamespace(names=names, index={n: i for i, n in enumerate(names)},
                                     single={"n": torch.tensor([counts[n] for n in names])})
        self.held = SimpleNamespace(index={}, single={"n": torch.tensor([])})
        self.sets = sets

    def mix(self, name):
        """Intention: every name explains itself fully, so a worked-out mix is easy to see."""
        return {"parts": {name: 1.0}, "held": 1.0}


def saved_and_carried(tmp_path, side):
    """Intention: write a summary side and its carry the way warp_eye.save does, then read the carry back."""
    data = {"concepts": side, "actions": dict(side)}
    write_kept(tmp_path / "hierarchy.json", data)
    carry = Carry(tmp_path)
    carry.write(data, ChangedFiles._digest_of_file(tmp_path / "hierarchy.json"))
    return carry.read(lambda: (_ for _ in ()).throw(AssertionError("the carry must be used")))


def test_the_carry_keeps_each_names_looks(tmp_path):
    first = summary.mixes(SmallBook({"a": 3, "b": 5, "c": 7}, sets=1), {"mixes_ended": -1000.0}, clock=lambda: 0.0)
    assert first["mixes_looks"] == {"a": 3, "b": 5, "c": 7}
    before = saved_and_carried(tmp_path, first)
    assert before["concepts"]["mixes_looks"] == {"a": 3, "b": 5, "c": 7}


def test_after_a_carried_save_only_the_moved_name_comes_due(tmp_path):
    first = summary.mixes(SmallBook({"a": 3, "b": 5, "c": 7}, sets=1), {"mixes_ended": -1000.0}, clock=lambda: 0.0)
    before = saved_and_carried(tmp_path, first)["concepts"]
    second = summary.mixes(SmallBook({"a": 3, "b": 6, "c": 7}, sets=2), before, clock=lambda: 0.0)
    assert second["mixes_due"] == 1
