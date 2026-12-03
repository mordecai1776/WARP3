# WARP3/warp2/tags/dehydrated/ratio_set.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/dehydrated/ratio_set.py
#  Used by   : warp2/tags/dehydrated/ratio_segment.py (a segment's streams of
#              numbers); bench/ratio_segment_bench.py.
#  Uses      : warp2/tags/dehydrated/floating.py (medians_of, shares, STEP,
#              BANDS - the same offset from Zipf, kept the same way, so one
#              reader of both needs one rule);
#              projects/behemoth_eye/eye/held_small/zipf_lane.py (lengths_of,
#              canonical, _write, _read - the shortest whole-bit codes for a
#              curve, written and read); numpy; (stdlib) struct.
#  Description:
#    A SET OF WHOLE NUMBERS KEPT AS A RATIO OF THE SET'S OWN OFFSET FROM
#    ZIPF'S LAW, CARRYING ITS OWN ORDER. The set says which numbers it uses,
#    most used first; each number is then written as the shortest whole-bit
#    code for its place in that order on Zipf's law lifted by this set's own
#    offset (floating.py works the offset out: for each band of rank, the
#    median of how far the counts there sit from plain Zipf).
#    WHY ITS OWN ORDER AND NOT A FLOATING CORPUS. Measured on five real KG
#    segments (BUILD_LOG 2393): each set against its own order 0.806 of what
#    is written now, the corpus floating 0.810 - the order's bytes pay for
#    themselves. And a set that carries its own order is read on its own:
#    the KG reads a segment anywhere in the lane, and a floating corpus must
#    be the corpus of that moment, which means walking every segment before
#    it. Nothing here floats, so nothing has to be replayed.
#    This is the dehydration layer only. The internal compression (the pieces
#    book, the function book, the keeper's ways) is not touched by it.
#  User intention (Andrew, 2026-11-28 18:02): "the corpus should float and
#    the web tags should be stored to a ratio of the sets offset form ziffs
#    law." 18:03: "just for dehydration". 2026-11-25 00:19: "Zipf's law is
#    the universal average. We need to figure out the median of where the
#    actual data that we're working with sits within Zipf's law. Then we need
#    to adjust that." BUILD_LOG 2405.
# ============================================================================
"""One set of whole numbers, carrying its own order, priced by its own offset from Zipf's law."""
from __future__ import annotations

import struct

import numpy as np

from warp2.tags.dehydrated import floating
from warp2.tags.dehydrated.floating import medians_of, shares

# Intention: how many numbers the set holds, how many different numbers it uses, how many bytes its codes take,
# how many medians, how many bands of rank a doubling was cut into, and how finely a median was kept. The codes'
# byte count is written so a set is stepped over without reading it, and so sets written one after another are
# read one after another. The bands and the step are written (BUILD_LOG 2436) because they are what the medians
# MEAN: a set written with eight bands and read with four lifts the curve at the wrong ranks and gives the wrong
# numbers back. Written down, the compression mine may turn them and nothing already kept becomes unreadable.
HEAD = struct.Struct("<QLLBHB")


def _numbers(values, out: bytearray) -> None:
    """Intention: whole numbers written each in as few bytes as it needs (the lane's own way)."""
    for number in values:
        number = int(number)
        while True:
            low = number & 0x7F
            number >>= 7
            out.append(low | (0x80 if number else 0))
            if not number:
                break


def _read_numbers(raw, at: int, how_many: int) -> tuple:
    """Intention: that many whole numbers back, and the place after them."""
    out = []
    while len(out) < how_many:
        number = shift = 0
        while True:
            byte = raw[at]
            at += 1
            number |= (byte & 0x7F) << shift
            shift += 7
            if not byte & 0x80:
                break
        out.append(number)
    return out, at


def order_of(numbers) -> list:
    """Intention: the numbers the set uses, most used first, then the smaller number first - the set's own order."""
    tally: dict = {}
    for number in numbers:
        tally[number] = tally.get(number, 0) + 1
    return sorted(tally, key=lambda number: (-tally[number], number))


def kept(numbers, bands: int | None = None, step: int | None = None) -> bytes:
    """Intention: one set in its form, read back here before it is given - a set that would not come back the same
    is never handed on. An empty set is its head alone.

    Intention (BUILD_LOG 2436): the bands and the step may be handed in, so the compression mine can keep the same
    numbers at one value and at another and see which is smaller. Nothing handed in: what the code is written
    with, read at the moment of the call. Either way the form says which was used, so it reads back on its own.
    """
    from projects.behemoth_eye.eye.held_small.zipf_lane import canonical, lengths_of, _write
    numbers = [int(number) for number in numbers]
    bands = int(floating.BANDS if bands is None else bands)
    step = int(floating.STEP if step is None else step)
    if not numbers:
        return HEAD.pack(0, 0, 0, 0, bands, step)
    order = order_of(numbers)
    place = {number: at for at, number in enumerate(order)}
    ranks = np.asarray([place[number] for number in numbers], dtype=np.int64)
    medians = medians_of(np.bincount(ranks, minlength=len(order)), bands, step)
    lengths = lengths_of(shares(len(order), medians, bands, step))
    codes, _by_code, _first, _many, _start = canonical(lengths)
    body = _write(ranks, codes, lengths)
    out = bytearray(HEAD.pack(len(numbers), len(order), len(body), len(medians), bands, step))
    _numbers(order, out)
    out += struct.pack(f"<{len(medians)}h", *medians)
    out += body
    form = bytes(out)
    if back(form) != numbers:
        raise ValueError("a set did not read back the same from its ratio form; it was not kept")
    return form


def back(form: bytes) -> list:
    """Intention: the set's numbers, exactly as they went in - from the form alone, nothing else needed."""
    numbers, _at = read_from(bytes(form), 0)
    return numbers


def read_from(raw: bytes, at: int) -> tuple:
    """Intention: (the set's numbers, the place after its form) - so sets written one after another are read one
    after another without each saying how long it is."""
    from projects.behemoth_eye.eye.held_small.zipf_lane import canonical, lengths_of, _read
    how_many, how_many_used, how_body, how_medians, bands, step = HEAD.unpack_from(raw, at)
    at += HEAD.size
    if not how_many:
        return [], at
    order, at = _read_numbers(raw, at, int(how_many_used))
    medians = list(struct.unpack_from(f"<{how_medians}h", raw, at))
    at += 2 * how_medians
    lengths = lengths_of(shares(len(order), medians, int(bands), int(step)))
    _codes, by_code, first, many, start = canonical(lengths)
    ranks = _read(np.frombuffer(raw, dtype=np.uint8, offset=at, count=int(how_body)),
                  int(how_many), first, many, start, by_code)
    return [order[int(rank)] for rank in ranks], at + int(how_body)
