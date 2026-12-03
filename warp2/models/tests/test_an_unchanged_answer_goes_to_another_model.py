# WARP3/warp2/models/tests/test_an_unchanged_answer_goes_to_another_model.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_an_unchanged_answer_goes_to_another_model.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : warp2/models/worker.py (Worker, NOTHING_CHANGED),
#              warp2/models/fleet.py, warp2/store/{store,tagnet}.py.
#  Description:
#    A model that hands back the very file that was already refused has given
#    no new answer. That is the same as giving no file, so the second model is
#    asked - it was not, and the door refused the same bytes again.
#  User intention (Andrew):
#    2026-09-11: when a mistake is made the task is tried again "until a set
#    amount of times has been met and it changes models".
#    2026-11-04: "Then get on the fixes."
# ============================================================================
from __future__ import annotations

from warp2.models.fleet import Fleet
from warp2.models.worker import NOTHING_CHANGED, Worker
from warp2.store.store import Store
from warp2.store.tagnet import TagNet

PREVIOUS = ("# path: projects/shrink.py\n"
            "def hold(number):\n"
            "    return number\n")
CHANGED = ("# path: projects/shrink.py\n"
           "def hold(number):\n"
           "    return max(1, number)\n")
ITEM = {"item": "work:build:projects/shrink.py", "kind": "build",
        "target": "projects/shrink.py"}
SLICE = {"text": "# context for projects/shrink.py\nit holds the number at one",
         "context": {"proves_intention": "hold the number at one",
                     "previous": PREVIOUS.split("\n", 1)[1]},
         "obligations": ""}


class _Door:
    """Intention: a gate that refuses only an unchanged file, so the test is about that one refusal."""

    def judge(self, row: dict) -> dict:
        """Intention: the same words the real clause says, for the same bytes."""
        same = str(row.get("content") or "").strip() == SLICE["context"]["previous"].strip()
        return {"issues": [f"this is {NOTHING_CHANGED}; change it"] if same else []}


def _fleet(tmp_path):
    """Intention: a real fleet over an empty store."""
    store = Store(tmp_path / "state", run="worker", view_path=tmp_path / "view.sqlite3")
    return Fleet(TagNet(store))


def test_an_unchanged_answer_is_worth_another_model():
    """Intention: the rule itself - an unchanged file is treated as no file."""
    attempt = {"files": {"projects/shrink.py": PREVIOUS},
               "issues": [f"this is {NOTHING_CHANGED}; change it"]}
    assert Worker._worth_escalating(attempt)


def test_the_second_model_is_asked_when_the_first_changed_nothing(tmp_path):
    """Intention: the first model hands back the refused file; the second model's changed file is the one returned."""
    fleet = _fleet(tmp_path)
    asked = []

    def model(name, answer):
        def ask(prompt):
            asked.append(name)
            return "```python\n" + answer + "```"
        return ask

    fleet.enlist("first", ask=model("first", PREVIOUS), kinds=("build",))
    fleet.enlist("second", ask=model("second", CHANGED), kinds=("build",))
    fleet.choose = lambda kind, stream="": "first"
    result = Worker(fleet, gate=_Door()).do(ITEM, SLICE)
    assert asked == ["first", "second"]
    assert result["model"] == "second"
    assert result["escalated_from"] == "first"
    assert result["issues"] == []


def test_other_refusals_keep_the_old_rule():
    """Intention: only an unchanged file is added; a refusal not on the list still stops at one model."""
    attempt = {"files": {"projects/shrink.py": CHANGED},
               "issues": ["empty function bodies"]}
    assert not Worker._worth_escalating(attempt)
