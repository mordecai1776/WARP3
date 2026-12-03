# WARP3/warp2/work/side/tests/test_the_warp_mines_the_lab.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_warp_mines_the_lab.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/lab_mine.py, warp2/work/side/turns.py.
#  Description:
#    The mine is one of the warp's own steps; it runs in a child made of plain values; with no state it runs
#    nothing in a child; the thread is told only when a setting was proven, noise got through, or the limit came.
#  User intention (Andrew, 2026-11-28 13:10): "so it is not done finish it".
# ============================================================================
"""The warp's step for the lab's mine."""
from __future__ import annotations

import pickle

from warp2.work.side.lab_mine import LabMineTurn, MineTheLabStep
from warp2.work.side.turns import ORDER


class _Shared:
    def __init__(self, state=None, root=""):
        self.state, self.root, self.told = state, root, []

    def tell(self, words, **more):
        self.told.append(words)


def test_the_mine_is_one_of_the_warps_own_steps_and_its_turn_crosses_into_a_child(tmp_path):
    assert MineTheLabStep in ORDER and MineTheLabStep.verb == "mine_the_lab"
    step = MineTheLabStep(_Shared(tmp_path / "state", tmp_path))
    turn = step.child()
    assert isinstance(turn, LabMineTurn) and turn.state == str(tmp_path / "state") and turn.root == str(tmp_path)
    again = pickle.loads(pickle.dumps(turn))
    assert (again.root, again.state) == (turn.root, turn.state)
    assert MineTheLabStep(_Shared(None)).child() is None
    assert MineTheLabStep(_Shared(tmp_path / "state")).child().root == str(tmp_path)        # the warp's folder is the state's own parent


class _Store:
    def __init__(self):
        self.facts = []

    def assert_fact(self, subject, relation, obj=None, attr=None, value=None, **more):
        self.facts.append((subject, relation, attr, value))


class _Loop:
    def __init__(self):
        self.store = _Store()


def test_what_the_mine_proves_is_written_into_the_knowledge_graph_and_a_quiet_turn_writes_nothing():
    shared = _Shared("state")
    shared.loop = _Loop()
    step = MineTheLabStep(shared)
    step.after_child({"readings": 7, "won": [], "nulls_won": 0, "at_limit": "", "best": {}})
    assert shared.loop.store.facts == []
    step.after_child({"readings": 3, "won": ["train.learning_rate = 0.001"], "nulls_won": 0, "at_limit": "", "best": {"train.learning_rate": 0.001}})
    attrs = [attr for _s, _r, attr, _v in shared.loop.store.facts]
    assert attrs == ["lab_best_settings", "lab_proved_setting"] and all(s == "component:eye" and r == "has" for s, r, _a, _v in shared.loop.store.facts)
    step.after_child({"readings": 0, "won": [], "nulls_won": 0, "at_limit": "nothing told apart", "best": {"train.learning_rate": 0.001}})
    assert [attr for _s, _r, attr, _v in shared.loop.store.facts][-1] == "lab_mine_at_its_limit"
    MineTheLabStep(_Shared("state")).to_the_kg({"won": ["x"], "best": {}})          # no store (a stand-in): nothing, and no error


def test_the_thread_is_told_only_when_something_happened():
    shared = _Shared("state")
    step = MineTheLabStep(shared)
    step.after_child({"readings": 7, "won": [], "nulls_won": 0, "at_limit": "", "best": {}})
    assert shared.told == []
    step.after_child({"readings": 3, "won": ["train.learning_rate = 0.001"], "nulls_won": 1, "at_limit": "nothing told apart", "best": {"train.learning_rate": 0.001}})
    assert len(shared.told) == 3 and "proved a better setting" in shared.told[0] and "cannot matter" in shared.told[1] and "limit" in shared.told[2]
    step.after_child("not a dict")
    assert len(shared.told) == 3


def test_the_mines_turn_is_long_enough_to_teach_to_rest():
    """BUILD_LOG 2388: with no measure of its own the step's turn was 30 s (the trainers' cap by a 0.05 share), and
    the mine cuts each teaching at its turn."""
    from types import SimpleNamespace
    from warp2.work.side.lab_mine import MineTheLabStep
    from warp2.work.side.true_image_lessons import UNTRAINED_TURN_SECONDS
    from warp2.work.side.turns import SideTurns
    step = MineTheLabStep(SimpleNamespace(state=None, root=""))
    step.share = 0.05
    assert SideTurns._turn_seconds(step) == float(UNTRAINED_TURN_SECONDS)

