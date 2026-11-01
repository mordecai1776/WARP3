# WARP2/warp2/tags/tests/test_tags.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/tests/test_tags.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat).
#  Uses      : warp2/tags/*, warp2/store/store.py, warp2/webs/{web_tags,use_links}.py,
#              warp2/train/tag_skill.py.
#  Description:
#    The tag system proven part by part: the three types and their ids; tags
#    nesting as deep as asked, signatures signed and tagged; every kind of
#    fact written as tags and read back exactly; the KG converted from the
#    old lane with nothing lost, carrying on when stopped; tag types made only
#    through the door, loops refused; the applier applying by rule; the
#    dehydrated form read and written; proposals judged by every model; web
#    tags keeping their names; the use record in tags; the tag skill rows.
#  User intention (Andrew, 2026-09-24): every part proven before it goes live.
# ============================================================================
from __future__ import annotations

import json


def _store(tmp_path, old: bool = False):
    """Intention: a real store; `old` makes it start on the old fact lane, as Andrew's does now."""
    from warp2.store.store import Store, store_home
    home = store_home(tmp_path / "state")
    if old:
        (home / "facts").mkdir(parents=True, exist_ok=True)
        (home / "facts" / "facts.jsonl").write_text("")
    return Store(home, run="tags", view_path=tmp_path / "view.sqlite3")


def test_ids_come_from_content_and_nest_forever():
    """Intention: the same content, the same id; a tag holds a tag holds a tag, as deep as asked."""
    from warp2.tags.tree import Read, Tree
    tree = Tree()
    at = tree.sig("leaf")
    for depth in range(200):
        at = tree.tag("thing", at) if depth == 0 else tree.tag(at, tree.sig(depth))
    again = Tree()
    at2 = again.sig("leaf")
    for depth in range(200):
        at2 = again.tag("thing", at2) if depth == 0 else again.tag(at2, again.sig(depth))
    assert Read(tree.records).id(at) == Read(again.records).id(at2)
    assert tree.sig("leaf") == 0, "a signature is kept once"


def test_signatures_can_be_signed_and_tagged():
    """Intention: a signature carries a signature and a tag of its own."""
    from warp2.tags.tree import Read, Tree
    tree = Tree()
    stamp = tree.sig("2026-09-24T00:00:00")
    tree.on("run", "the probe", stamp)
    tree.tag(tree.tag("why", tree.sig("checked")), stamp)
    assert Read(tree.records).on(stamp) == {"run": "the probe", "why": "checked"}


def test_every_kind_of_fact_comes_back_exactly(tmp_path):
    """Intention: relations, attributes with and without a value, big values, confidence, ends — all as they were."""
    store = _store(tmp_path)
    assert type(store.lane).__name__ == "TagLane", "a new workspace starts in tags"
    store.assert_fact("a.py", "depends_on", "b.py", confidence=7)
    store.assert_fact("a.py", "has", attr="status", value="built")
    store.assert_fact("a.py", "has", attr="status", value="done")
    store.assert_fact("a.py", "has", attr="flag")
    store.assert_fact("c", "has", attr="body", value="x" * 9000)
    # Intention: a relation that also carries a value (the model trials do)
    # and a relation with a property name — found missing on the live KG.
    store.assert_fact("eval:m", "supports", "trial:1", value='{"outcome": "ok"}')
    store.assert_fact("a.py", "defines", "a.py::f", attr="line")
    live = store.view.rows("SELECT key, subject, relation, object, attr, value, evidence, confidence, "
                           "valid_from, valid_to, reason FROM fact ORDER BY id")
    store.rebuild()
    again = store.view.rows("SELECT key, subject, relation, object, attr, value, evidence, confidence, "
                            "valid_from, valid_to, reason FROM fact ORDER BY id")
    assert live == again and len(live) == 7
    first = json.loads(store.lane.path.read_text(encoding="utf-8").splitlines()[0])
    assert set(first) >= {"tags", "act", "hash", "prev", "seq", "ts"} and "row" not in first
    store.close()


