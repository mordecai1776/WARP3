# WARP3/warp2/tags/dehydrated/tests/test_a_segment_is_kept_as_ratio_sets_and_opens_to_the_very_bytes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/
#              test_a_segment_is_kept_as_ratio_sets_and_opens_to_the_very_bytes.py
#  Used by   : pytest.
#  Uses      : warp2/tags/dehydrated/{ratio_set,ratio_segment,book,
#              segment_writer,segment_reader}.py; warp2/record/chain.py.
#  Description:
#    FORM 3. A set of whole numbers kept as a ratio of its own offset from
#    Zipf's law comes back exactly - empty, one number, one number over and
#    over, a long tail - and sets written one after another are read one
#    after another. A real segment written in form 2 is re-coded into form 3,
#    opens back to the very form-2 bytes, reads out the very same lines, and
#    is smaller than form 2. A form 3 made against one book is not opened
#    against another.
#  User intention (Andrew, 2026-11-28 18:02): "the corpus should float and
#    the web tags should be stored to a ratio of the sets offset form ziffs
#    law." 18:03: "just for dehydration". BUILD_LOG 2405.
# ============================================================================
"""Form 3: a segment's numbers as ratio sets, and back to the very bytes."""
import json
import random
from pathlib import Path

import pytest

from warp2.record import chain
from warp2.tags.dehydrated import ratio_segment, ratio_set
from warp2.tags.dehydrated.book import Book
from warp2.tags.dehydrated.segment_reader import SegmentReader
from warp2.tags.dehydrated.segment_writer import SegmentWriter
from warp2.tags.dehydrated.whole_lane import WholeLane

SEED = 7


def _line(seq: int, prev: str, thing: str, value: str, when: str) -> tuple:
    """Intention: one entry the way the tag lane writes a stated fact, and its hash."""
    tags = [["s", thing], ["t", "thing", 0], ["s", "status"], ["t", "attribute", 2], ["s", value], ["t", 3, 4],
            ["t", 5, 1], ["s", when], ["t", "stated_at", 7], ["t", 8, 6], ["s", "web"], ["t", "run", 10], ["t", 11, 9]]
    entry = chain.link({"act": ["stated", 9], "seq": seq, "tags": tags, "ts": when}, prev)
    return json.dumps(entry, sort_keys=True, separators=(",", ":")).encode() + b"\n", entry["hash"]


