# WARP3/warp2/pieces_book/mine_way.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/mine_way.py
#  Used by   : warp2/pieces_book/named.py; tests/.
#  Uses      : warp2/number_mine/settings.py (COUNT, named); warp2/pieces_book/cut.py (TOP).
#  Description:
#    THE NUMBER MINE'S BOX SAVES. A number the mine makes is kept as where the
#    mine makes it: which combination of settings, which starter (its three
#    one-digit boxes read as one number), which row, and which of the row's
#    three boxes. `made` makes the number again from those four by running the
#    mine's own rule - nothing is looked up, so a reader needs no list.
#    `where` is the writer's side: every number the mine's starters make while
#    their boxes still fit a field, each with its cheapest place, worked out
#    once a process by running the same rules (no file of the mine is read).
#    Only numbers that take more room than their place are held.
#  User intention (Andrew, 2026-11-18 02:18): the mine keeps every point it finds; when a
#    needed piece meets a mined point it becomes a special case in the book.
#    (16:03): "we are mapping out the space to the vault and probably gaining
#    very little." BUILD_LOG 1420b.
# ============================================================================
"""A number kept as the place the number mine makes it, and made again from that place."""
from __future__ import annotations

from warp2.number_mine import settings
from warp2.pieces_book.cut import TOP

# Intention: a starter is three boxes of one digit each (the mine's first seed size), read as one number.
TEN = 10
STARTERS = TEN ** 3  # fault: ok three boxes of one digit: every starter of the mine's first seed size
_table: dict = {}


def _starter(number: int) -> tuple:
    """Intention: a starter's three boxes from its number."""
    return number // (TEN * TEN), number // TEN % TEN, number % TEN


def _rows(setting: int, starter: int):
    """Intention: the rows a starter makes under a combination, starter first, while every box still fits a field
    and until a row comes back or all is nought (the mine's own crash points)."""
    _, rule, hold, _ = settings.named(setting)
    row, seen = _starter(starter), set()
    while row not in seen and max(abs(box) for box in row) < TOP and (not seen or any(row)):
        yield row
        seen.add(row)
        row = tuple(hold(v) for v in rule(*row, len(seen)))


def made(setting: int, starter: int, row: int, box: int) -> int:
    """Intention: the number at a place in the mine, made again by the rule."""
    for at, boxes in enumerate(_rows(setting, starter)):
        if at == row:
            return boxes[box]
    raise ValueError(f"the mine makes no row {row} for starter {starter} under combination {setting}")


def where(v: int):
    """Intention: the cheapest place the mine makes v, or None when it makes no such number worth naming by place."""
    if not _table:
        # Intention (2026-11-22, measured: building this took 11.7 s of a 62 s keep, 5.3 million size counts): a
        # place's size is counted once (the setting's and starter's part once for all their rows), and each number's
        # best size is kept beside it, not counted again at every place compared. The table is the same.
        best: dict = {}
        for setting in range(settings.COUNT):
            for starter in range(STARTERS):
                head = setting.bit_length() + starter.bit_length()
                for row, boxes in enumerate(_rows(setting, starter)):
                    near = head + row.bit_length()
                    for box, number in enumerate(boxes):
                        size = near + box.bit_length()
                        if number.bit_length() > size and size < best.get(number, TOP.bit_length()):
                            _table[number] = (setting, starter, row, box)
                            best[number] = size
    return _table.get(v)
