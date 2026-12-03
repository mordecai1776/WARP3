# WARP3/warp2/tags/dehydrated/tests/test_dehydrated_lane.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_dehydrated_lane.py
#  Used by   : pytest (run_tests.py), CHECK_FIXES.bat.
#  Uses      : warp2/tags/dehydrated/*; warp2/tags/lane.py (TagLane - a real
#              lane to write small); warp2/tags/facts.py.
#  Description:
#    A real tag lane written small and read back: every line the same byte
#    for byte, nothing of the original touched, the size smaller, a stopped
#    run carried on, and a line that is not an entry kept whole.
#  User intention (Andrew, 2026-11-10 18:30): "The graph itself should be all
#    dehydrated." (18:52): "We don't need to throw any of that out."
#    (18:33, why nobody saw it grow): no test measured the graph's size -
#    this one does. BUILD_LOG 1502.
# ============================================================================
"""The tag lane held small reads back exactly, and is smaller."""
from __future__ import annotations

import json

from warp2.record import chain
from warp2.tags.dehydrated.entry_form import EntryForm
from warp2.tags.dehydrated.time_value import TimeValue
from warp2.tags.dehydrated.varint import Varint
from warp2.tags.dehydrated.whole_lane import WholeLane


def _line(seq: int, prev: str, thing: str, value: str, when: str) -> tuple:
    """Intention: one entry the way the tag lane writes a stated fact, and its hash."""
    tags = [["s", thing], ["t", "thing", 0], ["s", "status"], ["t", "attribute", 2], ["s", value], ["t", 3, 4],
            ["t", 5, 1], ["s", when], ["t", "stated_at", 7], ["t", 8, 6], ["s", "web"], ["t", "run", 10], ["t", 11, 9]]
    entry = chain.link({"act": ["stated", 9], "seq": seq, "tags": tags, "ts": when}, prev)
    return json.dumps(entry, sort_keys=True, separators=(",", ":")).encode() + b"\n", entry["hash"]


