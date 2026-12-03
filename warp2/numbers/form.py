# WARP3/warp2/numbers/form.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/numbers/form.py
#  Used by   : warp2/numbers/{book,least}.py; warp2/numbers/tests/.
#  Uses      : warp2/tags/dehydrated/varint.py (the warp's own way of writing
#              a whole number in as few bytes as it needs, and of folding one
#              that may be negative); warp2/equation_book/keep.py (a number's
#              own bytes kept as the rules that make them) - brought in only
#              when that way is read or written.
#  Description:
#    THE WAYS A NUMBER MAY BE WRITTEN DOWN, AND WHAT EACH COSTS. Every form
#    begins with one byte saying which way it is, so a form read on its own
#    says what it is; everything after that is the way's own parts, each a
#    whole number in as few bytes as it needs.
#      * plain  - the number itself. The floor: no way may be kept that is
#        bigger than this, so the book never makes a number cost more.
#      * book   - a POINTER to a number the book already holds. This is the
#        whole reason for the book: a number met twice is paid for once
#        (Andrew, 2026-11-17 03:36: "a pointer of 30 can point to over a
#        quintillion numbers or known saved things").
#      * sum, times, power - the number made from numbers THE BOOK ALREADY
#        HOLDS: a + b, a * b + c, a ** b + c. These are the nesting: the
#        parts are pointers, and what they point at is itself a form, so
#        reading a number walks down through the book.
#      * digits - the number's own bytes kept as the rules that make them
#        (the function book). For a long number whose digits have a shape.
#      * chunks - the number cut into pieces of the same width, EACH PIECE ITS
#        OWN FORM (Andrew, 2026-11-17 23:34: "create numbers by storing the
#        number as chunks that have to be worked out again in some way, where
#        just a group of seeds is stored"). This is the nested form proper: a
#        piece may be a pointer, a sum, or chunks again.
#    A FORM ONLY EVER POINTS BACKWARDS. A number's parts are places the book
#    already held when the form was made, so reading can never go round in a
#    circle and never needs a depth to be set anywhere.
#  User intention (Andrew, 2026-11-29 18:36): "we also need to save the least
#    to generate a number and we need to store that in a nested form that is
#    compressed in its own compression." BUILD_LOG 2437.
# ============================================================================
"""The ways a number may be written down, each read back from its own bytes."""
from __future__ import annotations

from warp2.tags.dehydrated.varint import Varint

# Intention: which way a form is, as its first byte. The numbers are the order the ways were built in and are
# written down, so a way added later never changes what an old form means.
PLAIN, POINTER, SUM, TIMES, POWER, DIGITS, CHUNKS = range(7)

NAMES = {PLAIN: "plain", POINTER: "book", SUM: "sum", TIMES: "times", POWER: "power",
         DIGITS: "digits", CHUNKS: "chunks"}


def _put(way: int, *numbers) -> bytes:
    """Intention: a form as its way and its parts, each part a whole number in as few bytes as it needs."""
    out = bytearray([int(way)])
    for number in numbers:
        Varint.put(int(number), out)
    return bytes(out)


def plain(number: int) -> bytes:
    """Intention: the number itself - the floor every other way is measured against."""
    return _put(PLAIN, int(number))


def pointer(place: int) -> bytes:
    """Intention: a number the book already holds, by where it is."""
    return _put(POINTER, int(place))


def added(a_place: int, b_place: int) -> bytes:
    """Intention: two numbers the book holds, added."""
    return _put(SUM, int(a_place), int(b_place))


def times(a_place: int, b_place: int, adjust: int) -> bytes:
    """Intention: two numbers the book holds, multiplied, with an adjustment after (which may be negative - it is
    folded, as the lane folds one)."""
    return _put(TIMES, int(a_place), int(b_place), Varint.fold(int(adjust)))


def raised(a_place: int, power: int, adjust: int) -> bytes:
    """Intention: a number the book holds, raised to a power, with an adjustment after."""
    return _put(POWER, int(a_place), int(power), Varint.fold(int(adjust)))


