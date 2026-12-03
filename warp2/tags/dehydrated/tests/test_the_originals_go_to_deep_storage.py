# WARP3/warp2/tags/dehydrated/tests/test_the_originals_go_to_deep_storage.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_the_originals_go_to_deep_storage.py
#  Used by   : pytest.
#  Uses      : warp2/tags/dehydrated/{deep_storage,whole_lane}.py,
#              warp2/work/side/keep_kg_small.py, warp2/tags/lane.py,
#              warp2/record/journal.py.
#  Description:
#    Proves that the small form becomes the only thing in the lane:
#      - (1653c) a held segment's original whose small form gives back its
#        very bytes is taken out of the lane with no copy anywhere, and the
#        lane reads the same afterwards;
#      - one whose small form does not give it back goes to deep storage as
#        before - checked against its sha256 there first - and with no deep
#        storage said, or one that cannot be reached, or a copy that is not
#        the same, it stays where it is and it is said;
#      - a segment not yet held small is never sent;
#      - what was sent to deep storage before is taken out of it once its
#        small form gives back its very bytes (free);
#      - the warp's own step does it each turn and says so.
#  User intention (Andrew, 2026-11-12 09:38): "The small form of the kg should
#    be the only thing there and not in deep storage". (BUILD_LOG 1569.)
#    2026-11-15 00:56: "if we have the old files ... in exact forms we can free
#    up at least disk space removing the originals" (BUILD_LOG 1653c).
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.record import journal
from warp2.tags.dehydrated import deep_storage
from warp2.tags.dehydrated.deep_storage import DeepStorage
from warp2.tags.dehydrated.whole_lane import WholeLane
from warp2.tags.lane import TagLane
from warp2.work.side.keep_kg_small import KeepKgSmallStep


def _fact(number: int) -> dict:
    """Intention: one stated fact, the way the store hands the lane a write."""
    return {"fact": "assert", "row": {"subject": f"part_{number % 7}", "relation": "", "object": "", "attr": "status",
                                      "value": "built" if number % 3 else f"value {number}", "confidence": 900,
                                      "valid_from": "2026-11-10T04:53:11.121221+00:00", "run": "web",
                                      "stamp": "6cfebf804e787d7f", "proof": 4}}


def _lane(tmp_path, monkeypatch, held: bool = True) -> TagLane:
    """Intention: a tag lane with several closed segments, held small against web tags when asked."""
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 20000)
    lane = TagLane(tmp_path / "state" / "store" / "tags" / "tags.jsonl")
    for number in range(300):
        lane.append(_fact(number))
    if held:
        assert WholeLane(lane.path.parent, say=lambda text: None, form=2).run()["stopped"] == ""
    return lane


def test_a_held_segments_original_is_taken_out_with_no_copy_when_its_small_form_gives_it_back(tmp_path, monkeypatch):
    """Intention: afterwards the small form is the only thing there - nowhere a copy - and the lane reads the same."""
    lane = _lane(tmp_path, monkeypatch)
    originals = {path.name: path.read_bytes() for path in lane.archive_dir.glob("tags-*.jsonl")}
    before = list(TagLane(lane.path).entries())
    store = DeepStorage(lane.path.parent)
    assert store.send() == {"sent": 0, "left": 0, "why": "", "removed": len(originals)}
    assert not list(lane.archive_dir.glob("tags-*.jsonl")) and not (tmp_path / "deep").exists()
    again = TagLane(lane.path)
    assert list(again.entries()) == before and again.verify()["ok"] and store.send()["left"] == 0
    print("\n  [OK] the originals are taken out, the lane holds only its small form and reads the same")


