# WARP3/warp2/store/tests/test_the_inference_web_reaches_the_cockpit.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_inference_web_reaches_the_cockpit.py
#  Used by   : pytest; bench/vm_tests.py; CHECK_FIXES.bat.
#  Uses      : warp2/store/{store,context,notes,helped,parts_sent,notes_in_context}.py.
#  Description:
#    The notes on what a slice holds come into the context a model is given, and the notes on those notes after
#    them, each below what it is about and named as what brought its lines; a note on something else stays out;
#    a note that helped comes in heavier; the slice still writes nothing. Every KG part that was in a context
#    has a record by kind, by model, and by model on a tag: whether it was given before and whether the work went
#    better with it in.
#  User intention (Andrew, 2026-12-03 21:47): "is that filling out the model cockpit ... if the thing had been
#    put in before and did it help if it was in there, in all of the kg parts that are sent to the cockpit".
# ============================================================================
from __future__ import annotations

from warp2.store import notes
from warp2.store.context import Context
from warp2.store.helped import Helped
from warp2.store.parts_sent import PartsSent, boards, model_of
from warp2.store.store import Store


def _world(tmp_path):
    """Intention: a task, a finding that supports it with a note, a note on that note, and a note elsewhere."""
    store = Store(tmp_path / "store", run="web", view_path=tmp_path / "view.sqlite3")
    store.assert_fact("task:a", "has", attr="intention", value="make the reader exact")
    store.assert_fact("finding:f", "supports", "task:a")
    store.assert_fact("finding:f", "has", attr="summary", value="the reader drops the last byte")
    first = notes.write(store, "finding:f", "warp", "the reader loses one byte", proves="it is not exact",
                        infers="the length is read short")
    above = notes.write(store, first, "warp", "the short length is the cause")
    store.assert_fact("thing:other", "has", attr="intention", value="colours")
    other = notes.write(store, "thing:other", "warp", "a note on something else")
    return store, first, above, other


def _by_subject(sliced: dict) -> dict:
    """Intention: the slice's lines gathered under the thing each is about."""
    held: dict = {}
    for item in sliced["items"]:
        held.setdefault(item["subject"], []).append(item)
    return held


def test_the_notes_on_what_is_in_the_slice_come_with_it_layer_by_layer(tmp_path):
    """Intention: the web is the basis of what the cockpit gets - a note below its thing, the layer above below that."""
    store, first, above, other = _world(tmp_path)
    held = _by_subject(Context(store).slice("task:a", budget=100))
    assert first in held and above in held and other not in held
    assert {item["attr"] for item in held[first]} == {"says", "proves", "infers"}
    assert all(item["via"] == first and item["why"] == "a note on what is here" for item in held[first])
    finding = max(item["weight"] for item in held["finding:f"])
    assert finding > max(i["weight"] for i in held[first]) > max(i["weight"] for i in held[above])


def test_a_note_that_helped_this_kind_of_work_comes_in_heavier_and_a_slice_writes_nothing(tmp_path):
    """Intention: the outcome folded into the note's own record is read back when the next context is built."""
    store, first, _above, _other = _world(tmp_path)
    helped = Helped(store)
    plain = max(i["weight"] for i in _by_subject(Context(store, helped=helped).slice(
        "task:a", budget=100, action_kind="build"))[first])
    for _ in range(8):
        helped.unit("build", True, {first: 1.0})
        helped.unit("build", False, {"phrase:else": 1.0})
    before = len(store.current())
    after = max(i["weight"] for i in _by_subject(Context(store, helped=helped).slice(
        "task:a", budget=100, action_kind="build"))[first])
    assert after > plain
    assert len(store.current()) == before


