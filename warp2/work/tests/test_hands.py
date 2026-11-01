# WARP2/warp2/work/tests/test_hands.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_hands.py
#  Used by   : pytest.
#  Uses      : warp2/work/hands.py, warp2/store/*, warp2/record/*.
#  Description:
#    The work code can do, held to two things: it closes the gap it was raised
#    for, and it never invents anything that was not already in the store.
#  User intention (Andrew):
#    Take load off the models. WARP recorded which kinds were decidable without
#    one and then had nothing that decided them.
# ============================================================================
from __future__ import annotations

from warp2.record.evidence import Evidence
from warp2.record.receipts import Receipts, key_for
from warp2.record.writes import Writes
from warp2.store.overgraph import Overgraph
from warp2.store.store import Store
from warp2.work import sources
from warp2.work.hands import Hands


def _world(tmp_path):
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    store = Store(tmp_path / "state", run="hands", view_path=tmp_path / "view.sqlite3")
    layer = Overgraph(store)
    evidence = Evidence(tmp_path / "evidence")
    receipts = Receipts(tmp_path / "receipts.jsonl", evidence)
    writes = Writes(root, tmp_path / "writes", evidence=evidence)
    return root, store, Hands(store, overgraph=layer, receipts=receipts,
                              writes=writes, root=root), layer, receipts


def test_which_kinds_are_automatic_comes_from_the_contract(tmp_path):
    """Intention: WARP recorded `needs_a_model=False` on six kinds and nothing
    consulted it. A kind marked automatic that quietly starts calling a model
    is a regression a test can catch — and that only works if there is one
    place the answer comes from."""
    root, store, hands, layer, receipts = _world(tmp_path)
    assert hands.can_do("describe") is True
    assert hands.can_do("confirm") is True
    assert hands.can_do("build") is False
    assert hands.can_do("test") is False
    assert hands.can_do("nonsense") is False


def test_describing_a_thing_makes_the_tag_network_able_to_find_it(tmp_path):
    """THE GAP CLOSED BY THE HAND THAT RAISED IT.

    Intention: the unit exists because the tag network cannot reach the thing.
    After this it can, which is the same question answered well — so the check
    that raised it now passes without anybody saying so.
    """
    root, store, hands, layer, receipts = _world(tmp_path)
    store.assert_fact("pkg/shrink_guard.py", "has", attr="status", value="BUILT")
    assert layer.terms_of("pkg/shrink_guard.py") == []
    done = hands.do({"kind": "describe", "target": "pkg/shrink_guard.py",
                     "item": "work:describe:pkg/shrink_guard.py"}, {})
    assert done["did"] == "describe"
    assert done["terms"] > 0
    assert layer.terms_of("pkg/shrink_guard.py")


def test_it_describes_a_thing_with_words_that_were_already_there(tmp_path):
    """Intention: nothing is invented. The words distilled are words already in
    the store, which is the difference between describing something and making
    something up about it — WARP wrote 198,047 tags of the second kind."""
    root, store, hands, layer, receipts = _world(tmp_path)
    store.assert_fact("pkg/thing.py", "has", attr="user_intention",
                      value="hold the shrink guard at one")
    hands.do({"kind": "describe", "target": "pkg/thing.py",
              "item": "work:describe:pkg/thing.py"}, {})
    terms = " ".join(layer.terms_of("pkg/thing.py"))
    assert "shrink" in terms and "guard" in terms
    assert "wonderful" not in terms


def test_confirming_looks_at_the_disk_and_says_what_it_saw(tmp_path):
    """THE CHECKPOINT ILLUSION, ANSWERED RATHER THAN FILED AWAY.

    Intention: a step with an intent and no receipt is an effect that may or
    may not have happened, and the only way to know is to look. The answer is
    written either way, because "it did not happen" is as much an answer as
    "it did", and leaving it unwritten is how it stays unknown forever.
    """
    root, store, hands, layer, receipts = _world(tmp_path)
    key = key_for("write", "pkg/landed.py")
    receipts.intent(key, "write", "pkg/landed.py", {})
    assert [entry["key"] for entry in receipts.unconfirmed()] == [key]

    (root / "pkg" / "landed.py").write_text("it landed\n", encoding="utf-8")
    done = hands.do({"kind": "confirm", "target": "pkg/landed.py",
                     "item": f"work:confirm:{key}"}, {})
    assert done["landed"] is True
    assert "is there" in done["said"]
    assert receipts.unconfirmed() == []


