# WARP3/warp2/work/side/tests/test_a_judge_is_asked_only_what_it_can_read.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_judge_is_asked_only_what_it_can_read.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turn_judge.py; warp2/train/outputs.py.
#  Description:
#    BUILD_LOG 2634. A judge that was asked and wrote no verdict that could be read is asked one line
#    next time; a judge that read lines is asked twice what it read. The lines not asked keep their
#    place. A judge that read nothing has failed as a judge, and that goes on its own record.
#  User intention (Andrew, 2026-12-04): "each model take turns playing the role of judged"; "All the wrong
#    should be added to eye and lora training."
# ============================================================================
"""A judge is asked only as many lines as it has shown it can read."""
from __future__ import annotations

import json

from warp2.train.outputs import Outputs
from warp2.work.side.turn_judge import JudgeTurnsStep


class _Shared:
    """Intention: what the step reads of the runner - the state folder and where a told line goes."""

    def __init__(self, state) -> None:
        self.state, self.root, self.loop, self.told = state, state.parent, None, []

    def tell(self, said: str, **more) -> None:
        self.told.append(said)


class _Judge(JudgeTurnsStep):
    """Intention: one stand-in judge; what it writes is handed in and can be changed between turns."""

    def __init__(self, shared, says: str) -> None:
        super().__init__(shared)
        self.says, self.asked = says, []

    def names(self) -> list:
        return ["small"]

    def room(self, judge: str) -> int:
        return 40000   # fault: ok a stand-in model's prompt room, in characters

    def ask(self, judge: str, prompt: str) -> str:
        self.asked.append(prompt)
        return self.says


def _write(state, count: int, start: int) -> None:
    """Intention: finished turns of the warp's own added to the journal, a line each."""
    folder = state / "journals"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "continuous.jsonl").open("a", encoding="utf-8") as out:
        for seq in range(start, start + count):
            out.write(json.dumps({"seq": seq, "verb": "index_tree", "outcome": "ok", "target": "work:queue",
                                  "value": {"seen": seq}}) + "\n")


def _lines(prompt: str) -> int:
    """Intention: how many numbered lines the judge was handed."""
    return sum(1 for line in prompt.splitlines() if line.split(". ", 1)[0].isdigit())


def test_a_judge_that_reads_nothing_is_asked_half_as_much_and_it_is_on_its_record(tmp_path):
    """Intention: eight lines, none read - four next time, then two, then one; nothing is lost; each is a failure."""
    state = tmp_path / "state"
    step = _Judge(_Shared(state), '#"')
    step.body()
    _write(state, 8, 1)
    first = step.body()
    assert first["asked"] == 8 and first["judged"] == 0 and first["held_for_the_next_judge"] == 8
    assert first["judge_can_read"] == 1
    asked = [step.body()["asked"] for _ in range(4)]
    assert asked == [1, 1, 1, 1], "one line after reading none (BUILD_LOG 2641), and never below it"
    assert step.body()["held_for_the_next_judge"] == 8, "the lines not asked keep their place"
    failed = [row for row in Outputs.for_state(state).rows("graded") if row.get("passed") is False]
    assert len(failed) == 6 and "wrote none that could be read" in json.dumps(failed[0])


def test_a_judge_that_reads_is_asked_twice_what_it_read(tmp_path):
    """Intention: asked one line and read it - two next time, then four; the held lines drain."""
    state = tmp_path / "state"
    step = _Judge(_Shared(state), '#"')
    step.body()
    _write(state, 8, 1)
    for _ in range(4):
        step.body()
    step.says = "\n".join(f"{at}. IMPROVED - made" for at in range(1, 9))
    one = step.body()
    assert one["asked"] == 1 and one["judged"] == 1 and one["judge_can_read"] == 2
    two = step.body()
    assert two["asked"] == 2 and two["judged"] == 2 and two["judge_can_read"] == 4
    three = step.body()
    assert three["asked"] == 4 and three["held_for_the_next_judge"] == 1
    assert _lines(step.asked[-1]) == 4
