# WARP2/warp2/parts/tests/test_blame.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/parts/tests/test_blame.py
#  Used by   : pytest.
#  Uses      : warp2/parts/{blame,web}.py, warp2/train/weights.py.
#  Description:
#    Blame held to landing on the part: a complaint that names a function
#    blames that function's shape and nothing else; parts that change together
#    are remembered as a group and shown in the web; a part example of a shape
#    that keeps getting blamed weighs more in training.
#  User intention (Andrew, 2026-09-23): refine "the smallest parts and how they
#    interact"; the mistake sets the weight.
# ============================================================================
from __future__ import annotations

from warp2.parts.blame import PartBlame, named
from warp2.parts.web import PartWeb

BEFORE = "def keep(n):\n    return n + 1\n\n\ndef hold(n):\n    return max(1, n)\n"
AFTER = "def keep(n):\n    return n + 2\n\n\ndef hold(n):\n    return max(2, n)\n"


def test_a_complaint_blames_the_part_it_names():
    assert named(["parameter declared and never used: hold(context); use it",
                  "returns its own argument unchanged: Holder.back"]) == {"hold", "back"}
    assert named(["the file's header is missing its own pathway"]) == set()


def test_the_blamed_shape_is_counted_and_groups_are_remembered(tmp_path):
    blame = PartBlame(tmp_path)
    said = blame.judged("p.py", AFTER, ["parameter declared and never used: hold(context)"])
    assert said["blamed"] == ["hold"]
    rates = sorted(blame.blame.values())
    assert rates == [[1, 0], [1, 1]]
    blame.judged("p.py", AFTER, [], previous=BEFORE)
    assert blame.changes_with("p.py::keep") == ["p.py::hold"]
    web = PartWeb(blame=PartBlame(tmp_path)).of(AFTER, "p.py", "keep")
    assert "has changed together with: p.py::hold" in PartWeb.says(web)


def test_a_part_of_a_shape_that_keeps_failing_weighs_more(tmp_path):
    from warp2.train.weights import Weighing
    blame = PartBlame(tmp_path)
    bad = "def hold(n, context):\n    return max(1, n)\n"
    for _ in range(6):
        blame.judged("p.py", bad, ["parameter declared and never used: hold(context)"])
        blame.judged("q.py", "def ok(values):\n    return sorted(values)\n", [])
    weighing = Weighing(blame=blame)
    failing = {"kind": "part", "response": "# path: p.py\n" + bad}
    fine = {"kind": "part", "response": "# path: q.py\ndef ok(values):\n    return sorted(values)\n"}
    assert weighing.by_shape(failing) > 1.0 > weighing.by_shape(fine)
    assert weighing.by_shape({"kind": "test", "response": bad}) == 1.0


def test_a_change_that_broke_another_part_is_kept_and_shown(tmp_path):
    """Intention: parts in groups — what a change here has broken elsewhere."""
    blame = PartBlame(tmp_path)
    blame.broke("p.py", "q.py")
    assert PartBlame(tmp_path).breaks("p.py") == ["q.py"] and blame.changes_with("p.py::keep") == []
    web = PartWeb(blame=PartBlame(tmp_path)).of(AFTER, "p.py", "keep")
    assert "changing this file has broken the proof of: q.py" in PartWeb.says(web)


def test_only_proofs_a_change_reached_are_stale(tmp_path):
    import os
    from warp2.parts.reach import Reach
    from warp2.store.store import Store
    store = Store(tmp_path / "state", run="r", view_path=tmp_path / "v.sqlite3")
    for name in ("a.py", "b.py", "test_a.py", "c.py"):
        (tmp_path / name).write_text("x = 1\n", encoding="utf-8")
    store.assert_fact("a.py", "has", attr="verified_by", value="test_a.py")
    store.assert_fact("a.py::f", "depends_on", obj="b.py::g")
    store.assert_fact("c.py::h", "depends_on", obj="b.py::g")
    reach = Reach(tmp_path, store, tmp_path / "state")
    assert reach.stale() == []
    os.utime(tmp_path / "b.py", (4102444800, 4102444800))
    assert reach.stale() == [("a.py", "test_a.py", ["b.py"])]
    reach.done("a.py")
    os.utime(tmp_path / "b.py", (1, 1))
    assert Reach(tmp_path, store, tmp_path / "state").stale() == []
