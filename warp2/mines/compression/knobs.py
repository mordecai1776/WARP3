# WARP3/warp2/mines/compression/knobs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/mines/compression/knobs.py
#  Used by   : warp2/mines/compression/{dig,best,space}.py; the tests.
#  Uses      : warp2/equation_book/{keep,kept_files}.py (how a file is kept by
#              function, and read back); warp2/tags/dehydrated/ratio_set.py
#              (a set of numbers kept as its offset from Zipf's law);
#              warp2/tags/dehydrated/varint.py (the lane's own way of writing
#              whole numbers - what the ratio form is read against);
#              (stdlib) time.
#  Description:
#    WHAT THE COMPRESSION MINE MAY TURN, HOW THE THINGS IT TURNS GROUP, AND
#    HOW ONE READING IS TAKEN. A knob is one thing about the way the warp
#    writes what it writes that CAN be turned without making anything already
#    written unreadable - every form here says in itself what it used, so a
#    new value never reaches back.
#    KNOBS GROUP INTO FORMS (BUILD_LOG 2436). A form is one way of writing;
#    its knobs are the things about THAT way, and they are read TOGETHER,
#    because that is what a permutation is. Turning the function book's piece
#    and the ratio form's bands in one reading would say nothing: they write
#    different things. Turning bands and step together says plenty.
#      * function_book - a file kept as the rules that make it.
#        - chunk_bytes: how big a piece it keeps at once (kept_files.CHUNK).
#          The kept form says how long each chunk is, so any value reads back.
#      * number_set - a set of whole numbers kept so it reads back alone.
#        - set_form: WHICH WAY - "ratio" (the set's own order priced by its
#          offset from Zipf's law) or "varint" (each number in as few bytes as
#          it needs, which is what the lane writes now). The record of a
#          segment says which form it is in (BUILD_LOG 2411), so the way may
#          move and every old segment still opens.
#        - zipf_bands: how many bands a doubling of rank is cut into before
#          the median offset is taken. THE FORM SAYS IT (BUILD_LOG 2436).
#        - zipf_step: how finely one median is kept. THE FORM SAYS IT.
#          Both only mean anything when the way is "ratio", which is said
#          here as `only_when`, so the mine does not read the same bytes twice
#          under two names.
#    A reading is: take the sample as it is, keep it with the form's knobs at
#    the point being read, READ IT BACK AND CHECK IT IS THE VERY SAME BYTES,
#    and say what it came to and what it cost. A reading that does not come
#    back the same is not a smaller form, it is a wrong one, and the mine
#    says so.
#    THE LADDER IS RELATIVE, NOT A LIST: a number knob is read at its best
#    halved and at its best doubled, a way knob at every other way it has, so
#    the mine walks towards what wins and keeps walking as the data changes.
#    No value is set anywhere; the current best is where the walk starts.
#  User intention (Andrew, 2026-11-29 15:19): "There should also be a mine for
#    the internal compression." 2026-11-29 18:06, asking whether it looks at
#    every permutation said before: 2026-11-18 02:41 "we need to try to cover
#    as much of the permutation space that we can at the start because we
#    don't know what will pay off." Project rules: "no hard limits - the
#    design of the program itself is the limitation needed."
#    BUILD_LOG 2427, 2436.
# ============================================================================
"""The knobs the compression mine may turn, grouped by the form they are about, and how one reading is taken."""
from __future__ import annotations

import time


def _function_book_reading(point: dict, raw: bytes) -> dict:
    """Intention: the sample kept by function with chunks of `chunk_bytes`, read back, and what it came to."""
    from warp2.equation_book.keep import keep_bytes
    from warp2.equation_book.kept_files import back, joined
    size = max(1, int(point["chunk_bytes"]))
    pieces = [bytes(raw[at:at + size]) for at in range(0, len(raw), size)] or [b""]
    began = time.monotonic()
    kept = joined([keep_bytes(piece) for piece in pieces])
    seconds = time.monotonic() - began
    return {"bytes": len(kept), "seconds": seconds, "same": back(kept) == bytes(raw), "pieces": len(pieces)}