def _segment(lines: int = 400) -> tuple:
    """Intention: a segment of the lane written small in form 2: the book, its bytes, its lines, how many."""
    prev, rows = chain.GENESIS, []
    for seq in range(lines):
        when = "2026-11-10T04:%02d:%02d.%06d+00:00" % (seq // 60 % 60, seq % 60, seq)
        line, prev = _line(seq, prev, f"warp2/part_{seq % 7}.py",
                           "built" if seq % 3 else "a longer value kept once", when)
        rows.append(line)
    book = Book()
    writer = SegmentWriter(book, form=2)
    for line in rows:
        writer.add(line)
    return book, bytes(writer.raw), rows, writer.entries


def test_a_set_of_numbers_is_kept_as_its_own_offset_from_zipf_and_comes_back_exactly():
    # Intention: the form carries its own order, so the set is read with nothing else in hand.
    rng = random.Random(SEED)
    sets = [[], [0], [5] * 100, [rng.randint(0, 50) for _ in range(2000)],
            [min(int(rng.paretovariate(1.2)), 5000) for _ in range(5000)], list(range(300))]
    for numbers in sets:
        assert ratio_set.back(ratio_set.kept(numbers)) == numbers


def test_sets_written_one_after_another_are_read_one_after_another():
    # Intention: a set says how many bytes its codes take, so what follows it in the same bytes is untouched.
    rng = random.Random(SEED)
    sets = [[rng.randint(0, 30) for _ in range(500)], [], [rng.randint(0, 9) for _ in range(300)]]
    raw, at = b"".join(ratio_set.kept(each) for each in sets), 0
    for each in sets:
        got, at = ratio_set.read_from(raw, at)
        assert got == each
    assert at == len(raw)


def test_a_segment_in_form_3_opens_to_the_very_form_2_bytes_and_reads_out_the_same_lines():
    # Intention: form 3 is a re-coding of form 2 and nothing else - the same bytes back, so the same lines back.
    book, raw, rows, entries = _segment()
    form = ratio_segment.squeezed(book, raw, entries)
    assert ratio_segment.is_form_3(form) and not ratio_segment.is_form_3(raw)
    assert ratio_segment.opened(book, form) == raw
    reader = SegmentReader(book, form, entries, chain.GENESIS, 3)
    assert list(reader.lines()) == rows


def test_a_segment_in_form_3_is_smaller_than_form_2():
    # Intention: the reason it exists. Measured on the lane's own shape; the writer keeps it only when smaller.
    book, raw, _rows, entries = _segment()
    assert len(ratio_segment.squeezed(book, raw, entries)) < len(raw)


def test_bytes_that_are_not_form_3_are_not_opened_as_form_3():
    # Intention: no guessing - bytes say for themselves what they are, and the wrong bytes are said, not read.
    book, raw, _rows, entries = _segment()
    with pytest.raises(ValueError):
        ratio_segment.opened(book, raw)


def _lane(tmp_path, segments: int = 2, each: int = 150):
    """Intention: a lane of closed segments on disk; the folder and every original's bytes."""
    tags = tmp_path / "store" / "tags"
    (tags / "archive").mkdir(parents=True)
    prev, seq, originals = chain.GENESIS, 0, {}
    for number in range(1, segments + 1):
        raw = b""
        for _ in range(each):
            when = "2026-11-10T04:%02d:%02d.%06d+00:00" % (seq // 60 % 60, seq % 60, seq)
            line, prev = _line(seq, prev, f"warp2/part_{seq % 7}.py",
                               "built" if seq % 3 else "a longer value kept once", when)
            raw += line
            seq += 1
        name = f"tags-{number:04d}.jsonl"
        (tags / "archive" / name).write_bytes(raw)
        originals[name] = raw
    return tags, originals


def test_a_lane_asked_for_form_3_writes_it_and_reads_every_line_back(tmp_path):
    # Intention (BUILD_LOG 2408): end to end - the lane asked for form 3 writes form 3, its record says so, and
    # every line of every segment comes back from the small form alone, byte for byte.
    tags, originals = _lane(tmp_path)
    lane = WholeLane(tags, say=lambda _text: None, form=3)
    said = lane.run()
    assert said["done"] == len(originals) and not said["stopped"]
    done = lane.record()
    assert [done[name]["format"] for name in sorted(originals)] == [3] * len(originals)
    for name, raw in originals.items():
        assert b"".join(lane.read(name)) == raw
        assert (tags / "archive" / name).read_bytes() == raw          # the original is untouched


def test_a_lane_asked_for_form_3_writes_form_2_when_form_3_is_no_smaller(tmp_path, monkeypatch):
    # Intention (BUILD_LOG 2408): the form that does not pay is not written. Nothing is left unwritten over it:
    # form 2's bytes go down as they are, and the record says 2.
    tags, originals = _lane(tmp_path, segments=1)
    monkeypatch.setattr(ratio_segment, "squeezed", lambda book, raw, entries: bytes(raw) + b"\0" * 32)
    lane = WholeLane(tags, say=lambda _text: None, form=3)
    assert lane.run()["done"] == 1
    done = lane.record()
    name = sorted(originals)[0]
    assert done[name]["format"] == 2 and b"".join(lane.read(name)) == originals[name]


def test_form_2_bytes_that_begin_with_form_3s_mark_are_still_read_as_form_2():
    # Intention (BUILD_LOG 2411): a varint stream can begin with ANY byte, so form 2 bytes can begin with form 3's
    # mark by chance (1 in 65,536). The record says which form a segment is in; the bytes never do. Read the other
    # way round, a segment would be opened as form 3 and its lines lost.
    book, raw, rows, entries = _segment()
    pretend = ratio_segment.MARK + raw[2:]                      # as if the first two numbers came out as "R3"
    assert ratio_segment.is_form_3(pretend)                     # the bytes do look like form 3
    reader = SegmentReader(book, pretend, entries, chain.GENESIS, 2)
    assert reader.format == 2 and reader.raw is pretend         # and the record says 2, so form 2 it is
    assert list(SegmentReader(book, raw, entries, chain.GENESIS, 2).lines()) == rows


def test_a_set_says_in_itself_how_many_bands_and_how_fine_a_step_it_was_kept_with():
    # Intention (BUILD_LOG 2436): the bands and the step are what the medians MEAN, so they are written in the
    # form. A set kept at four bands reads back while the code is written for eight, which is what lets the
    # compression mine turn them without making anything already kept unreadable.
    from warp2.tags.dehydrated import floating
    numbers = [(at * 7) % 23 for at in range(600)]
    coarse = ratio_set.kept(numbers, bands=4, step=8)
    fine = ratio_set.kept(numbers, bands=16, step=32)
    assert (floating.BANDS, floating.STEP) == (8, 16)          # the code itself did not move
    assert ratio_set.back(coarse) == numbers and ratio_set.back(fine) == numbers
    assert coarse != fine                                      # two different forms of the same numbers
    said = ratio_set.HEAD.unpack_from(coarse, 0)
    assert (said[-2], said[-1]) == (4, 8)                      # the form says which was used
    assert ratio_set.HEAD.unpack_from(fine, 0)[-2:] == (16, 32)
    # nothing handed in: what the code is written with, and the form says that
    assert ratio_set.HEAD.unpack_from(ratio_set.kept(numbers), 0)[-2:] == (8, 16)
    assert ratio_set.HEAD.unpack_from(ratio_set.kept([]), 0)[-2:] == (8, 16)
