# WARP3/warp2/corpus/kinds/tests/test_attempts_are_kept_small_and_read_back.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/kinds/tests/test_attempts_are_kept_small_and_read_back.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/corpus/kinds/{attempts,keep}.py; (stdlib) json, os.
#  Description:
#    Every way tried on a file is written to the attempts book and read back the same; a name is written once; the
#    book is far smaller than the same attempts as lines of JSON; a book cut off mid-record reads up to its last whole
#    one; the analysis counts, per kind and way, tries, the smallest of each file, forms smaller than the file, how
#    much of the file they kept, deaths and forms that did not come back; and a real keeping turn writes its ways.
#  User intention (Andrew, 2026-12-07 22:30): "We need to make system to analyze these attempts and put that data in a
#    thing that takes up less space."
# ============================================================================
from __future__ import annotations

import json
import os

from warp2.corpus.kinds.attempts import BOOK, DIED, FORM, NO_FORM, NOT_BACK, Analysis, AttemptBook, Names, Rows
from warp2.corpus.kinds.doing import NOTED_FROM
from warp2.corpus.kinds.keep import KindsTurn, kinds_home


def _some(book):
    """Intention: two .png files and one .bin, with forms, no form, a form that did not come back, and a death."""
    book.file(".png", 1000)
    book.way(3, FORM, 600, 0.5)
    book.way(5, FORM, 400, 1.5)
    book.way(7, NO_FORM, 0, 0.1)
    book.file(".png", 2000)
    book.way(3, FORM, 900, 1.0)
    book.way(5, NOT_BACK, 500, 2.0)
    book.died(".bin", 5_000_000, 14)


def test_the_book_reads_back_and_names_are_written_once(tmp_path):
    """Intention: the records come back in order; each kind's name is in the book once."""
    book = AttemptBook(tmp_path)
    _some(book)
    book.close()
    assert Names.of(tmp_path / BOOK) == [".png", ".bin"]
    again = AttemptBook(tmp_path)
    again.file(".png", 10)
    again.close()
    assert Names.of(tmp_path / BOOK) == [".png", ".bin"]
    files = Analysis(Rows.of(tmp_path / BOOK)).files
    assert [f["size"] for f in files] == [1000, 2000, 5_000_000, 10]
    assert [w["out"] for w in files[0]["ways"]] == [600, 400, 0]


def test_the_analysis_counts_what_happened(tmp_path):
    """Intention: way 5 is best once and came back wrong once; way 3 best once; way 14 died; kept share is the
    median of the forms smaller than the file."""
    book = AttemptBook(tmp_path)
    _some(book)
    book.close()
    table = Analysis(Rows.of(tmp_path / BOOK)).table()
    png = table[".png"]
    assert png[5]["best"] == 1 and png[5]["not_back"] == 1 and png[5]["smaller"] == 1
    assert png[3]["best"] == 1 and png[3]["smaller"] == 2 and png[3]["kept_over_file"] == 0.525
    assert png[7]["smaller"] == 0 and png[7]["kept_over_file"] is None
    assert table[".bin"][14]["died"] == 1


def test_the_book_is_far_smaller_than_json_lines(tmp_path):
    """Intention: a thousand attempts in the book take under a fifth of the same as lines of JSON."""
    book, lines = AttemptBook(tmp_path), []
    for n in range(250):  # fault: ok - a thousand attempts (250 files of 4 records) to weigh the book against
        book.file(".weights", 3_000_000 + n)
        lines.append(json.dumps({"kind": ".weights", "bytes": 3_000_000 + n, "minute": 29_000_000}))
        for way in (3, 5, 11):
            book.way(way, FORM, 1_500_000 + way, 2.345)
            lines.append(json.dumps({"way": way, "outcome": "form", "bytes_out": 1_500_000 + way, "seconds": 2.345}))
    book.close()
    assert (tmp_path / BOOK).stat().st_size * 5 < len("\n".join(lines).encode("utf-8"))


def test_a_book_cut_off_reads_to_its_last_whole_record(tmp_path):
    """Intention: a write cut off mid-record loses that record only."""
    book = AttemptBook(tmp_path)
    _some(book)
    book.close()
    data = (tmp_path / BOOK).read_bytes()
    (tmp_path / BOOK).write_bytes(data[:-1])
    files = Analysis(Rows.of(tmp_path / BOOK)).files
    assert len(files) == 3 and files[-1]["ways"] == []


def test_a_keeping_turn_writes_every_way_it_ran(tmp_path):
    """Intention: a turn whose ways give no form writes the file and each way as "no form"."""
    state = tmp_path / "state"
    turn = KindsTurn(state, say=lambda _line: None)

    class Nothing:
        """Intention: a way that keeps nothing."""
        def keep(self, raw, hints):
            """Intention: no form."""
            return None

    turn.keeping = {number: Nothing() for number in turn.keeping}
    path = tmp_path / "big.weights"
    path.write_bytes(os.urandom(NOTED_FROM + 10))
    old = path.stat().st_mtime_ns - 10 ** 12
    os.utime(path, ns=(old, old))
    turn.keep([("state", path.name, path, path.stat().st_mtime_ns, path.stat().st_size)])
    turn.close()
    files = Analysis(Rows.of(kinds_home(state) / BOOK)).files
    assert len(files) == 1 and files[0]["size"] == NOTED_FROM + 10
    assert {w["way"] for w in files[0]["ways"]} == set(turn.keeping)
    assert all(w["outcome"] == NO_FORM for w in files[0]["ways"])