def _varint_set(numbers: list) -> tuple:
    """Intention: a set of whole numbers written the lane's own way, and the same numbers read back out of it -
    what the ratio form is read against, in the warp's own words and not a copy of them."""
    from warp2.tags.dehydrated.varint import Varint
    out = bytearray()
    for number in numbers:
        Varint.put(int(number), out)
    form = bytes(out)
    back, at = [], 0
    while at < len(form):
        number, at = Varint.get(form, at)
        back.append(number)
    return form, back


def _book_set(numbers: list, seconds: float) -> tuple:
    """A set of whole numbers kept as THE NUMBER BOOK AND THE ORDER THEY COME IN, and the same numbers read back
    out of those bytes alone.

    Intention (BUILD_LOG 2466): the book holds each DIFFERENT number once, at the least form found for it
    (warp2/numbers/), so a set is the book plus one place a number, in order - a repeated number costs its place
    and nothing more. The form says how long the book is, then the places follow, so it reads back on its own and
    can be set beside the ratio form and the lane's own varints on the very same numbers.
    """
    from warp2.numbers.book import Book
    from warp2.tags.dehydrated.varint import Varint
    book = Book.opened(b"")
    places = [book.keep(int(number), seconds=float(seconds)) for number in numbers]
    kept = book.written()
    out = bytearray()
    Varint.put(len(kept), out)
    out += kept
    for place in places:
        Varint.put(int(place), out)
    form = bytes(out)
    # read it back from the bytes alone
    how_long, at = Varint.get(form, 0)
    again = Book.opened(form[at:at + int(how_long)])
    at += int(how_long)
    got = []
    while at < len(form):
        place, at = Varint.get(form, at)
        got.append(again.number_at(int(place)))
    return form, got


def _number_set_reading(point: dict, raw: bytes) -> dict:
    """Intention: the sample's bytes read as a set of whole numbers and kept the way this point says - as a ratio
    of the set's own offset from Zipf's law at these bands and this step, as the number book's least forms, or
    each number in as few bytes as it needs - read back, and what it came to."""
    numbers = list(bytes(raw))
    way = str(point.get("set_form", "ratio"))
    began = time.monotonic()
    if way == "varint":
        form, got = _varint_set(numbers)
    elif way == "book":
        # Intention (BUILD_LOG 2466): a book of 256 different byte values is a book of small numbers, where the
        # book measured itself to LOSE (2026-11-29) - which is exactly why the mine should read it rather than
        # anyone deciding it. How long one number's search may take is its own knob, in thousandths of a second.
        form, got = _book_set(numbers, float(point.get("book_thousandths", 1)) / 1000.0)
    else:
        from warp2.tags.dehydrated import ratio_set
        form = ratio_set.kept(numbers, bands=int(point["zipf_bands"]), step=int(point["zipf_step"]))
        got = ratio_set.back(form)
    seconds = time.monotonic() - began
    return {"bytes": len(form), "seconds": seconds, "same": got == numbers, "pieces": 1}


