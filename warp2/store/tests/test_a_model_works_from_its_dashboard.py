# WARP3/warp2/store/tests/test_a_model_works_from_its_dashboard.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_a_model_works_from_its_dashboard.py
#  Used by   : pytest.
#  Uses      : warp2/store/dashboard.py, warp2/store/web_membership.py.
#  Description:
#    The model dashboard: the slice decides what a model sees, the web each
#    fact is in decides the panel it shows up in, every key the slice gave is
#    kept, the board names what the model can do, and closing it keeps nothing.
#  User intention (Andrew, 2026-07-12): "Each model should see the model
#    dashboard that is filled in by the kg. They should be reset after every
#    task." 2026-11-11 11:13: "there is already a system to narrow down what
#    part of the kg goes to the model dashboard it is the same system".
#    BUILD_LOG 1516.
# ============================================================================
from __future__ import annotations

from warp2.store.dashboard import Dashboard


class FakeContext:
    """A selector that returns a fixed slice, as Context.slice does."""

    def __init__(self, items):
        self.items, self.asked = items, []

    def slice(self, focus, budget=0, config=None, action_kind=None, work_id=""):
        self.asked.append((focus, action_kind, work_id))
        return {"focus": focus, "budget": budget, "used": len(self.items), "available": len(self.items),
                "items": list(self.items), "recipes": [{"recipe": "recipe:add", "about": ["a.py"], "summary": ""}],
                "procedural": [], "seconds": {}}

    def render(self, sliced):
        return f"# context for {sliced['focus']}"


ITEMS = [
    {"key": 1, "subject": "a.py", "relation": "contains", "attr": None, "object": "a.py::f", "value": None},
    {"key": 2, "subject": "recipe:add", "relation": "has", "attr": "summary", "object": None, "value": "adds"},
    {"key": 3, "subject": "concept:sum", "relation": "has", "attr": "logic:implies", "object": None, "value": "x"},
    {"key": 4, "subject": "a.py", "relation": "has", "attr": "user_intention", "object": None, "value": "add numbers"},
    {"key": 5, "subject": "word:add", "relation": "has", "attr": "meaning", "object": None, "value": "plus"},
]


def test_the_slice_fills_the_board_and_each_web_gives_its_panel():
    context = FakeContext(ITEMS)
    board = Dashboard(context, model="coder").compose("a.py", kind="revise", work_id="work:revise:a.py")
    assert context.asked == [("a.py", "revise", "work:revise:a.py")], "the slice is asked about the unit's focus"
    assert [i["key"] for i in board["structure"]] == [1]
    assert [i["key"] for i in board["available_actions"]] == [2]
    assert [i["key"] for i in board["task_path"]] == [3]
    assert [i["key"] for i in board["intention_line"]] == [4]
    assert {i["key"] for i in board["context"]} == {4, 5} and all(i["web"] for i in board["context"])
    assert board["items"] == ITEMS and board["used"] == 5, "every key the slice gave is kept as it was"
    assert board["model"] == "coder" and board["abilities"]["proven_code"] == ["recipe:add"]
    assert "what you can do here: recipe:add" in board["text"] and "where this sits: a.py" in board["text"]


def test_closing_a_board_keeps_nothing_for_the_next_unit():
    dashboard = Dashboard(FakeContext(ITEMS))
    first = dashboard.compose("a.py")
    assert dashboard.close(first) == {"reset": True, "focus": "a.py", "model": ""}
    assert not [k for k in vars(dashboard) if k not in ("context", "model")], "the dashboard holds no board"
