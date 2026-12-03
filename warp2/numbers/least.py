# WARP3/warp2/numbers/least.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/numbers/least.py
#  Used by   : warp2/numbers/book.py (Book.keep); warp2/numbers/tests/.
#  Uses      : warp2/numbers/form.py (the ways a number may be written and
#              what each costs); (stdlib) time.
#  Description:
#    THE LEAST IT TAKES TO GENERATE A NUMBER. Every way the warp has of saying
#    a number is written out for this number, priced in the bytes it would
#    take, READ BACK TO CHECK IT IS THE VERY SAME NUMBER, and the smallest is
#    the one kept. The number written plainly is always one of them, so the
#    book can never make a number cost more than itself.
#    IT IS A SEARCH, NOT A FORMULA, AND IT IS BOUNDED BY TIME, NOT BY A COUNT.
#    The book is walked from its largest number downwards, because a large
#    part leaves a small one to say, and the walk stops when the seconds it
#    was given are spent. So a cheap caller gets the cheap ways and a mine
#    that has an hour gets the deep ones, from the same code, with no number
#    set anywhere.
#    WHAT IT TRIES
#      * the number itself (the floor)
#      * a pointer, when the book already holds it
#      * a + b, a * b + c, a ** b + c over the numbers the book holds
#      * the number's own bytes kept by the function book
#      * the number cut into pieces, each piece's own least form (the nest) -
#        the widths walked by doubling, so the walk is a gradient and not a
#        chosen size
#  User intention (Andrew, 2026-11-29 18:36): "we also need to save the least
#    to generate a number and we need to store that in a nested form that is
#    compressed in its own compression." 2026-11-17 00:53: a form that gives
#    back more than is put in, saved to the number in the book. 2026-11-16
#    16:29: "what is wasted in making a number and how long it takes do not
#    matter at all." BUILD_LOG 2437.
# ============================================================================
"""The least known way to write one number down, searched for as long as it is given."""
from __future__ import annotations

import time

from warp2.numbers import form


def _reads_back(book, candidate: bytes, number: int) -> bool:
    """Intention: a form is only ever kept when it gives back the very number it was made for - a smaller form
    that says something else is not a smaller form, it is a wrong one."""
    try:
        return form.number_of(candidate, book.number_at) == int(number)
    except Exception:  # fault: ok - a form that cannot even be read is not a candidate
        return False


def _best(book, number: int, candidates) -> bytes:
    """Intention: the smallest of these forms that reads back to this number. The plain form is put in by the
    caller, so there is always one."""
    best = None
    for candidate in candidates:
        if candidate is None:
            continue
        if best is not None and len(candidate) >= len(best):
            continue
        if _reads_back(book, candidate, number):
            best = candidate
    return best


def _from_the_book(book, number: int, ends: float, clock) -> list:
    """Intention: the ways this number can be made out of numbers the book already holds - a sum, a product with
    an adjustment, a power with an adjustment. The book is walked from its largest number down, and the walk ends
    when the seconds are spent, so the search is a gradient over the time it was given."""
    out = []
    for place in book.by_size():
        if clock() >= ends:
            break
        a = book.number_at(place)
        if a <= 0 or a >= number:
            continue
        # Intention: the other half of a sum, if the book holds it - a met number pays for the one that needs it.
        other = book.place_of(number - a)
        if other is not None:
            out.append(form.added(place, other))
        # Intention: a product with what is left over said after it. The leftover is what the product cannot
        # reach, so it is as small as the factor is good.
        share = book.place_of(number // a)
        if share is not None:
            out.append(form.times(place, share, number - a * (number // a)))
        # Intention: a power with an adjustment - the strongest way there is when it fits, because a few bytes
        # say an enormous number. Walked up while it is still under the number, so nothing is set.
        if a >= 2:
            power, raised = 2, a * a
            while raised <= number:
                out.append(form.raised(place, power, number - raised))
                power, raised = power + 1, raised * a
    return out


def _in_pieces(book, number: int, ends: float, clock) -> list:
    """Intention: the number cut into pieces of the same width, each piece written its own least way - the nest.
    The widths are walked by doubling from one byte, so a long number is tried in few big pieces and in many
    small ones without any width being chosen in the code."""
    wide = (int(number).bit_length() + 7) // 8
    out, width = [], 1
    while width * 2 <= wide and clock() < ends:
        mask = (1 << (8 * width)) - 1
        pieces, left = [], int(number)
        while left:
            pieces.append(left & mask)
            left >>= 8 * width
        # Intention: a piece is written its least way too, which is what makes this a nest rather than a cut -
        # a piece may be a pointer into the book, a sum, or pieces again. Each piece gets its share of what is
        # left of the seconds, so one piece can never eat the whole search.
        share = max(0.0, (ends - clock()) / max(1, len(pieces)))
        forms = [least(book, piece, seconds=share, clock=clock, nested=True) for piece in pieces]
        out.append(form.in_chunks(width, forms))
        width *= 2
    return out


def least(book, number: int, seconds: float = 0.0, clock=time.monotonic, nested: bool = False) -> bytes:
    """Intention: the least form known for this number, from everything the warp can try in the seconds given.
    `nested` marks a search for a piece of another number: it leaves out the pieces way, so a nest cannot grow
    through itself for ever - every other way is tried the same."""
    number = int(number)
    ends = clock() + max(0.0, float(seconds))
    ways = [form.plain(number)]
    place = book.place_of(number)
    if place is not None:
        ways.append(form.pointer(place))
    ways += _from_the_book(book, number, ends, clock)
    # Intention: the function book over the number's own bytes is worth the work only when there are bytes enough
    # to hold a shape; under that it cannot beat the number itself, and it is the slowest way here.
    if number.bit_length() > 8 * len(form.plain(number)) and clock() < ends:
        try:
            ways.append(form.by_digits(number))
        except Exception:  # fault: ok - the function book found nothing it could keep; the other ways stand
            pass
    if not nested:
        ways += _in_pieces(book, number, ends, clock)
    return _best(book, number, ways)