# Intention: each knob - which form it is about, whether it is a number to be walked or a way to be chosen, where
# its value lives in the code (for the note a reading carries), the smallest and largest it may be read at (the
# edges of what the form itself can say, not a choice), and what else must hold for it to mean anything.
# `at_least`/`at_most` are the form's own limits: a chunk of nought bytes is not a chunk, a band count over a
# thousand says more medians than a doubling of rank can hold apart, and a step over 255 does not fit the byte
# the form keeps it in.
KNOBS = {
    "chunk_bytes": {"form": "function_book", "kind": "number", "at_least": 1024, "at_most": 1 << 24,
                    "where": "warp2/equation_book/kept_files.py CHUNK"},
    "set_form": {"form": "number_set", "kind": "way", "ways": ("ratio", "varint", "book"),
                 "where": "warp2/tags/dehydrated/whole_lane.py written_form"},
    "zipf_bands": {"form": "number_set", "kind": "number", "at_least": 1, "at_most": 1024,
                   "only_when": ("set_form", "ratio"),
                   "where": "warp2/tags/dehydrated/floating.py BANDS"},
    "zipf_step": {"form": "number_set", "kind": "number", "at_least": 1, "at_most": 255,
                  "only_when": ("set_form", "ratio"),
                  "where": "warp2/tags/dehydrated/floating.py STEP"},
    # Intention (BUILD_LOG 2466): how long the number book's search for ONE number's least form may take, in
    # thousandths of a second. It is not written in the form - what is written is whatever form the search found,
    # and every form reads back on its own - so turning it can only change how deep the search went, never what
    # an old set means. The edges are the form's own: nought time finds the plain number, and a second a number
    # is already far longer than a whole reading may take.
    "book_thousandths": {"form": "number_set", "kind": "number", "at_least": 1, "at_most": 1000,
                         "only_when": ("set_form", "book"),
                         "where": "warp2/numbers/least.py least(seconds=)"},
}

# Intention: each form - the knobs that are about it, in the order they are walked, and how a reading of it is
# taken. The mine reads one form at a time, because two forms write different things and a reading that moved
# both would say nothing about either.
FORMS = {
    "function_book": {"knobs": ("chunk_bytes",), "reading": _function_book_reading,
                      "kind": "a file kept as the rules that make it"},
    # Intention: the set this form is read on is THE SAMPLE'S OWN BYTES AS WHOLE NUMBERS. It is a real set of
    # whole numbers, of the sizes the lane's sets are, and it costs nothing to get at; it is not the lane's tag
    # numbers themselves, so the row says what it was read on and the kind says what the set was.
    "number_set": {"knobs": ("set_form", "zipf_bands", "zipf_step", "book_thousandths"),
                   "reading": _number_set_reading,
                   "kind": "a set of whole numbers (the sample's bytes) kept so it reads back alone"},
}


def as_written() -> dict:
    """Intention: each knob's value as the code stands now - where the mine's walk starts before it has a best.

    `set_form` starts at "varint" because that is what the lane writes today (whole_lane form 2 writes its
    numbers each in as few bytes as it needs). The ratio form is built and reads back (BUILD_LOG 2405) and was
    measured by hand once at 0.709 of form 2 with the function book over it; what the mine reads here is that
    choice made again and again on real bytes, so it is proven rather than fixed.
    """
    from warp2.equation_book.kept_files import CHUNK
    from warp2.tags.dehydrated.floating import BANDS, STEP
    return {"chunk_bytes": int(CHUNK), "zipf_bands": int(BANDS), "zipf_step": int(STEP), "set_form": "varint",
            "book_thousandths": 1}


def ladder(name: str, best) -> list:
    """Intention: the values of this knob worth reading next - a number at its best halved and its best doubled,
    kept inside what the form can say; a way at every other way it has. Relative, so the walk goes on wherever
    the best has got to."""
    knob = KNOBS[str(name)]
    if knob["kind"] == "way":
        return [way for way in knob["ways"] if way != best]
    out = []
    for value in (int(best) // 2, int(best) * 2):
        value = max(int(knob["at_least"]), min(int(knob["at_most"]), int(value)))
        if value != int(best) and value not in out:
            out.append(value)
    return out


def means_anything(name: str, point: dict) -> bool:
    """Intention: whether this knob is used at all at this point - the bands of a set kept as varints are not
    written and not read, so moving them there would be the same reading under another name."""
    holds = KNOBS[str(name)].get("only_when")
    if not holds:
        return True
    other, wanted = holds
    return str(point.get(other)) == str(wanted)