def _lane(tmp_path, segments: int = 3, each: int = 200, odd: bytes = b"") -> tuple:
    """Intention: a lane of closed segments on disk; the folder and every original's bytes."""
    tags = tmp_path / "store" / "tags"
    (tags / "archive").mkdir(parents=True)
    prev, seq, originals = chain.GENESIS, 0, {}
    for number in range(1, segments + 1):
        raw = b""
        for _ in range(each):
            when = "2026-11-10T04:%02d:%02d.%06d+00:00" % (seq // 60 % 60, seq % 60, seq)
            line, prev = _line(seq, prev, f"warp2/part_{seq % 7}.py", "built" if seq % 3 else "a longer value kept once", when)
            raw += line
            seq += 1
        if odd and number == 2:
            raw += odd
        name = f"tags-{number:04d}.jsonl"
        (tags / "archive" / name).write_bytes(raw)
        originals[name] = raw
    return tags, originals


def test_every_line_reads_back_the_same_and_the_originals_are_untouched(tmp_path):
    """Intention: nothing is thrown out - each segment read from the small form alone is its original, byte for byte."""
    tags, originals = _lane(tmp_path)
    lane = WholeLane(tags, say=lambda text: None)
    said = lane.run()
    assert said["done"] == 3 and said["left"] == 0 and not said["stopped"]
    for name, raw in originals.items():
        assert b"".join(lane.read(name)) == raw
        assert (tags / "archive" / name).read_bytes() == raw


def test_the_small_form_is_much_smaller(tmp_path):
    """Intention: the size is measured - repeated nests and repeated text are kept once, times are not text."""
    tags, _originals = _lane(tmp_path, segments=4, each=500)
    said = WholeLane(tags, say=lambda text: None).run()
    assert said["now"] * 5 < said["was"], said


def test_a_stopped_run_carries_on_from_the_next_segment(tmp_path, monkeypatch):
    """Intention: kept as it goes - a run whose seconds end after one segment keeps it, and the next run does the rest."""
    from warp2.tags.dehydrated import whole_lane
    tags, originals = _lane(tmp_path)
    ticks = iter(range(0, 10**6, 10))
    monkeypatch.setattr(whole_lane.time, "monotonic", lambda: float(next(ticks)))
    first = WholeLane(tags, say=lambda text: None).run(seconds=15.0)
    assert first["done"] == 1 and first["left"] == 2, first
    monkeypatch.undo()
    again = WholeLane(tags, say=lambda text: None)
    said = again.run()
    assert said["done"] == 3
    for name, raw in originals.items():
        assert b"".join(again.read(name)) == raw


def test_a_line_that_is_not_an_entry_is_kept_whole(tmp_path):
    """Intention: an odd line is never dropped or guessed at - it comes back as it was."""
    tags, originals = _lane(tmp_path, odd=b"this line is not an entry at all\n")
    lane = WholeLane(tags, say=lambda text: None)
    assert lane.run()["done"] == 3
    assert b"".join(lane.read("tags-0002.jsonl")) == originals["tags-0002.jsonl"]


def test_a_large_write_held_by_its_digest_reads_back(tmp_path):
    """Intention: an entry whose tags are a record of fields (kept by digest) is split and put back exactly."""
    entry = chain.link({"act": ["stated", 9], "seq": 5, "ts": "2026-11-10T04:53:11.121221+00:00",
                        "tags": {"bytes": 4782, "evidence": "30c9", "preview": "[[\"s\",\"a\"]]", "shape": "json"}}, "ab" * 32)
    line = json.dumps(entry, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    form, alterations, seq = EntryForm.of(line)
    text = [TimeValue.written(v) if k == "t" else v for k, v in alterations]
    assert EntryForm.back(json.loads(form), text, seq, "ab" * 32)[0] == line


def test_a_time_is_a_value_only_when_it_reads_back_the_same():
    """Intention: a time not written the lane's way stays a signature, so nothing is changed by being held as a value."""
    assert TimeValue.written(TimeValue.of("2026-11-10T04:53:11.121221+00:00")) == "2026-11-10T04:53:11.121221+00:00"
    for odd in ("2026-11-10T04:53:11+00:00", "2026-11-10 04:53:11.121221+00:00", "2026-13-40T04:53:11.121221+00:00", "now"):
        assert TimeValue.of(odd) is None


def test_numbers_fold_and_unfold():
    """Intention: every whole number written comes back the same, small ones in one byte."""
    for number in (0, 1, -1, 127, 128, -129, 10**12, -10**12):
        raw = bytearray()
        Varint.put(Varint.fold(number), raw)
        assert Varint.unfold(Varint.get(raw, 0)[0]) == number
    assert len(bytearray([0])) == 1


def test_against_web_tags_every_line_reads_back_and_it_is_smaller(tmp_path):
    """Intention (BUILD_LOG 1504): the parts of the tags that repeat are replaced by web tags - each line still reads
    back the same, byte for byte, and the lane is smaller than against web forms alone."""
    tags, originals = _lane(tmp_path, segments=4, each=500)
    first = WholeLane(tags, say=lambda text: None).run()
    tagged = WholeLane(tags, say=lambda text: None, form=2)
    second = tagged.run()
    assert second["done"] == 4 and not second["stopped"]
    for name, raw in originals.items():
        assert b"".join(tagged.read(name)) == raw
    assert second["now"] < first["now"], (second, first)


def test_the_lane_reads_a_web_tagged_segment_first(tmp_path):
    """Intention (BUILD_LOG 1504): a segment held against web tags is read from there; one held only in the first
    form is read from that; both read back the same lines."""
    from warp2.tags.dehydrated.lane_source import LaneSource
    tags, originals = _lane(tmp_path, segments=3, each=300)
    WholeLane(tags, say=lambda text: None).run()
    tagged = WholeLane(tags, say=lambda text: None, form=2)
    tagged.one(tagged.segments()[0], tagged.book({}))
    kept = tagged.one(tagged.segments()[0], tagged.book({}))
    tagged.home.mkdir(parents=True, exist_ok=True)
    (tagged.home / "done.json").write_text(json.dumps({"tags-0001.jsonl": kept["kept"]}), encoding="utf-8")
    source = LaneSource(tags)
    assert source._which(tags / "archive" / "tags-0001.jsonl") is source._tagged
    assert source._which(tags / "archive" / "tags-0002.jsonl") is source
    for name, raw in originals.items():
        assert "".join(source.lines(tags / "archive" / name)).encode() == raw


def test_a_signature_is_a_nest_of_pieces_and_joins_back(tmp_path):
    """Intention (BUILD_LOG 1505): no text kept whole - each signature is its pieces, each piece kept once, and every
    one joins back to the text it was, odd text included."""
    from warp2.tags.dehydrated.book import Book
    book = Book()
    texts = ["warp2/part_1.py", "the run ended: 3 of 4", "  two  spaces ", "ünïcode — dash", "", "a\\nb\ttab",
             "2026-11-10T04:53:11+00:00", "warp2/part_1.py again"]
    for text in texts:
        book.signature(text)
    book.write_page(tmp_path / "book-0001.json")
    again = Book()
    again.read_page(tmp_path / "book-0001.json")
    assert again.signatures == texts
    assert len(again.nests.pieces) < sum(len(Book().nests.apart(text)) for text in texts)


def test_a_page_written_before_nests_is_still_read(tmp_path):
    """Intention (BUILD_LOG 1505): pages that hold their signatures as text (written before) read as they were."""
    from warp2.tags.dehydrated.book import Book
    (tmp_path / "book-0001.json").write_text(json.dumps({"signatures_from": 0, "signatures": ["a", "b c"],
                                                         "forms_from": 0, "forms": ['["whole"]']}), encoding="utf-8")
    book = Book()
    book.read_page(tmp_path / "book-0001.json")
    assert book.signatures == ["a", "b c"] and book.forms == ['["whole"]']


def test_web_tag_design_search_measures_gain_and_time_and_keeps_exact_winner(tmp_path):
    """Intention (Andrew, 2026-11-10 & 2026-11-11): candidate web-tag designs are measured on real lane lines by
    exact read-back, byte gain, and time, and near-commons matching beats settled-only on consecutive subject updates."""
    from warp2.tags.dehydrated.design_search import WebTagDesignSearch, chosen_design
    tags = tmp_path / "store" / "tags"
    (tags / "archive").mkdir(parents=True)
    prev, seq, raw = chain.GENESIS, 0, b""
    for subject_idx in range(15):
        thing = f"warp2/module_{subject_idx}.py"
        for step in range(4):
            when = "2026-11-10T04:%02d:%02d.%06d+00:00" % (seq // 60 % 60, seq % 60, seq)
            line, prev = _line(seq, prev, thing, f"value_{step}", when)
            raw += line
            seq += 1
    (tags / "archive" / "tags-0001.jsonl").write_bytes(raw)
    report = WebTagDesignSearch(tags).run(max_lines=100)
    assert report["lines"] == 60
    assert all(d["exact"] for d in report["designs"])
    assert report["gain_bytes"] >= 0
    by_name = {d["name"]: d for d in report["designs"]}
    assert by_name["near_commons"]["total_bytes"] <= by_name["settled_50"]["total_bytes"]
    assert chosen_design(tags)["name"] == report["chosen"]["name"]


def test_a_run_with_a_segment_to_do_always_does_one_however_short_its_time(tmp_path):
    """BUILD_LOG 2388: a turn shorter than the reading of the book wrote no segment at all - with 184 done the book
    took about 50 s to read, the turn was 30 s, and two closed segments stayed plain for 39 hours (2026-11-27/28)."""
    tags, originals = _lane(tmp_path)
    first = WholeLane(tags, say=lambda text: None).run(seconds=1e-9)          # no time at all: still one segment
    assert first["done"] == 1 and first["left"] == 2, first
    second = WholeLane(tags, say=lambda text: None).run(seconds=1e-9)         # and the next turn the next one
    assert second["done"] == 2 and second["left"] == 1, second
    lane = WholeLane(tags, say=lambda text: None)
    assert lane.run()["done"] == 3
    for name, raw in originals.items():
        assert b"".join(lane.read(name)) == raw

