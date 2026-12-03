# WARP3/warp2/pieces_book/cuts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/cuts.py
#  Used by   : warp2/pieces_book/{run,turn,choose,by_cut}.py; tests/.
#  Uses      : warp2/pieces_book/{cut,cut_wide,cut_digits,cut_words,named}.py; warp2/record/kept_file.py (read_kept, write_kept); (stdlib) functools, pathlib.
#  Description:
#    THE CUTS THE BOOK KNOWS, BY NAME, and which cut a shelf is kept by. A cut
#    turns a file's bytes into number fields and back, exactly. All the files of
#    one shelf are kept by one cut (they share one book of ways, and a way over
#    one cut's fields says nothing of another's). The cut's name is kept in the
#    shelf's folder (cut.json); a shelf from before this file has none and is
#    the varint cut. A new cut is one more line in CUTS. BUILD_LOG 1320a: the
#    words cut; and cut.json also says whether the shelf's files are each kept
#    ALONE (read back without the files before them) - a shelf from before has
#    no such word and is a chain. 1420b: and which named ways its book was
#    begun with (a shelf from before has the first five).
#  User intention (Andrew, 2026-11-18 17:45): "we need to make sure it also covers itself
#    and the kg it needs to work on all parts of the warp." BUILD_LOG 1800c.
# ============================================================================
"""The cuts by name, and the cut a shelf is kept by."""
from __future__ import annotations

from functools import partial
from pathlib import Path

from warp2.pieces_book.cut import bytes_of, fields_of
from warp2.pieces_book.cut_digits import bytes_digits, fields_digits
from warp2.pieces_book.cut_wide import bytes_wide, fields_wide
from warp2.pieces_book.cut_words import bytes_words, fields_words
from warp2.pieces_book.named import ORDER
from warp2.record.kept_file import read_kept, write_kept

FIRST, CUT_FILE = "varint", "cut.json"
# Intention: each cut's name with its way in and its way back. The set widths are the widths machines write numbers in.
CUTS = {FIRST: (fields_of, bytes_of), "words": (fields_words, bytes_words), "digits": (fields_digits, bytes_digits)}
for _width in (8, 4, 2, 1):  # fault: ok the widths machines write whole numbers in; one is the file byte by byte
    CUTS["bytes" if _width == 1 else f"wide{_width}"] = (partial(fields_wide, width=_width), partial(bytes_wide, width=_width))


def fields_by(name: str, raw: bytes):
    """Intention: a file's fields by the named cut, or None when that cut does not fit it."""
    return CUTS[name][0](raw)


def bytes_by(name: str, fields) -> bytes:
    """Intention: the very bytes the fields stand for, by the named cut."""
    return CUTS[name][1](fields)


def cut_of(shelf_folder) -> str:
    """Intention: the cut a shelf is kept by (the first cut, for a shelf from before cuts had names)."""
    return str(read_kept(Path(shelf_folder) / CUT_FILE, {"cut": FIRST})["cut"])


def alone_of(shelf_folder) -> bool:
    """Intention (1320a): whether each file of this shelf is kept alone - read back without the files before it."""
    return bool(read_kept(Path(shelf_folder) / CUT_FILE, {}).get("alone", False))


def named_of(shelf_folder) -> tuple:
    """Intention (1420b): the named ways this shelf's book was begun with, in the order they are asked."""
    return tuple(read_kept(Path(shelf_folder) / CUT_FILE, {}).get("named", ORDER))


def set_cut(shelf_folder, name: str, alone: bool = False, named: tuple = ORDER) -> None:
    """Intention: a shelf's cut, whether its files are kept alone, and its named ways written down when its first
    file is kept; a shelf never changes any of them."""
    if (Path(shelf_folder) / CUT_FILE).is_file():
        if (cut_of(shelf_folder), alone_of(shelf_folder)) != (name, alone):
            raise ValueError(f"{shelf_folder} is kept by the {cut_of(shelf_folder)} cut, not {name} (alone: {alone})")
        return
    write_kept(Path(shelf_folder) / CUT_FILE, {"cut": name, "alone": alone, "named": list(named)})
