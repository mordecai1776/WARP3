# WARP3/warp2/work/side/tests/test_a_judge_is_never_again_handed_what_it_broke_on.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_judge_is_never_again_handed_what_it_broke_on.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turn_judge.py.
#  Description:
#    BUILD_LOG 2745. Live 2026-12-06 18:38Z: qwen2.5-coder-1.5b-instruct was handed 306 lines (19,843 tokens)
#    and broke (CUDA out of memory, 17.60 GiB asked on an 8 GiB card). After a break a judge is asked one line
#    and doubles from there (BUILD_LOG 2641/2701) - which climbs back to the count it broke on. Now the count it
#    broke on is kept, and it is never again handed more than half of it.
#  User intention (Andrew, 2026-12-04): "each model take turns playing the role of judged".
# ============================================================================
"""A judge is never again handed as many lines as its answer broke on - at most half of that count."""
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


class _OneJudge(JudgeTurnsStep):
    """Intention: one stand-in judge whose answer breaks on more than `most` lines, as a card runs out of room."""

    # Intention: the stand-in starts with nothing told or asked yet.
    def __init__(self, shared, most: int) -> None:
        super().__init__(shared)
        self.most, self.asked = most, []

    # Intention: the one stand-in judge's name.
    def names(self) -> list:
        return ["coder"]

    # Intention: the stand-in judge's room, small on purpose.
    def room(self, judge: str) -> int:
        return 40000   # fault: ok a stand-in model's prompt room, in characters (root 200)

    # Intention: the stand-in judge's answer; the prompt it was handed is kept.
    def ask(self, judge: str, prompt: str) -> str:
        lines = [one for one in prompt.splitlines() if "index_tree on" in one]
        self.asked.append(len(lines))
        if len(lines) > self.most:
            raise RuntimeError("CUDA out of memory. Tried to allocate 17.60 GiB")
        return "\n".join(f"{at}. IMPROVED - made" for at in range(1, len(lines) + 1))


def _write(state, count: int, start: int = 1) -> None:
    """Intention: finished turns of other steps added to the journal, a line each."""
    folder = state / "journals"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "continuous.jsonl").open("a", encoding="utf-8") as out:
        for seq in range(start, start + count):
            out.write(json.dumps({"seq": seq, "verb": "index_tree", "outcome": "ok", "target": "work:queue",
                                  "value": {"seen": seq}}) + "\n")


def test_the_count_a_judge_broke_on_is_kept_and_never_reached_again(tmp_path):
    """Intention: the judge breaks on 100 lines; the count is kept; doubling from one line never reaches 100
    again - it stops at 50 - and no second break comes."""
    state = tmp_path / "state"
    step = _OneJudge(_Shared(state), most=60)
    step.body()   # the first turn only marks where the journal is
    _write(state, 100)
    with pytest.raises(RuntimeError):
        step.body()
    assert step.asked[-1] == 100
    assert step.kept()["broke_at"]["coder"] == 100, "the count it broke on is kept"
    for turn in range(12):
        _write(state, 100, 1000 + 100 * turn)
        step.body()   # no break: every count asked stays at or under half of what it broke on
    assert max(step.asked[1:]) == 50, "doubling climbs to half the count it broke on and no further"
    assert step.kept()["broke_at"]["coder"] == 100


def test_a_second_break_halves_again(tmp_path):
    """Intention: a judge that breaks again under the kept count has the smaller count kept."""
    state = tmp_path / "state"
    step = _OneJudge(_Shared(state), most=20)
    step.body()
    _write(state, 100)
    with pytest.raises(RuntimeError):
        step.body()
    broke = []
    for turn in range(12):
        _write(state, 100, 1000 + 100 * turn)
        try:
            step.body()
        except RuntimeError:
            broke.append(step.asked[-1])
    assert broke == [32], "it broke once more, on 32 lines (doubling 1, 2, ... 32)"
    assert step.kept()["broke_at"]["coder"] == 32
    assert max(step.asked[-4:]) <= 16