def by_digits(number: int) -> bytes:
    """Intention: the number's own bytes kept as the rules that make them - the warp's own function book over the
    number itself. Worth it only for a long number, which is what `least` works out."""
    from warp2.equation_book.keep import keep_bytes
    wide = (int(number).bit_length() + 7) // 8 or 1
    kept = keep_bytes(int(number).to_bytes(wide, "big"))
    out = bytearray([DIGITS])
    Varint.put(wide, out)
    Varint.put(len(kept), out)
    return bytes(out) + kept


def in_chunks(width: int, forms: list) -> bytes:
    """Intention: the number as pieces of `width` bytes each, lowest piece first, every piece its own form - the
    nest. The pieces are written one after another and read the same way, so no piece says how long it is."""
    out = bytearray([CHUNKS])
    Varint.put(int(width), out)
    Varint.put(len(forms), out)
    return bytes(out) + b"".join(bytes(form) for form in forms)


def read_from(raw, at: int, place_number) -> tuple:
    """Intention: (the number this form says, the place after it). `place_number(place)` gives the number the book
    holds at a place - which is how the nest is walked: a part is a place, and what is there is a form too."""
    raw = bytes(raw)
    return read_parts(raw, at + 1, raw[at], place_number)


def way_of(a_form) -> int:
    """Intention: which way a form is, from its first byte."""
    return bytes(a_form)[0]


def parts_of(a_form) -> bytes:
    """Intention: a form's parts without the byte that says which way it is - what the book keeps when it says the
    ways of all its entries together, in one signature, instead of a byte in each (Andrew, 2026-11-17 00:17: a
    signature is "written in the smallest notation possible, storing only the minimum for each decided choice")."""
    return bytes(a_form)[1:]


def joined(way: int, parts: bytes) -> bytes:
    """Intention: a form again from its way and its parts - how the book gives back a standalone form."""
    return bytes([int(way)]) + bytes(parts)


def read_parts(raw, at: int, way: int, place_number) -> tuple:
    """Intention: (the number, the place after the parts) for a form whose way is already known - so the book can
    keep the ways apart from the parts and still read every form from where the last one ended."""
    raw = bytes(raw)
    if way == PLAIN:
        return Varint.get(raw, at)
    if way == POINTER:
        place, at = Varint.get(raw, at)
        return int(place_number(int(place))), at
    if way == SUM:
        a, at = Varint.get(raw, at)
        b, at = Varint.get(raw, at)
        return int(place_number(int(a))) + int(place_number(int(b))), at
    if way == TIMES:
        a, at = Varint.get(raw, at)
        b, at = Varint.get(raw, at)
        adjust, at = Varint.get(raw, at)
        return int(place_number(int(a))) * int(place_number(int(b))) + Varint.unfold(int(adjust)), at
    if way == POWER:
        a, at = Varint.get(raw, at)
        power, at = Varint.get(raw, at)
        adjust, at = Varint.get(raw, at)
        return int(place_number(int(a))) ** int(power) + Varint.unfold(int(adjust)), at
    if way == DIGITS:
        from warp2.equation_book.keep import bytes_back
        wide, at = Varint.get(raw, at)
        how_long, at = Varint.get(raw, at)
        got = bytes_back(raw[at:at + int(how_long)])
        return int.from_bytes(got, "big"), at + int(how_long)
    if way == CHUNKS:
        width, at = Varint.get(raw, at)
        how_many, at = Varint.get(raw, at)
        number = 0
        for piece in range(int(how_many)):
            part, at = read_from(raw, at, place_number)
            number += int(part) << (8 * int(width) * piece)
        return number, at
    raise ValueError(f"a form says it is way {way}, which the book does not know")


def number_of(form, place_number) -> int:
    """Intention: the number a whole form says, with nothing left over - a form that is given alone must be whole."""
    number, at = read_from(form, 0, place_number)
    if at != len(bytes(form)):
        raise ValueError("a form had bytes left over; it was not written by this book")
    return int(number)
