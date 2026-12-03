# WARP3/warp2/pieces_book/tests/test_the_compiled_walk_keeps_the_same_bytes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/tests/test_the_compiled_walk_keeps_the_same_bytes.py
#  Used by   : pytest.
#  Uses      : warp2/pieces_book/compiled/door.py (ready, walk_fast, read_fast); warp2/pieces_book/{choose,cuts,
#              miner,named,kept,state,one_file}.py; numpy; pytest.
#  Description:
#    Proves the compiled walk is the Python walk, bit for bit:
#      - for files of numbers, of words and of the warp's own code, the two
#        kept streams it writes are the very bytes the Python walk writes,
#        with the same counts (which way kept how many fields, ways tried,
#        each way's right and tried);
#      - reading them back gives every field, and the Python walk reads the
#        compiled walk's streams the same (the forms are one form);
#      - a file held through one_file.keep_one comes back the same.
#    The fields include ones kept by named ways, by the number mine (the
#    reading side makes those in Python) and enough settings that the count
#    tables grow while a part is walked.
#  User intention (Andrew, 2026-11-20 "do it all" - the pieces book compiled,
#    bit for bit; 2026-11-22 "Keep going").
# ============================================================================
from __future__ import annotations

from pathlib import Path

import pytest

from warp2.pieces_book.compiled.door import read_fast, ready, walk_fast

pytestmark = pytest.mark.skipif(not ready(), reason="numba is not here; the Python walk runs")
QUIET = (lambda *said, **how: None)


def _numbers() -> bytes:
    """Intention: lines of numbers with steps, repeats, round numbers and powers - most kinds of way and named way."""
    lines = [f"row {i} step {i * 7} sq {i * i} round {i % 9 * 1000} cube {(i % 13) ** 3} seen {i % 17}"
             for i in range(1, 900)]
    return "\n".join(lines).encode("utf-8")


def _words() -> bytes:
    """Intention: the warp's own code - words, marks and spacing, as the warp keeps its files."""
    here = Path(__file__).resolve().parents[1]
    return b"".join(p.read_bytes() for p in sorted(here.glob("*.py")))[:60000]


def _fields_and_ways(raw: bytes):
    """Intention: a file's fields by its best cut, and the ways mined from them - as one_file.keep_one does."""
    from warp2.pieces_book.choose import best_cut
    from warp2.pieces_book.cuts import fields_by
    from warp2.pieces_book.miner import mine
    cut, _ = best_cut(raw, 2, QUIET)
    f = fields_by(cut, raw)
    ways, _ = mine(f, [], QUIET, 2)
    return f, ways


@pytest.mark.parametrize("make", [_numbers, _words])
def test_the_compiled_walk_writes_and_reads_what_the_python_walk_does(make):
    from warp2.pieces_book.kept import read_file, walk_file
    from warp2.pieces_book.named import ORDER_NOW
    from warp2.pieces_book.state import State
    f, ways = _fields_and_ways(make())
    st = State(ORDER_NOW)
    st.add_ways(ways)
    slow = walk_file(f, f, 0, st)
    fast = walk_fast(f, f, 0, ways, ORDER_NOW)
    assert fast["coded"] == slow["coded"] and fast["tails"] == slow["tails"]
    for key in ("credit", "by_way", "tried", "first_right", "none"):
        assert fast[key] == slow[key], key
    assert fast["ways_right"].tolist() == [list(row) for row in st.glob]
    n = int(f.size)
    assert read_fast(n, fast["coded"], fast["tails"], ways, ORDER_NOW) == f.tolist()
    assert read_file(n, fast["coded"], fast["tails"], list(ways), [], [], {}, State(ORDER_NOW)) == f.tolist()
    print(f"\n  [OK] {make.__name__}: {n} fields, {len(ways)} ways - the same bytes and the same fields back")


def test_a_file_held_whole_comes_back_the_same():
    from warp2.pieces_book.one_file import back_one, keep_one
    raw = _numbers() + _words()[:20000]
    kept = keep_one(raw, 4)
    assert back_one(kept) == raw
    print(f"\n  [OK] {len(raw)} bytes kept in {len(kept)} and given back the same")