def test_an_original_whose_small_form_does_not_give_it_back_goes_to_deep_storage_checked_or_stays(tmp_path, monkeypatch):
    """Intention: the way before 1653c, for an original the small form cannot be shown to give back - copied, checked,
    then taken out; or, with no deep storage, one out of reach, or a copy that is not the same, it stays."""
    lane = _lane(tmp_path, monkeypatch)
    originals = {path.name: path.read_bytes() for path in lane.archive_dir.glob("tags-*.jsonl")}
    names = sorted(originals)
    monkeypatch.setattr(deep_storage, "gives_back", lambda _source, _name, _sha: False)
    store = DeepStorage(lane.path.parent)
    assert store.send() == {"sent": 0, "left": len(names), "why": "no deep storage has been said", "removed": 0}
    blocked = tmp_path / "a_file_not_a_folder"
    blocked.write_text("x", encoding="utf-8")
    store.set(blocked / "inside")
    said = store.send()
    assert said["sent"] == 0 and "cannot be reached" in said["why"]
    store.set(tmp_path / "deep")
    with monkeypatch.context() as inner:
        inner.setattr(deep_storage, "sha256_of", lambda path: "not the same")
        said = store.send()
    assert said["sent"] == 0 and "not the same" in said["why"]
    assert sorted(path.name for path in lane.archive_dir.glob("tags-*.jsonl")) == names
    assert store.send()["sent"] == len(names)
    assert {path.name: path.read_bytes() for path in (tmp_path / "deep").glob("tags-*.jsonl")} == originals
    other = _lane(tmp_path / "other", monkeypatch, held=False)
    fresh = DeepStorage(other.path.parent)
    fresh.set(tmp_path / "deep2")
    assert fresh.send() == {"sent": 0, "left": 0, "why": "", "removed": 0} and list(other.archive_dir.glob("tags-*.jsonl"))
    print("\n  [OK] an original not shown to come back went to deep storage checked, or stayed; one not held small stayed")


def test_what_was_sent_to_deep_storage_before_is_taken_out_once_its_small_form_gives_it_back(tmp_path, monkeypatch):
    """Intention: the originals sent before 1653c freed - each only once its small form gives back its very bytes."""
    lane = _lane(tmp_path, monkeypatch)
    before = list(TagLane(lane.path).entries())
    store = DeepStorage(lane.path.parent)
    store.set(tmp_path / "deep")
    with monkeypatch.context() as inner:
        inner.setattr(deep_storage, "gives_back", lambda _source, _name, _sha: False)
        sent = store.send()["sent"]
        assert store.free()["removed"] == 0 and len(list((tmp_path / "deep").glob("tags-*.jsonl"))) == sent >= 2
    freed = store.free()
    assert freed["removed"] == sent and freed["bytes"] > 0 and not list((tmp_path / "deep").glob("tags-*.jsonl"))
    assert list(TagLane(lane.path).entries()) == before
    print("\n  [OK] deep storage freed of originals whose small form gives them back; the lane reads the same")


def test_the_warps_own_step_takes_them_out_each_turn(tmp_path, monkeypatch):
    """Intention: nobody has to do it by hand - the step that holds a segment small takes its original out after."""
    lane = _lane(tmp_path, monkeypatch, held=False)
    said = []
    # BUILD_LOG 1602c: the step hands the media turn its loop's store (since 2026-11-13 07:05); a loop with no store here.
    shared = SimpleNamespace(state=tmp_path / "state", root=tmp_path, tell=lambda text, **_: said.append(text),
                             loop=SimpleNamespace(store=None))
    DeepStorage(lane.path.parent).set(tmp_path / "deep")
    count = len(list(lane.archive_dir.glob("tags-*.jsonl")))
    with turn(600.0):
        done = KeepKgSmallStep(shared).body()
    assert done["originals_removed"] == count >= 2 and done["not_sent"] == 0 and done["sent_to_deep_storage"] == 0
    assert not list(lane.archive_dir.glob("tags-*.jsonl")) and not list((tmp_path / "deep").glob("tags-*.jsonl"))
    assert any("taken out" in line for line in said) and TagLane(lane.path).verify()["ok"]
    print("\n  [OK] the keep-small step took each held segment's original out and said so")
