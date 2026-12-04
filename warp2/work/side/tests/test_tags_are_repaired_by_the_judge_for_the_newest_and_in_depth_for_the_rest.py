# WARP3/warp2/work/side/tests/test_tags_are_repaired_by_the_judge_for_the_newest_and_in_depth_for_the_rest.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/
#              test_tags_are_repaired_by_the_judge_for_the_newest_and_in_depth_for_the_rest.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/tags/{repair,apply,types}.py; warp2/work/side/{tag_repair,turn_judge,turns}.py;
#              warp2/room/side_step_jobs.py; warp2/store/store.py.
#  Description:
#    A thing written before a tag type existed gets that type's tag when it is repaired, and what it already has is
#    left alone. The judge of everything new repairs the tags of the things its new turns were about, and gives
#    the check family its verdict. The deep repair goes over the whole KG a stretch a turn, keeps its place, and
#    begins again at the end. It is a step of the warp and is done in spare memory too.
#  User intention (Andrew, 2026-12-04 01:17): "Let's have tag repair happen on the judge step and keep it elsewhere
#    in a deeper way the judge will be for the newest and the other will be for older things."
# ============================================================================
from __future__ import annotations

import json

from warp2.tags import repair
from warp2.work.side.tag_repair import TagRepairStep


def _store(tmp_path):
    """Intention: a real store with two things written BEFORE any tag type was made, then a type and an applier."""
    from warp2.store.store import Store, store_home
    from warp2.tags.apply import Applier
    from warp2.tags.types import TypeBook
    store = Store(store_home(tmp_path / "state"), run="repair", view_path=tmp_path / "view.sqlite3")
    store.assert_fact("a.py", "has", attr="status", value="built")
    store.assert_fact("b.py", "has", attr="status", value="planned")
    book = TypeBook(store.state)
    assert book.declare("is_built", "write", {"when": {"attr": "status"}, "gives": {"attr": "is_built", "value": "$value"}},
                        "Andrew", "")["made"]
    assert book.declare("was_checked", "check", {"when": {"kind": "make_code"}, "gives": {"attr": "was_checked", "value": "$kind"}},
                        "Andrew", "")["made"]
    store.applier = Applier(store, book)
    return store


class _Shared:
    """Intention: what a step reads of the runner."""

    def __init__(self, state, store) -> None:
        self.state, self.root, self.told = state, state.parent, []
        self.loop = type("Loop", (), {"store": store, "fleet": None})()

    def tell(self, said: str, **more) -> None:
        self.told.append(said)


def test_a_thing_older_than_a_tag_type_gets_its_tag_when_repaired(tmp_path):
    """Intention: what the types say now is put on; what is there is left; a name the KG holds nothing of is not a thing."""
    store = _store(tmp_path)
    try:
        assert store.current(subject="a.py", attr="is_built") == []
        assert repair.repair_thing(store, "a.py") >= 1
        assert store.current(subject="a.py", attr="is_built")[0]["value"] == "built"
        assert repair.repair_thing(store, "a.py") == 0, "already right: nothing is put on twice"
        assert repair.repair_thing(store, "never written") == 0 and repair.repair_thing(store, "tag:x") == 0
        assert repair.after_a_check(store, "a.py", "make_code", True) == 1
        assert store.current(subject="a.py", attr="was_checked")[0]["value"] == "make_code"
    finally:
        store.close()


def test_the_deep_repair_goes_over_the_whole_kg_keeps_its_place_and_begins_again(tmp_path):
    """Intention: older things are reached behind the judge, and a round that ends starts the next."""
    from warp2.room import side_step_jobs
    from warp2.work.side.turns import ORDER
    store = _store(tmp_path)
    try:
        step = TagRepairStep(_Shared(tmp_path / "state", store))
        said = step.body()
        assert said["tags_put_on"] >= 2 and said["left_in_round"] == 0 and said["round"] == 0
        assert store.current(subject="b.py", attr="is_built")[0]["value"] == "planned"
        again = step.body()
        assert again["round"] == 1 and again["tags_put_on"] == 0 and again["looked"] == again["things"]
        assert TagRepairStep in ORDER and "repair_the_tags" in side_step_jobs.BODIES
        assert side_step_jobs.more_left("repair_the_tags", {"left_in_round": 5})
        assert not side_step_jobs.more_left("repair_the_tags", {"left_in_round": 0})
    finally:
        store.close()


def test_the_judge_repairs_the_tags_of_what_its_new_turns_were_about(tmp_path):
    """Intention: the newest things are repaired as the judge reads them, and its verdict reaches the check family."""
    from warp2.work.side.turn_judge import JudgeTurnsStep

    class _Judge(JudgeTurnsStep):
        def names(self) -> list:
            return ["small", "large"]

        def room(self, judge: str) -> int:
            return 40000   # fault: ok a stand-in model's prompt room, in characters

        def ask(self, judge: str, prompt: str) -> str:
            return "1. IMPROVED - the file was built"

    store = _store(tmp_path)
    try:
        state = tmp_path / "state"
        step = _Judge(_Shared(state, store))
        step.body()                                              # the first look stands at the journal's end
        (state / "journals").mkdir(parents=True, exist_ok=True)
        with (state / "journals" / "continuous.jsonl").open("a", encoding="utf-8") as out:
            out.write(json.dumps({"seq": 2, "verb": "make_code", "outcome": "ok", "target": "a.py",
                                  "value": {"artifact": "b.py", "wrote": 1}, "stamp": {"model": "small"}}) + "\n")
        said = step.body()
        assert said["judge"] == "large" and said["improved"] == 1 and said["tags_repaired"] >= 3
        assert store.current(subject="a.py", attr="is_built")[0]["value"] == "built"
        assert store.current(subject="b.py", attr="is_built")[0]["value"] == "planned"
        assert store.current(subject="a.py", attr="was_checked")[0]["value"] == "make_code"
    finally:
        store.close()
