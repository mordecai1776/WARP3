# WARP3/warp2/tags/dehydrated/tests/test_the_warp_reads_the_small_form_first.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_the_warp_reads_the_small_form_first.py
#  Used by   : pytest.
#  Uses      : warp2/record/journal.py, warp2/tags/lane.py,
#              warp2/tags/dehydrated/{lane_source,segment_reader,book,
#              whole_lane}.py.
#  Description:
#    Proves that the warp works from the small form of its knowledge graph:
#      - with the original segments still on disk, a segment held small is
#        read from its small form (an original spoiled on purpose changes
#        nothing a reader of the lane sees);
#      - the entries a reader is handed are the very ones it would get by
#        reading each line and taking it apart - same values, same order of
#        keys - and the lines themselves are still what the lane wrote;
#      - a segment's last line is worked out once and kept, so catching up
#        does not read closed segments to find where they end;
#      - a book opened for reading gives every number the same meaning as a
#        writer's book;
#      - with the originals gone, a new closed segment is numbered after the
#        ones held small and the whole lane still reads and checks.
#  User intention (Andrew, 2026-11-12 09:35): "do the kg first and get it
#    working". 09:38: "The small form of the kg should be the only thing
#    there". 2026-11-10 20:00: "get everything training and working on the
#    dehydrated forms." (BUILD_LOG 1565.)
# ============================================================================
from __future__ import annotations

import json

from warp2.record import journal
from warp2.tags.dehydrated import lane_source
from warp2.tags.dehydrated.book import Book
from warp2.tags.dehydrated.whole_lane import WholeLane
from warp2.tags.lane import TagLane


def _fact(number: int) -> dict:
    """Intention: one stated fact, the way the store hands the lane a write."""
    return {"fact": "assert", "row": {"subject": f"warp2/part_{number % 9}.py", "relation": "", "object": "",
                                      "attr": "status", "value": "built" if number % 3 else f"value {number}",
                                      "confidence": 900, "valid_from": "2026-11-10T04:53:11.121221+00:00",
                                      "run": "web", "stamp": "6cfebf804e787d7f", "proof": 4}}


def _lane(tmp_path, monkeypatch, form: int = 2) -> TagLane:
    """Intention: a tag lane rotated into several closed segments, then written small (against web tags)."""
    monkeypatch.setattr(journal, "ROTATE_AFTER_BYTES", 20000)
    lane = TagLane(tmp_path / "store" / "tags" / "tags.jsonl")
    for number in range(400):
        lane.append(_fact(number))
    assert len(list(lane.archive_dir.glob("tags-*.jsonl"))) >= 3
    assert WholeLane(lane.path.parent, say=lambda text: None).run()["stopped"] == ""
    if form == 2:
        assert WholeLane(lane.path.parent, say=lambda text: None, form=2).run()["stopped"] == ""
    return lane


def _seen(lane) -> dict:
    """Intention: everything a reader of the lane can ask it."""
    return {"entries": list(lane.entries()), "facts": list(lane.fact_entries()), "count": lane.count(),
            "tail": lane.tail(25), "last": lane._last_entry(), "after": list(lane.entries_after(150)),
            "verify": {k: v for k, v in lane.verify().items() if k != "file"},
            "names": [path.name for path in lane.files()]}


def test_a_segment_held_small_is_read_from_there_though_its_original_is_on_disk(tmp_path, monkeypatch):
    """Intention: the originals are not what the warp reads - spoiling them changes nothing it sees."""
    lane = _lane(tmp_path, monkeypatch)
    before = _seen(TagLane(lane.path))
    assert before["verify"]["ok"] and before["count"] == 400
    closed = sorted(lane.archive_dir.glob("tags-*.jsonl"))
    assert all(TagLane(lane.path)._from_small(path) for path in closed)
    for path in closed:
        path.write_text("this is not the lane\n", encoding="utf-8")
    assert _seen(TagLane(lane.path)) == before
    print("\n  [OK] with every original spoiled, the lane reads the same: the small form is what is read")


