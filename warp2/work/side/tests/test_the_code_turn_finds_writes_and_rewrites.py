# WARP2/warp2/work/side/tests/test_the_code_turn_finds_writes_and_rewrites.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/side/tests/test_the_code_turn_finds_writes_and_rewrites.py
#  Used by   : pytest.
#  Uses      : warp2/work/side/make_code.py, warp2/makers/*.
#  Description:
#    One code turn: a task and an example looked for, the task written and
#    fixed, a solved task written another way - each said in the thread; with
#    no model, the looking still happens and the rest says why not; the turn
#    is one of the side steps.
#  User intention (Andrew, 2026-11-08 20:44): code "should be looking for new
#    types of code ... looking for examples as well, the same as games."
#    (BUILD_LOG 1466.)
# ============================================================================
from __future__ import annotations

import json

from warp2.makers.code_tasks import Shelf
from warp2.work.side.make_code import MakeCodeStep

TASK = {"cases": [{"uuid": "a", "property": "double", "input": {"n": 2}, "expected": 4},
                  {"uuid": "b", "property": "double", "input": {"n": 3}, "expected": 6}]}


class _Net:
    """Intention: Exercism and Rosetta Code as the test says they are."""

    def json(self, url):
        return json.loads(self.text(url))

    def text(self, url):
        if "contents/exercises" in url:
            return json.dumps([{"name": "double", "type": "dir"}])
        if "canonical-data" in url:
            return json.dumps(TASK)
        if "description.md" in url:
            return "Double a number."
        if "api.php" in url:
            return json.dumps({"query": {"categorymembers": [{"title": "Doubling"}]}})
        return "=={{header|Python}}==\n<syntaxhighlight lang=\"python\">print([2 * n for n in range(3)])</syntaxhighlight>\n"


class _Fleet:
    def __init__(self, answers):
        self.answers = list(answers)

    def names(self, kind=""):
        return ["m"]

    def choose(self, kind, stream=""):
        return "m"

    def ask(self, name, prompt):
        return self.answers.pop(0) if self.answers else ""


class _Shared:
    def __init__(self, state, fleet):
        self.root, self.state, self.told = state, state, []
        self.loop = type("L", (), {"fleet": fleet})()

    def tell(self, said, **fields):
        self.told.append(said)


class _Step(MakeCodeStep):
    def asker(self):
        return _Net()


def test_one_code_turn_looks_writes_and_rewrites(tmp_path):
    """Intention: the task is taken with its licence, written right, then written another way and kept."""
    fleet = _Fleet(["```python\ndef double(n):\n    return n * 2\n```",
                    "```python\ndef double(n):\n    out = 0\n    for _ in range(2):\n        out += n\n    return out\n```"])
    shared = _Shared(tmp_path, fleet)
    said = _Step(shared).body()
    assert said["looked"]["task"]["took"] == "double" and said["looked"]["example"]["took"] == "Doubling"
    assert said["wrote"]["right"] == 1.0 and said["rewrote"]["kept"] is True
    assert "took task double" in shared.told[0] and "wrote double: 100%" in shared.told[0]
    assert Shelf(tmp_path, "solutions").get("double")["share"] == 1.0
    assert _Step(shared).level(said) == 1.0
    assert said["seen_ways"]["comprehension"] == 1 and "ways in the examples seen" in shared.told[0]


def test_with_no_model_the_turn_still_looks_and_says_why_not(tmp_path):
    """Intention: looking needs no model; writing does, and says so."""
    shared = _Shared(tmp_path, None)
    said = _Step(shared).body()
    assert said["looked"]["task"]["took"] == "double" and said["wrote"]["why"] == "no model takes build work"


def test_the_code_turn_is_a_side_step():
    """Intention: it has its turn among the side steps."""
    from warp2.work.side.turns import ORDER
    assert MakeCodeStep in ORDER
