# WARP3/warp2/work/side/tests/test_block_teaching_runs_in_a_child.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_block_teaching_runs_in_a_child.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/pairs.py (PairsStep), warp2/work/side/pairs_child.py (BlocksInChild),
#              warp2/train/block_pairs.py (BlockPairs.choose / teach / note).
#  Description:
#    train_pairs chooses its blocks in the runner and hands back a child body made of plain values (the Eye never
#    opens in the runner); the child teaches and hands back each part's check; after the child the runner moves the
#    walk on, notes the blocks and says it. With nothing chosen, or WARP3_PAIRS_INLINE=1, it runs here as before.
#  User intention (Andrew, 2026-11-08 15:39): "We can't have the program taking up the entire RAM of the device" -
#    train_pairs ran five hours inside the runner, which grew to 10 GB.
# ============================================================================
from __future__ import annotations

import pickle
from types import SimpleNamespace

import pytest

from warp2.train.block_pairs import BlockPairs, PairsReceipt
from warp2.work.side import asked_child
from warp2.work.side.pairs import PairsStep
from warp2.work.side.pairs_child import BlocksInChild

ROWS = {"code": ([[{"name": "a", "weight": 1.0, "holds": []}]], ["right"], [1.0])}
CHECK = {"code": {"normal": {"accuracy": 0.75}, "inverse": {"accuracy": 0.5}}}


class _Pairs:
    """Intention: a stand-in teacher that says what it was asked."""

    def __init__(self, by_domain):
        self.by_domain, self.noted = by_domain, []

    def choose(self, limit=0):
        return ["block"], self.by_domain, 5, 9

    def note(self, chosen, by_domain, checked, walked, of):
        self.noted.append((chosen, by_domain, checked, walked, of))
        return PairsReceipt(blocks=len(chosen), pairs=len(by_domain) + 1, domains=sorted(by_domain),
                            checked=checked, walked_to=walked, of=of)


@pytest.fixture
def world(tmp_path, monkeypatch):
    told = []
    pairs = _Pairs(ROWS)
    shared = SimpleNamespace(root=tmp_path, state=tmp_path / "state", pairs=pairs,
                             tell=lambda text, **kw: told.append(text))
    put_down = []
    monkeypatch.setattr(asked_child, "put_down_picture_work", lambda save=True: put_down.append(save))
    monkeypatch.delenv("WARP3_PAIRS_INLINE", raising=False)
    return SimpleNamespace(step=PairsStep(shared), pairs=pairs, told=told, put_down=put_down, monkeypatch=monkeypatch)


def test_the_teaching_goes_to_a_child_body_that_crosses_into_a_process(world):
    body = world.step.child()
    assert isinstance(body, BlocksInChild)
    again = pickle.loads(pickle.dumps(body))
    assert again.by_domain == {"code": ROWS["code"]} and again.state.endswith("state")


def test_the_child_teaches_and_hands_back_each_parts_check(world, monkeypatch):
    seen = []
    monkeypatch.setattr(BlockPairs, "teach", lambda self, by_domain: seen.append((str(self.state), by_domain)) or CHECK)
    assert world.step.child()() == {"checked": CHECK, "in_child": True}
    assert seen == [(str(world.step.shared.state), {"code": ROWS["code"]})]


def test_after_the_child_the_walk_and_blocks_are_noted_and_said(world):
    world.step.child()
    world.step.before_child()
    world.step.after_child({"checked": CHECK, "in_child": True})
    assert world.put_down == [True, False]
    assert world.pairs.noted == [(["block"], ROWS, CHECK, 5, 9)]
    assert world.told and "75%/50%" in world.told[0]
    assert world.step.level({"checked": CHECK}) == 0.75


def test_a_failed_child_notes_nothing(world):
    world.step.child()
    world.step.after_child(None)
    assert world.pairs.noted == [] and world.told == []


def test_nothing_chosen_or_inline_runs_here(world):
    world.pairs.by_domain = {}
    assert world.step.child() is None
    world.pairs.by_domain = ROWS
    world.monkeypatch.setenv("WARP3_PAIRS_INLINE", "1")
    assert world.step.child() is None


def test_train_step_is_choose_teach_note(monkeypatch, tmp_path):
    calls = []
    teacher = BlockPairs.__new__(BlockPairs)
    teacher.state = tmp_path
    monkeypatch.setattr(BlockPairs, "choose", lambda self, limit=0: (calls.append("choose"), (["b"], ROWS, 3, 4))[1])
    monkeypatch.setattr(BlockPairs, "teach", lambda self, rows: (calls.append("teach"), CHECK)[1])
    monkeypatch.setattr(BlockPairs, "note", lambda self, *a: (calls.append("note"), a)[1])
    assert teacher.train_step() == (["b"], ROWS, CHECK, 3, 4)
    assert calls == ["choose", "teach", "note"]