def test_confirming_that_it_did_not_land_is_also_an_answer(tmp_path):
    root, store, hands, layer, receipts = _world(tmp_path)
    key = key_for("write", "pkg/never.py")
    receipts.intent(key, "write", "pkg/never.py", {})
    done = hands.do({"kind": "confirm", "target": "pkg/never.py",
                     "item": f"work:confirm:{key}"}, {})
    assert done["landed"] is False
    assert "is not there" in done["said"]
    # It is CONFIRMED either way — the unknown is what had to be removed.
    assert receipts.unconfirmed() == []


def test_a_file_that_is_there_with_the_wrong_bytes_did_not_land(tmp_path):
    """Intention: present is not the same as correct. The write lane recorded
    which bytes were supposed to be there, and a file that does not match them
    is a different effect from the one that was intended."""
    root, store, hands, layer, receipts = _world(tmp_path)
    hands.writes.write("pkg/drifted.py", "the right bytes\n", kind="")
    (root / "pkg" / "drifted.py").write_text("something else\n", encoding="utf-8")
    key = key_for("write", "pkg/drifted.py")
    receipts.intent(key, "write", "pkg/drifted.py", {})
    done = hands.do({"kind": "confirm", "target": "pkg/drifted.py",
                     "item": f"work:confirm:{key}"}, {})
    assert done["landed"] is False
    assert "not the ones recorded" in done["said"]


def test_a_hand_refuses_work_it_cannot_do_rather_than_pretending(tmp_path):
    root, store, hands, layer, receipts = _world(tmp_path)
    done = hands.do({"kind": "build", "target": "pkg/thing.py",
                     "item": "work:build:pkg/thing.py"}, {})
    assert done["did"] == ""
    assert "nothing here can do work of kind 'build'" in done["said"]


def test_the_describe_gap_and_the_hand_that_closes_it_agree(tmp_path):
    """Intention: the detector and the doer are the same question from two
    sides. If they ever disagreed, the loop would raise work forever that
    something else had already finished."""
    root, store, hands, layer, receipts = _world(tmp_path)
    store.assert_fact("pkg/hidden.py", "has", attr="status", value="BUILT")
    raised = sources.undescribed_things(store, layer)
    assert [item["target"] for item in raised] == ["pkg/hidden.py"]
    hands.do({"kind": "describe", "target": "pkg/hidden.py",
              "item": "work:describe:pkg/hidden.py"}, {})
    assert sources.undescribed_things(store, layer) == []


def test_it_does_not_describe_a_thing_by_the_words_every_thing_carries(tmp_path):
    """MEASURED, AND IT WAS A THIRD OF THE TERMS.

    Intention: the first version fed the relation vocabulary in, so one file
    came back described by `run-defines` and `gate-contracts-depends` — phrases
    built out of `defines` and `depends_on`, which every part in the tree
    carries. A term that describes everything discriminates nothing, which is
    the overgraph's own warning about telling "models" from "should". Eight of
    that file's twenty-four terms were that shape.
    """
    root, store, hands, layer, receipts = _world(tmp_path)
    store.assert_fact("pkg/shrink_guard.py", "defines", "pkg/shrink_guard.py::hold")
    store.assert_fact("pkg/shrink_guard.py", "has", attr="status", value="BUILT")
    store.assert_fact("pkg/shrink_guard.py", "has", attr="user_intention",
                      value="hold the number at one")
    hands.do({"kind": "describe", "target": "pkg/shrink_guard.py",
              "item": "work:describe:pkg/shrink_guard.py"}, {})
    terms = " ".join(layer.terms_of("pkg/shrink_guard.py"))
    # What it is called and what it is FOR.
    assert "shrink" in terms and "guard" in terms and "hold" in terms
    # Not the words that hold the store together.
    for machinery in ("defines", "status", "depends"):
        assert machinery not in terms, f"described by {machinery}, which everything has"
