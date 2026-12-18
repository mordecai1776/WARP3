# WARP3/warp2/pieces_book/tests/test_the_reread_names_why_and_a_book_error_pulls_it_forward.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/tests/test_the_reread_names_why_and_a_book_error_pulls_it_forward.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/pieces_book/reread.py, warp2/progress/shelf_reread.py, warp2/pieces_book/shelf.py.
#  Description:
#    BUILD_LOG 3006 (Muse 3857, by Andrew's protocol): a pieces-book turn that
#    ended in error after the last clean re-read pulls the next one forward,
#    once; the record names why each re-read was begun; the card says "stale"
#    when the time since the last re-read is more than twice its own length,
#    with the numbers beside the word. All fail on the old code.
#    BUILD_LOG 3007: the card words for a record with no reading time now say
#    so ("reading not measured", "stale (by wall time)"); see
#    test_the_reread_rests_by_its_reading_time.py.
#  User intention (Andrew's protocol: keep everything, measure it, show it;
#    temperatures, not bars).
# ============================================================================
import json
from datetime import datetime, timezone

from warp2.pieces_book.shelf import Shelf


def _iso(t):
    """Intention: a journal time as the warp writes it."""
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


def _record(tmp_path, **more):
    """Intention: a clean finished re-read record, 1000..4600 by the wall clock."""
    home = tmp_path / "store" / "pieces_book"
    home.mkdir(parents=True, exist_ok=True)
    (home / "reread.json").write_text(json.dumps(dict({"checked": 3, "not_matching": 0, "when": "W",
                                                       "began_at": 1000.0, "ended_at": 4600.0}, **more)))
    return home


def _journal(tmp_path, *entries):
    """Intention: a journal of (time, verb, error) entries, oldest first."""
    j = tmp_path / "journals"
    j.mkdir(parents=True, exist_ok=True)
    (j / "continuous.jsonl").write_text("".join(json.dumps({"at": _iso(t), "verb": v, "error": e}) + "\n"
                                                for t, v, e in entries))


# Intention: checks that: a book error after the last reread pulls it forward.
def test_a_book_error_after_the_last_reread_pulls_it_forward(tmp_path):
    from warp2.pieces_book import reread
    _record(tmp_path)
    _journal(tmp_path, (900.0, "keep_in_the_pieces_book", "old error"), (4700.0, "learn_math", ""),
             (4800.0, "keep_in_the_pieces_book", "ValueError('cannot reshape')"), (4900.0, "learn_code", ""))
    now, why = reread.due(tmp_path, now=5000.0)
    assert now is True and "pieces book" in why and "reshape" in why


# Intention: checks that: a book error before the last reread does not.
def test_a_book_error_before_the_last_reread_does_not(tmp_path):
    from warp2.pieces_book import reread
    _record(tmp_path)
    _journal(tmp_path, (900.0, "keep_in_the_pieces_book", "old error"), (4800.0, "keep_in_the_pieces_book", ""))
    assert reread.due(tmp_path, now=5000.0)[0] is False


# Intention: checks that: the record names why it was begun.
def test_the_record_names_why_it_was_begun(tmp_path, monkeypatch):
    from warp2.pieces_book import reread, run
    shelf = tmp_path / "store" / "pieces_book" / "bytes" / "edition-0001"
    shelf.mkdir(parents=True)
    Shelf(shelf).add("a.bin", b"x", 1, [], b"", b"")
    monkeypatch.setattr(run, "give_back", lambda folder, name, say=print: b"")
    from warp2.work.side.shelf_reread import reread_turn
    said = reread_turn(tmp_path)
    record = json.loads((tmp_path / "store" / "pieces_book" / "reread.json").read_text())
    assert said["did"] == "re-read finished" and record["began_because"] == "no re-read finished yet"
    assert not (tmp_path / "store" / "pieces_book" / "reread.why.json").exists()
    assert (tmp_path / "store" / "pieces_book" / record["answers"].replace(".jsonl", ".why.json")).is_file()


# Intention: checks that: the card says stale with its numbers.
def test_the_card_says_stale_with_its_numbers(tmp_path):
    from warp2.progress.shelf_reread import reread_words, shelf_reread
    _record(tmp_path)
    fresh = reread_words(shelf_reread(tmp_path, now=4600.0 + 3600.0))
    assert fresh == "3 checked, 0 not the same · W · ended 1.0 h ago, took 1.0 h wall, reading not measured"
    stale = reread_words(shelf_reread(tmp_path, now=4600.0 + 3 * 3600.0))
    assert stale == "stale (by wall time): 3 checked, 0 not the same · W · ended 3.0 h ago, took 1.0 h wall, reading not measured"