def test_the_old_lane_is_eaten_with_nothing_lost_and_carries_on(tmp_path):
    """Intention: converted, checked, set aside, the view built; stopping part way loses nothing."""
    from warp2.tags import convert
    from warp2.tags.lane import on_tags
    store = _store(tmp_path, old=True)
    assert type(store.lane).__name__ == "Journal"
    for i in range(40):
        store.assert_fact(f"f{i}", "has", attr="status", value="built")
        store.assert_fact(f"f{i}", "has", attr="status", value="done")
        store.assert_fact(f"f{i}", "supports", f"g{i}")
    before = store.view.rows("SELECT key, valid_from, valid_to, reason, value FROM fact ORDER BY key, valid_from")
    home = store.state
    store.close()
    lines = (home / "facts" / "facts.jsonl").read_text(encoding="utf-8").splitlines()
    (home / "facts" / "facts.jsonl").write_text("\n".join(lines[:50]) + "\n")
    part = convert.convert(home, say=lambda _t: None)
    assert part["did"] == "converted" and part["written"] == 50
    (home / "facts" / "facts.jsonl").write_text("\n".join(lines) + "\n")
    rest = convert.convert(home, say=lambda _t: None)
    assert rest["did"] == "converted" and rest["written"] == len(lines) - 50 and rest["differ"] == 0
    convert.set_aside(home, say=lambda _t: None)
    assert on_tags(home) and not (home / "facts").exists() and any((home / "archive").iterdir())
    from warp2.store.store import Store
    again = Store(home, run="after", view_path=tmp_path / "view2.sqlite3")
    assert type(again.lane).__name__ == "TagLane"
    after = again.view.rows("SELECT key, valid_from, valid_to, reason, value FROM fact ORDER BY key, valid_from")
    assert after == before
    again.close()


def test_tag_types_are_made_only_through_the_door(tmp_path):
    """Intention: built-in types are there; a good rule is made; a loop and a self-feeding rule are refused."""
    from warp2.tags.types import TypeBook
    home = tmp_path / "store"
    book = TypeBook(home)
    assert {"point", "category", "helped", "proven", "finding", "intention"} <= set(book.types)
    made = book.declare("built_thing", "write", {"when": {"attr": "status"}, "gives": {"attr": "built_thing", "value": "$value"}},
                        "Andrew", "to find what is built")
    assert made["made"]
    loop = book.declare("status", "write", {"when": {"attr": "built_thing"}, "gives": {"attr": "status", "value": "$value"}},
                        "a model", "loops")
    assert not loop["made"]
    feeds = book.declare("feeds", "write", {"when": {"attr": "feeds"}, "gives": {"attr": "feeds", "value": "x"}}, "m", "")
    assert not feeds["made"]
    assert TypeBook(home).types["built_thing"]["made_by"] == "Andrew", "kept in the tag system's own lane"
    assert book.retire("built_thing", "not needed")["retired"] and "built_thing" not in TypeBook(home).types


def test_the_applier_applies_by_rule_on_write_and_use(tmp_path):
    """Intention: code applies a made type when its action happens; a round of applying ends."""
    from warp2.tags.apply import Applier
    from warp2.tags.types import TypeBook
    store = _store(tmp_path)
    book = TypeBook(store.state)
    book.declare("is_built", "write", {"when": {"attr": "status"}, "gives": {"attr": "is_built", "value": "$value"}}, "Andrew", "")
    book.declare("sure", "write", {"when": {"attr": "is_built"}, "gives": {"attr": "sure", "value": "yes"}}, "Andrew", "")
    book.declare("passed_test", "use", {"when": {"kind": "test", "passed": True}, "gives": {"attr": "passed_test", "value": "$kind"}},
                 "Andrew", "")
    store.applier = Applier(store, book)
    store.assert_fact("a.py", "has", attr="status", value="built")
    assert store.current(subject="a.py", attr="is_built")[0]["value"] == "built"
    assert store.current(subject="a.py", attr="sure")[0]["value"] == "yes"
    assert store.applier.on("use", {"subject": "a.py", "kind": "test", "passed": True}) == 1
    assert store.current(subject="a.py", attr="passed_test")[0]["value"] == "test"
    store.close()