def test_every_part_sent_has_a_record_by_model_of_whether_it_was_given_before_and_helped(tmp_path):
    """Intention: was it in before, and did the work go better with it in - for each part, each model, each tag."""
    store = Store(tmp_path / "store", run="sent", view_path=tmp_path / "view.sqlite3")
    sent = PartsSent(Helped(store))
    good = [{"subject": "finding:good", "weight": 1.0}, {"subject": "task:a", "weight": 1.0}]
    bad = [{"subject": "finding:bad", "weight": 1.0}, {"subject": "task:a", "weight": 1.0}]
    first = sent.record("build", "small", True, good, tag="reader")
    assert first == {"parts": 2, "given_before": 0, "boards": list(boards("build", "small", "reader")),
                     "new_to_the_model": 2}
    assert len(first["boards"]) == 3
    for _ in range(6):
        sent.record("build", "small", True, good, tag="reader")
        sent.record("build", "small", False, bad, tag="reader")
    assert sent.record("build", "small", True, good, tag="reader")["given_before"] == 2
    said = sent.says("finding:good", "build", "small", "reader")
    assert said["given_before"] and said["lift"] > 0 and said["uses"] > 0
    assert sent.says("finding:bad", "build", "small")["lift"] < 0
    assert sent.says("finding:good", "build")["uses"] > 0, "the kind's own board keeps learning too"
    other = sent.says("finding:good", "build", "large")
    assert not other["given_before"] and other["lift"] == 0, "another model's record is its own"
    assert sent.record("build", "small", True, []) == {"parts": 0, "given_before": 0, "boards": [],
                                                       "new_to_the_model": 0}


def test_a_settled_unit_is_read_as_the_loop_hands_it_over(tmp_path):
    """Intention: the model comes from the answer, the tag from the work; no context built teaches nothing."""
    store = Store(tmp_path / "store", run="unit", view_path=tmp_path / "view.sqlite3")
    sent = PartsSent(Helped(store))
    item = {"kind": "build", "tag": "reader"}
    sliced = {"items": [{"subject": "task:a", "weight": 1.0}]}
    took = sent.unit(item, sliced, {"value": {"model": "small"}}, True)
    assert took["boards"][0] == "sent:build@small#reader" and took["parts"] == 1
    assert sent.unit(item, sliced, {"value": "no model said"}, True)["boards"] == ["sent:build"]
    assert sent.unit(item, None, {}, True) == {} and sent.unit(item, {"text": "x"}, {}, True) == {}
    assert model_of("not an answer") == "" and model_of({"value": {"model": "m"}}) == "m"


def test_a_part_that_helped_when_it_was_sent_gets_more_room_in_the_next_slice(tmp_path):
    """Intention: the record of what was sent is used - a part that helped this kind of work weighs more, one that
    hurt weighs less, the thing the slice is about is never moved, and another kind of work is not touched."""
    from warp2.store.parts_sent import PartWeights
    store = Store(tmp_path / "store", run="room", view_path=tmp_path / "view.sqlite3")
    store.assert_fact("task:a", "has", attr="intention", value="make the reader exact")
    for name in ("good", "bad"):
        store.assert_fact(f"finding:{name}", "supports", "task:a")
        store.assert_fact(f"finding:{name}", "has", attr="summary", value=f"what the {name} one found")
    helped = Helped(store)

    def weights(kind: str) -> dict:
        """Intention: each thing's heaviest line in a slice for this kind of work."""
        held = _by_subject(Context(store, helped=helped).slice("task:a", budget=100, action_kind=kind))
        return {thing: max(item["weight"] for item in items) for thing, items in held.items()}

    before = weights("build")
    sent = PartsSent(helped)
    for _ in range(8):
        sent.record("build", "small", True, [{"subject": "finding:good", "weight": 1.0}, {"subject": "task:a", "weight": 1.0}])
        sent.record("build", "small", False, [{"subject": "finding:bad", "weight": 1.0}, {"subject": "task:a", "weight": 1.0}])
    after = weights("build")
    assert after["finding:good"] > before["finding:good"] and after["finding:bad"] < before["finding:bad"]
    assert after["task:a"] == before["task:a"]
    assert weights("test")["finding:good"] == before["finding:good"]
    assert PartWeights(helped, "build").known >= {"finding:good", "finding:bad"}
    assert PartWeights(helped, "build").factor("finding:never sent") == 1.0
