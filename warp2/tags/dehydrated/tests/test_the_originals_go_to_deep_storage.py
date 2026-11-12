# WARP2/warp2/tags/dehydrated/tests/test_the_originals_go_to_deep_storage.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/tags/dehydrated/tests/test_the_originals_go_to_deep_storage.py
#  Used by   : pytest.
#  Uses      : warp2/tags/dehydrated/{deep_storage,whole_lane}.py,
#              warp2/work/side/keep_kg_small.py, warp2/tags/lane.py,
#              warp2/record/journal.py.
#  Description:
#    Proves that the small form becomes the only thing in the lane:
#      - a held segment's original is copied to deep storage, checked against
#        its sha256, and only then taken out of the lane; the lane reads the
#        same afterwards and what is in deep storage is the original, byte
#        for byte;
#      - with no deep storage said, or one that cannot be reached, or a copy
#        that is not the same, the original stays where it is and it is said;
#      - a segment not yet held small is never sent;
#      - the warp's own step sends them each turn and says so.
#  User intention (Andrew, 2026-11-12 09:38): "The small form of the kg should
#    be the only thing there and not in deep storage". (BUILD_LOG 1569.)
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


def test_a_held_segments_original_is_checked_in_deep_storage_before_it_leaves(tmp_path, monkeypatch):
    """Intention: afterwards the small form is the only thing there, and the lane reads the same."""
    lane = _lane(tmp_path, monkeypatch)
    originals = {path.name: path.read_bytes() for path in lane.archive_dir.glob("tags-*.jsonl")}
    before = list(TagLane(lane.path).entries())
    deep = tmp_path / "deep"
    store = DeepStorage(lane.path.parent)
    assert store.send() == {"sent": 0, "left": len(originals), "why": "no deep storage has been said"}
    store.set(deep)
    assert store.send() == {"sent": len(originals), "left": 0, "why": ""}
    assert not list(lane.archive_dir.glob("tags-*.jsonl"))
    assert {path.name: path.read_bytes() for path in deep.glob("tags-*.jsonl")} == originals
    again = TagLane(lane.path)
    assert list(again.entries()) == before and again.verify()["ok"] and store.send()["left"] == 0
    print("\n  [OK] the originals are in deep storage byte for byte, the lane holds only its small form and reads the same")


def test_an_original_stays_when_it_cannot_be_sent_safely(tmp_path, monkeypatch):
    """Intention: a copy that is not the same, a deep storage out of reach, or a segment not held small - it stays."""
    lane = _lane(tmp_path, monkeypatch)
    names = sorted(path.name for path in lane.archive_dir.glob("tags-*.jsonl"))
    store = DeepStorage(lane.path.parent)
    blocked = tmp_path / "a_file_not_a_folder"
    blocked.write_text("x", encoding="utf-8")
    store.set(blocked / "inside")
    said = store.send()
    assert said["sent"] == 0 and "cannot be reached" in said["why"]
    store.set(tmp_path / "deep")
    monkeypatch.setattr(deep_storage, "sha256_of", lambda path: "not the same")
    said = store.send()
    assert said["sent"] == 0 and "not the same" in said["why"]
    assert sorted(path.name for path in lane.archive_dir.glob("tags-*.jsonl")) == names
    monkeypatch.undo()
    other = _lane(tmp_path / "other", monkeypatch, held=False)
    fresh = DeepStorage(other.path.parent)
    fresh.set(tmp_path / "deep2")
    assert fresh.send() == {"sent": 0, "left": 0, "why": ""} and list(other.archive_dir.glob("tags-*.jsonl"))
    print("\n  [OK] an original that could not be sent safely, or is not yet held small, stayed in the lane")


def test_the_warps_own_step_sends_them_each_turn(tmp_path, monkeypatch):
    """Intention: nobody has to do it by hand - the step that holds a segment small sends its original after."""
    lane = _lane(tmp_path, monkeypatch, held=False)
    said = []
    shared = SimpleNamespace(state=tmp_path / "state", root=tmp_path, tell=lambda text, **_: said.append(text))
    DeepStorage(lane.path.parent).set(tmp_path / "deep")
    count = len(list(lane.archive_dir.glob("tags-*.jsonl")))
    with turn(600.0):
        done = KeepKgSmallStep(shared).body()
    assert done["sent_to_deep_storage"] == count >= 2 and done["not_sent"] == 0
    assert not list(lane.archive_dir.glob("tags-*.jsonl")) and len(list((tmp_path / "deep").glob("tags-*.jsonl"))) == count
    assert any("sent to deep storage" in line for line in said) and TagLane(lane.path).verify()["ok"]
    print("\n  [OK] the keep-small step sent each held segment's original to deep storage and said so")