def test_the_dehydrated_form_is_read_and_written():
    """Intention: facts as tags and back; older prompts put in the same form."""
    from warp2.tags.dehydrate import KEY, convert_text, fact, parse
    tags = [fact("a.py", "supports", "b c"), fact("a.py", "has", attr="status", value="built"),
            fact("a.py", "has", attr="flag")]
    assert parse(" ".join(tags)) == [
        {"subject": "a.py", "relation": "supports", "object": "b c"},
        {"subject": "a.py", "relation": "has", "attr": "status", "value": "built"},
        {"subject": "a.py", "relation": "has", "attr": "flag", "value": None}]
    old = "# context for a.py (1 of 1 facts)\n- a.py status = built   [the thing itself]"
    assert convert_text(old) == f"# context for a.py (1 of 1 facts)\n{KEY}\n- [[status built] a.py]   (the thing itself)"


class _Fleet:
    """Intention: models that say what they are told to, for the proposal test."""

    def __init__(self, said: dict) -> None:
        self.said = said

    def names(self):
        return sorted(self.said)

    def ask(self, model, prompt):
        return self.said[model](prompt)


def test_a_proposal_is_made_only_when_every_model_weighs_yes(tmp_path):
    """Intention: one model proposes, code checks it, the others judge, the arbiter decides."""
    from warp2.make.ledger import make_ledger
    from warp2.tags.proposals import turn
    from warp2.tags.types import TypeBook
    store = _store(tmp_path)
    store.assert_fact("a.py", "has", attr="status", value="built")
    book = TypeBook(store.state)
    proposal = json.dumps({"name": "built_now", "family": "write", "when": {"attr": "status"},
                           "gives": {"attr": "built_now", "value": "$value"}, "why": "find what is built"})
    fleet = _Fleet({"a": lambda p: proposal, "b": lambda p: '{"right": true, "why": "yes"}',
                    "c": lambda p: '{"right": true, "why": "yes"}'})
    said = turn(store, fleet, book, make_ledger(tmp_path / "state"))
    assert said["did"] == "made" and "built_now" in TypeBook(store.state).types
    assert turn(store, fleet, book, make_ledger(tmp_path / "state"))["did"] == "nothing"
    store.close()


def test_web_tags_keep_their_names_and_new_ones_have_parents():
    """Intention: a group that shares enough keeps its web's name; a new one is the child of its nearest web."""
    from warp2.webs.web_tags import match
    before = {"use:a": {"x", "y", "z"}, "use:b": {"p", "q"}}
    got = match(before, [["x", "y", "z", "w"], ["p", "k", "m", "n"]], 0.5, "use", 3)
    assert got[0] == ("use:a", "")
    assert got[1][0] != "use:b" and got[1][1] == "use:b"


def test_the_use_record_is_in_tags_and_reads_back():
    """Intention: a settled unit as tags, and back the same; an older plain line still reads."""
    from warp2.webs.use_links import decode_unit, encode_unit
    row = {"tick": 4, "at": "t", "kind": "build", "passed": True, "shares": {"term:a": 0.25, "term:b": 0.75}}
    assert decode_unit(encode_unit(row)) == row
    assert decode_unit({"tick": 1, "shares": {}}) == {"tick": 1, "shares": {}}


def test_the_tag_skill_rows_are_checked(tmp_path):
    """Intention: each fact gives a say-it-as-a-tag row and a say-what-it-means row, both checked."""
    from warp2.train.tag_skill import rows
    store = _store(tmp_path)
    store.assert_fact("a.py", "depends_on", "b.py")
    got = rows(store, 5)
    assert {r["response"] for r in got} >= {"[[depends_on b.py] a.py]", "a.py depends_on b.py"}
    store.close()