def test_the_entries_handed_on_are_the_lines_taken_apart(tmp_path, monkeypatch):
    """Intention: no line is written out and read back, and nothing a reader gets is different for it."""
    lane = _lane(tmp_path, monkeypatch)
    source = lane._small()
    for path in sorted(lane.archive_dir.glob("tags-*.jsonl")):
        lines = [line for line in source.lines(path)]
        assert "".join(lines) == path.read_text(encoding="utf-8")
        entries = list(source.read(path))
        assert len(entries) == len(lines)
        for entry, line in zip(entries, lines):
            want = json.loads(line)
            assert isinstance(entry, dict) and entry == want and list(entry) == list(want)
            assert json.dumps(entry) == json.dumps(want)
    print("\n  [OK] each entry handed on equals its line taken apart, keys in the same order; the lines are the lane's own")


def test_a_segments_last_line_is_worked_out_once_and_kept(tmp_path, monkeypatch):
    """Intention: catching up asks each closed segment where it ends without reading it."""
    lane = _lane(tmp_path, monkeypatch)
    closed = sorted(lane.archive_dir.glob("tags-*.jsonl"))
    want = {path.name: path.read_text(encoding="utf-8").splitlines()[-1] for path in closed}
    first = TagLane(lane.path)
    assert {path.name: first._last_of(path) for path in closed} == want
    kept = json.loads((lane.path.parent / "dehydrated" / "web_tagged" / lane_source.LAST).read_text(encoding="utf-8"))
    assert kept == want
    read = []
    real = lane_source.LaneSource._reader
    monkeypatch.setattr(lane_source.LaneSource, "_reader", lambda self, path: read.append(path) or real(self, path))
    again = TagLane(lane.path)
    assert {path.name: again._last_of(path) for path in closed} == want and read == []
    assert [entry["seq"] for entry in again.entries_after(398)] == [399] and read == []
    print("\n  [OK] the last line of each closed segment is kept; catching up read no closed segment")


def test_a_book_opened_for_reading_means_the_same(tmp_path, monkeypatch):
    """Intention: a reader's book holds what each number stands for, and no more than that."""
    lane = _lane(tmp_path, monkeypatch)
    home = lane.path.parent / "dehydrated" / "web_tagged"
    done = json.loads((home / "done.json").read_text(encoding="utf-8"))
    writer, reader = Book(), Book(reading=True)
    for name in sorted(done):
        writer.read_page(home / done[name]["page"])
        reader.read_page(home / done[name]["page"])
    assert reader.signatures == writer.signatures and reader.forms == writer.forms
    assert reader.web_tags == writer.web_tags and reader.nests.pieces == writer.nests.pieces
    assert writer._signature_at and not reader._signature_at and not reader._web_tag_at and not reader.nests._at
    print("\n  [OK] the reading book gives every number the same meaning and keeps no way back")


def test_with_the_originals_gone_a_new_segment_takes_the_next_number(tmp_path, monkeypatch):
    """Intention: when the small form is the only thing there, the lane goes on - the next closed segment is numbered
    after the ones held small, never over one of them, and the whole lane still reads and checks."""
    lane = _lane(tmp_path, monkeypatch)
    held = sorted(path.name for path in lane.archive_dir.glob("tags-*.jsonl"))
    before = list(TagLane(lane.path).entries())
    for path in lane.archive_dir.glob("tags-*.jsonl"):
        path.unlink()
    again = TagLane(lane.path)
    for number in range(400, 700):
        again.append(_fact(number))
    new = sorted(path.name for path in again.archive_dir.glob("tags-*.jsonl"))
    assert new and not set(new) & set(held) and min(new) > max(held)
    fresh = TagLane(lane.path)
    assert fresh.count() == 700 and fresh.verify()["ok"] and list(fresh.entries())[:len(before)] == before
    print("\n  [OK] with the originals gone, new segments were numbered after the held ones and the lane checks whole")
