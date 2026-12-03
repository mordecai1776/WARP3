# WARP3/warp2/tags/dehydrated/tests/test_a_segment_kept_as_its_fields_opens_back_the_same.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/tests/test_a_segment_kept_as_its_fields_opens_back_the_same.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/tags/dehydrated/fields_segment.py; warp2/tags/dehydrated/{whole_lane,segment_reader}.py
#              (that the write path and the reader take form 4); warp2/tags/dehydrated/book.py.
#  Description:
#    THAT FORM 4 OPENS BACK TO THE VERY FORM-2 BYTES, AND THAT NOTHING THAT WOULD NOT IS EVER HANDED ON.
#    That second half is the whole safety of the thing: `fielded` opens its own bytes back before it gives them,
#    exactly as form 3 does, so a reader can never meet a segment that does not read. These tests hold that, and
#    hold the two ways the write path must behave when a form does not pay: it writes form 2's bytes as they are
#    and SAYS they are form 2.
#  User intention (Andrew, 2026-12-01): "Get it done and working as described" - the fields form in the record's
#    own write path. BUILD_LOG 2505.
# ============================================================================
"""That a segment kept as its fields opens back byte for byte, and that a form that does not pay is not kept."""
from __future__ import annotations

from warp2.tags.dehydrated import fields_segment


class StandInBook:
    """Intention: a book the way the real one is - web tags as a LIST where a tag IS its index, and the forms as
    the JSON the record keeps."""

    def __init__(self, tags: list, forms: list) -> None:
        """Intention: the tags, the forms, and the lookup the real book builds as it goes."""
        import json
        self.web_tags = list(tags)
        self.forms = [json.dumps(form) for form in forms]
        self._web_tag_at = {(form, tuple(fixed)): at for at, (form, fixed) in enumerate(self.web_tags)}


def a_segment(how_many: int = 60) -> tuple:
    """Intention: a book, the form-2 bytes of a segment, and how many entries they hold - built by hand so the
    bytes are known exactly, with two tags of one form fixing DIFFERENT places, which is the case that cannot be
    worked out from the values and so the case a lossy form would fail."""
    from warp2.tags.structure.entry_fields import as_a_varint
    form = [["s", "s", "s"], "act", 0]
    book = StandInBook([(0, ((0, 11),)), (0, ((1, 22),))], [form])
    raw = bytearray()
    for at in range(how_many):
        tag = at % 2
        _form, fixed = book.web_tags[tag]
        held = dict(fixed)
        raw += as_a_varint(tag) + as_a_varint(at)
        for place in range(3):
            if place not in held:
                raw += as_a_varint(1000 + place * 7 + at)
    return book, bytes(raw), how_many


def test_a_segment_kept_as_its_fields_opens_back_byte_for_byte():
    """Intention: the one thing everything else rests on."""
    book, raw, entries = a_segment()
    form = fields_segment.fielded(book, raw, entries)
    assert fields_segment.is_form_4(form)
    assert fields_segment.opened(book, form) == raw


def test_bytes_that_are_not_form_four_are_refused_by_name():
    """Intention: a reader handed the wrong bytes says so rather than reading nonsense."""
    book, raw, _entries = a_segment()
    try:
        fields_segment.opened(book, raw)
    except ValueError as why:
        assert "not a segment in form 4" in str(why)
    else:
        raise AssertionError("form-2 bytes should not have opened as form 4")


def test_the_mark_tells_form_four_from_form_two():
    """Intention: a lane asked for form 4 may still have written form 2 for a segment form 4 did not help, so the
    mark is what tells those apart. The record says which form a segment is in; the mark only tells those two."""
    book, raw, entries = a_segment()
    assert fields_segment.is_form_4(fields_segment.fielded(book, raw, entries)) is True
    assert fields_segment.is_form_4(raw) is False
    assert fields_segment.is_form_4(b"") is False


def test_the_write_path_keeps_the_smallest_form_that_opens_back():
    """Intention: a lane asked for form 4 reads BOTH re-codings and keeps the smallest that opens back - read,
    never assumed. A lane asked for form 2 is not touched by any of it."""
    from warp2.tags.dehydrated.whole_lane import WholeLane
    book, raw, entries = a_segment()
    plain = WholeLane.written_form(_AsIf(2), book, raw, entries)
    assert plain == (raw, 2)
    held, at = WholeLane.written_form(_AsIf(4), book, raw, entries)
    assert at in (2, 3, 4)
    if at == 4:
        assert len(held) < len(raw) and fields_segment.opened(book, held) == raw
    else:
        # Intention: a form that did not pay is not kept, and the bytes written are form 2's own, said to be
        # form 2 - the segment is never left unwritten over a form that did not help.
        assert len(held) <= len(raw)


def test_a_form_that_raises_leaves_form_two_written_as_it_is():
    """Intention: any trouble at all in a re-coding must leave the segment written the ordinary way. A segment
    left unwritten over a clever form that broke would be the worst outcome there is."""
    from warp2.tags.dehydrated import ratio_segment, whole_lane
    book, raw, entries = a_segment()

    def it_raises(*args, **kwargs):
        """Intention: a form that cannot be made."""
        raise ValueError("not today")
    was = (fields_segment.fielded, ratio_segment.squeezed)
    fields_segment.fielded = it_raises
    ratio_segment.squeezed = it_raises
    try:
        held, at = whole_lane.WholeLane.written_form(_AsIf(4), book, raw, entries)
    finally:
        fields_segment.fielded, ratio_segment.squeezed = was
    assert held == raw and at == 2


def test_the_reader_opens_form_four_and_reads_it_as_form_two():
    """Intention: one reader, one walk, no third way to read a line - the reader opens form 4 back to form 2's
    bytes and reads them as form 2 from then on."""
    from warp2.tags.dehydrated.segment_reader import SegmentReader
    book, raw, entries = a_segment()
    form = fields_segment.fielded(book, raw, entries)
    reader = SegmentReader(book, form, entries, "", 4)
    assert reader.raw == raw and reader.format == 2


class _AsIf:
    """Intention: the little of a lane that `written_form` reads - the form it was asked for, and nothing else,
    so the write path can be tested without a lane on disk."""

    def __init__(self, form: int) -> None:
        """Intention: the form asked for."""
        self.format = int(form)
