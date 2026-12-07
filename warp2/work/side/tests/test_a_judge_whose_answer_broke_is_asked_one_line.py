# WARP3/warp2/work/side/tests/test_a_judge_whose_answer_broke_is_asked_one_line.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_judge_whose_answer_broke_is_asked_one_line.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turn_judge.py.
#  Description:
#    BUILD_LOG 2701. Live 2026-12-05: granite-4.1-3b had no count of what it can read, was handed all
#    133 held lines, and its answer broke (CUDA out of memory). Nothing was kept, so the same judge got
#    the same lines again and broke again. Now a judge whose answer broke is asked one line next time,
#    the seat moves on to the next judge, every line keeps its place, and the error still goes on.
#  User intention (Andrew, 2026-12-04): "each model take turns playing the role of judged".
# ============================================================================
"""A judge whose answer broke read nothing: one line next time, and the next judge takes the seat."""
from __future__ import annotations

import json

import pytest

from warp2.work.side.turn_judge import JudgeTurnsStep


class _Shared:
    """Intention: what the step reads of the runner - the state folder and where a told line goes."""

    # Intention: the runner's state folder and its root, with nothing told yet.
    def __init__(self, state) -> None:
        self.state, self.root, self.loop, self.told = state, state.parent, None, []

    # Intention: a told line, kept so the test can read what the step said.
    def tell(self, said: str, **more) -> None:
        self.told.append(said)


class _Judges(JudgeTurnsStep):
    """Intention: two stand-in judges; the first one's answer breaks as the live one did."""

    # Intention: the stand-in starts with nothing told or asked yet.
    def __init__(self, shared) -> None:
        super().__init__(shared)
        self.asked = []

    # Intention: the one stand-in judge's name.
    def names(self) -> list:
        return ["small", "big"]

    # Intention: the stand-in judge's room, small on purpose.
    def room(self, judge: str) -> int:
        return 40000   # fault: ok a stand-in model's prompt room, in characters

    # Intention: the stand-in judge's answer; the prompt it was handed is kept.
    def ask(self, judge: str, prompt: str) -> str:
        self.asked.append((judge, prompt))
        if judge == "big":
            raise RuntimeError("CUDA out of memory. Tried to allocate 11.38 GiB")
        return "\n".join(f"{at}. IMPROVED - made" for at in range(1, 99))


def _write(state, count: int, start: int = 1) -> None:
    """Intention: finished turns of the warp's own added to the journal, a line each."""
    folder = state / "journals"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "continuous.jsonl").open("a", encoding="utf-8") as out:
        for seq in range(start, start + count):
            out.write(json.dumps({"seq": seq, "verb": "index_tree", "outcome": "ok", "target": "work:queue",
                                  "value": {"seen": seq}}) + "\n")


def test_a_judge_whose_answer_broke_is_asked_one_line_and_the_seat_moves_on(tmp_path):
    """Intention: 'big' breaks on eight lines; the error goes on; 'small' is next and is handed all eight;
    'big' at its next seat is asked one line."""
    state = tmp_path / "state"
    step = _Judges(_Shared(state))
    step.body()   # the first turn only marks where the journal is; the seat passes to 'big'
    _write(state, 8)
    with pytest.raises(RuntimeError):
        step.body()
    kept = step.kept()
    assert kept["can_read"]["big"] == 1, "a judge whose answer broke read nothing"
    assert len(kept["held"]) == 8, "every line keeps its place"
    second = step.body()
    assert step.asked[-1][0] == "small", "the seat moves on, not the same judge again"
    assert second["judged"] == 8
    _write(state, 4, 9)
    with pytest.raises(RuntimeError):
        step.body()   # the stand-in 'big' still breaks; what matters is how much it was handed
    judge, prompt = step.asked[-1]
    assert judge == "big" and prompt.rstrip().endswith('1. index_tree on work:queue -> ok: {"seen": 9}'), \
        "one line for the judge whose answer broke"
    assert len(step.kept()["held"]) == 4
