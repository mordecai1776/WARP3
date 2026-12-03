# WARP3/warp2/tags/dehydrated/ratio_segment.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/ratio_segment.py
#  Used by   : warp2/tags/dehydrated/{whole_lane,segment_reader}.py (form 3);
#              bench/ratio_segment_bench.py.
#  Uses      : warp2/tags/dehydrated/{ratio_set,entry_form,varint}.py.
#  Description:
#    A SEGMENT'S SMALL BYTES KEPT AS RATIO SETS - FORM 3.
#    Form 2 writes, for each line, its web tag's number, its step in the
#    order, and one value for each place the web tag does not fill, all as
#    varints one after another. Form 3 writes THE SAME NUMBERS, taken apart
#    into the three streams they belong to (web tags, steps, values) and each
#    stream kept as a ratio of its own offset from Zipf's law (ratio_set.py).
#      * `streams_of` walks the form-2 bytes exactly as the reader walks them,
#        so every number lands in the stream it was written for.
#      * `squeezed` gives form 3; `opened` gives the form-2 bytes back, byte
#        for byte, from the three streams and the same book.
#    Nothing is thrown away and nothing is guessed: form 3 is a RE-CODING of
#    form 2, so the lines read out of it are the lines form 2 holds. The
#    writer keeps form 3 only when it is smaller AND opens back to the very
#    bytes of form 2 (whole_lane.py checks that before anything is written).
#    This is the dehydration layer only - the warp's internal compression is
#    not touched by it.
#  User intention (Andrew, 2026-11-28 18:02): "the corpus should float and
#    the web tags should be stored to a ratio of the sets offset form ziffs
#    law." 18:03: "just for dehydration". 18:58: "2 get it done".
#    BUILD_LOG 2405.
# ============================================================================
"""A segment's small bytes as three ratio sets, and back."""
from __future__ import annotations

import struct

from warp2.tags.dehydrated import ratio_set
from warp2.tags.dehydrated.entry_form import EntryForm
from warp2.tags.dehydrated.varint import Varint

MARK = b"R3"   # Intention: form 3's first two bytes, so bytes handed to a reader say for themselves what they are
HEAD = struct.Struct("<2sQ")   # Intention: the mark and how many lines the segment holds


def streams_of(book, raw, entries: int) -> dict:
    """Intention: the form-2 bytes taken apart into the streams each written number belongs to - the entry's web
    tag, its step in the order, and the values that fill the places the web tag leaves. Walked exactly as
    SegmentReader walks it, so the three streams together ARE the segment's numbers, in order."""
    at, web, steps, values = 0, [], [], []
    needs: dict = {}
    for _ in range(int(entries)):
        tag, at = Varint.get(raw, at)
        web.append(tag)
        number, filled = book.web_tags[tag]
        fixed = dict(filled)
        step, at = Varint.get(raw, at)
        steps.append(step)
        if number not in needs:
            import json
            needs[number] = EntryForm.needs(json.loads(book.forms[number]))
        for place in range(needs[number]):
            if place in fixed:
                continue
            value, at = Varint.get(raw, at)
            values.append(value)
    if at != len(raw):
        raise ValueError(f"the segment's bytes did not walk out whole: {at} of {len(raw)}")
    return {"web": web, "step": steps, "value": values}


def squeezed(book, raw, entries: int) -> bytes:
    """Intention: form 3 for these form-2 bytes - the mark, how many lines, then the three streams as ratio sets.
    Read back here before it is given: bytes that would not open to the very form-2 bytes are never handed on."""
    streams = streams_of(book, raw, entries)
    out = bytearray(HEAD.pack(MARK, int(entries)))
    for name in ("web", "step", "value"):
        out += ratio_set.kept(streams[name])
    form = bytes(out)
    if opened(book, form) != bytes(raw):
        raise ValueError("a segment did not open back to its form-2 bytes; form 3 was not kept")
    return form


def is_form_3(raw) -> bool:
    """Intention: whether these bytes are form 3 - said by the bytes themselves, not by what anyone remembers."""
    return bytes(raw[:2]) == MARK


def opened(book, form) -> bytes:
    """Intention: the form-2 bytes back, byte for byte, from form 3 and the same book."""
    raw = bytes(form)
    mark, entries = HEAD.unpack_from(raw, 0)
    if mark != MARK:
        raise ValueError("these bytes are not a segment in form 3")
    at, streams = HEAD.size, {}
    for name in ("web", "step", "value"):
        streams[name], at = ratio_set.read_from(raw, at)
    if at != len(raw):
        raise ValueError(f"form 3's sets did not read out whole: {at} of {len(raw)}")
    out, needs = bytearray(), {}
    web, steps, values = iter(streams["web"]), iter(streams["step"]), iter(streams["value"])
    for _ in range(int(entries)):
        tag = next(web)
        Varint.put(tag, out)
        number, filled = book.web_tags[tag]
        fixed = dict(filled)
        Varint.put(next(steps), out)
        if number not in needs:
            import json
            needs[number] = EntryForm.needs(json.loads(book.forms[number]))
        for place in range(needs[number]):
            if place not in fixed:
                Varint.put(next(values), out)
    return bytes(out)
