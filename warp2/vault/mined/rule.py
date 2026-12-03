# WARP3/warp2/vault/mined/rule.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/vault/mined/rule.py
#  Used by   : warp2/vault/mined/{dig,frontier,points}.py; warp2/pieces_book/{vault_way,named}.py; tests/.
#  Uses      : warp2/vault/mined/{permutations,reads}.py; warp2/pieces_book/cut.py (TOP).
#  Description:
#    A PLACE IN THE MINE AND THE NUMBER IT MAKES. A place is five whole
#    numbers: the combination of settings, how many digits each starter box
#    has, the starter (its three boxes read as one number), the row and which
#    of the row's three boxes. `rows` runs a starter by the mine's own rule
#    while every box still fits a field and until a row comes back or all is
#    nought (the mine's crash points); `made` gives the number at a place.
#    Nothing is looked up, so reading a kept file needs no store. A starter
#    whose boxes all fit a smaller seed size was run at that size and is not
#    a starter of this one (`done_smaller`). 0445x - the combination of
#    settings is any permutation of the rule (permutations.py); the mine's
#    first combinations keep their numbers. 0600z - the last part of a
#    place is which read gives the number (reads.py: the three boxes first,
#    then every other way of reading a row and the row after it); `paying`
#    gives every number of a run that takes more room than its place, and is
#    the one way both the dig and a part made again find them.
#  User intention (Andrew, 2026-11-17 19:05): "it should be saving starters it is finding with the
#    number it makes ... That is the main reason for its existence."
#    (06:03): "use anything from 0 to the max on the initial numbers and go
#    through all combinations of starter numbers". BUILD_LOG 0345v.
# ============================================================================
"""A place in the mine (settings, seed digits, starter, row, box) and the number the mine's rule makes there."""
from __future__ import annotations

from warp2.pieces_book.cut import TOP
from warp2.vault.mined import permutations, reads

TEN = 10
BOXES = 3  # fault: ok the mine grows three columns of boxes


def boxes(digits: int, starter: int) -> tuple:
    """Intention: a starter's three boxes, each of `digits` digits, from its number."""
    side = TEN ** digits
    return starter // (side * side), starter // side % side, starter % side


def starters(digits: int) -> int:
    """Intention: how many starters there are of this seed size."""
    return TEN ** (BOXES * digits)


def done_smaller(digits: int, starter: int) -> bool:
    """Intention: whether every box of this starter fits a smaller seed size - it was run there, not again here."""
    return digits > 1 and max(boxes(digits, starter)) < TEN ** (digits - 1)


def rows(setting: int, digits: int, starter: int):
    """Intention: the rows a starter makes under a combination, starter first, while every box still fits a field
    and until a row comes back or all is nought."""
    _, rule, hold, _ = permutations.named(setting)
    row, seen = boxes(digits, starter), set()
    while row not in seen and max(abs(box) for box in row) < TOP and (not seen or any(row)):
        yield row
        seen.add(row)
        row = tuple(hold(v) for v in rule(*row, len(seen)))


def pairs(setting: int, digits: int, starter: int):
    """Intention: each row a starter makes with the row after it (None after the last)."""
    before = None
    for row in rows(setting, digits, starter):
        if before is not None:
            yield before, row
        before = row
    if before is not None:
        yield before, None


def made(setting: int, digits: int, starter: int, row: int, read: int) -> int:
    """Intention: the number at a place in the mine, made again by the rule."""
    for at, (this, after) in enumerate(pairs(setting, digits, starter)):
        if at == row:
            number = reads.of(read, this, after)
            if number is None:
                break
            return number
    raise ValueError(f"the mine makes no number at row {row}, read {read}, for starter {starter} of {digits} digits "
                     f"under combination {setting}")


def paying(setting: int, digits: int, starter: int, rows_kept: tuple = (0, None), bits: float = float("inf")):
    """Intention: (number, place) for every number this starter makes, by any read, that fits a field and takes
    more room than its place - from the rows `rows_kept` (first, one past the last; None is no last), while all
    the run has made is within `bits`."""
    made_bits = 0
    for row, (this, after) in enumerate(pairs(setting, digits, starter)):
        made_bits += sum(abs(number).bit_length() for number in this)
        if (rows_kept[1] is not None and row >= rows_kept[1]) or made_bits > bits:
            return
        if row < rows_kept[0]:
            continue
        for read in range(reads.COUNT):
            number = reads.of(read, this, after)
            if number is not None and 0 < number < TOP:
                place = (setting, digits, starter, row, read)
                if number.bit_length() > size(place):
                    yield number, place


def size(place: tuple) -> int:
    """Intention: the room a place takes, by the size of its parts."""
    return sum(int(part).bit_length() for part in place)
