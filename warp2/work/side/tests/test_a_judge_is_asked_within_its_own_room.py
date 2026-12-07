# WARP3/warp2/work/side/tests/test_a_judge_is_asked_within_its_own_room.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_judge_is_asked_within_its_own_room.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/turn_judge.py.
#  Description:
#    BUILD_LOG 2730. Live 2026-12-06 10:34Z: granite-4.1-3b had no count yet and was handed all ~150 held
#    lines, many cut for other judges' bigger rooms; its answer broke (CUDA out of memory, 11.53 GiB asked).
#    The step's own rule is that the lines a judge is given are the root of its room, each cut to the same.
#    Now no judge is asked more lines than that root, nor any line longer than it - with no count, or with a
#    count that doubled past it - and the lines not asked keep their place.
#  User intention (Andrew, 2026-12-04): "each model take turns playing the role of judged".
# ============================================================================
"""A judge is asked no more lines, and no longer lines, than the root of its own room."""
from __future__ import annotations

import json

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
    """Intention: one stand-in judge with a small room (root 10), answering every line it is handed."""

    # Intention: the stand-in starts with nothing told or asked yet.
    def __init__(self, shared) -> None:
        super().__init__(shared)
        self.asked = []

    # Intention: the one stand-in judge's name.
    def names(self) -> list:
        return ["small"]

    # Intention: the stand-in judge's room, small on purpose.
    def room(self, judge: str) -> int:
        return 100   # fault: ok a stand-in room in characters; its root is 10

    # Intention: the stand-in judge's answer; the prompt it was handed is kept.
    def ask(self, judge: str, prompt: str) -> str:
        self.asked.append(prompt)
        return "\n".join(f"{at}. IMPROVED - made" for at in range(1, 200))


def _numbered(prompt: str) -> list:
    """Intention: the numbered lines of a prompt."""
    return [line for line in prompt.splitlines() if line.split(".", 1)[0].isdigit()]


def test_a_judge_with_no_count_is_asked_only_the_root_of_its_room(tmp_path):
    """Intention: 30 held lines cut long (as for a bigger judge) - the judge with no count gets 10, each 10 long."""
    state = tmp_path / "state"
    step = _Judges(_Shared(state))
    step.body()
    held = [["other", "index_tree", f"t{at}", "x" * 311, []] for at in range(30)]
    kept = dict(step.kept(), held=held, can_read={})
    step.place().write_text(json.dumps(kept), encoding="utf-8")
    step.body()
    lines = _numbered(step.asked[-1])
    assert len(lines) == 10, "no more lines than the root of its room"
    assert all(len(line.split(". ", 1)[1]) <= 10 for line in lines), "no line longer than that root"
    assert len(step.kept()["held"]) == 20, "the lines not asked keep their place"


def test_a_count_doubled_past_the_room_is_still_held_to_it(tmp_path):
    """Intention: a count of 64 on a room whose root is 10 still asks 10."""
    state = tmp_path / "state"
    step = _Judges(_Shared(state))
    step.body()
    held = [["other", "index_tree", f"t{at}", f"line {at}", []] for at in range(25)]
    kept = dict(step.kept(), held=held, can_read={"small": 64})
    step.place().write_text(json.dumps(kept), encoding="utf-8")
    step.body()
    assert len(_numbered(step.asked[-1])) == 10
