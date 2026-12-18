# WARP3/warp2/pieces_book/tests/test_the_reread_rests_by_its_reading_time.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/pieces_book/tests/test_the_reread_rests_by_its_reading_time.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/pieces_book/reread.py, warp2/pieces_book/reread_length.py, warp2/progress/shelf_reread.py,
#              warp2/pieces_book/shelf.py.
#  Description:
#    BUILD_LOG 3007 (Muse 3859, her own view, taken by Andrew's protocol): a
#    finished re-read's record carries its summed reading seconds apart from
#    its wall time; the rest before the next one and the card's "stale" line
#    are set from the reading time; the card shows both lengths side by side;
#    when reading was not timed for every answer the sum is not made up and
#    the wall basis is named. All fail on the old code (no read_seconds, no
#    reading_length module, rest and stale by wall only).
#  User intention (Andrew's protocol: keep everything, measure it, show it;
#    temperatures, not bars).
# ============================================================================
import json

from warp2.pieces_book.shelf import Shelf


def _home(tmp_path):
    """Intention: the shelves' home under a test state folder."""
    home = tmp_path / "store" / "pieces_book"
    home.mkdir(parents=True, exist_ok=True)
    return home


# Intention: checks that: the record carries the summed reading seconds.
def test_the_record_carries_the_summed_reading_seconds(tmp_path, monkeypatch):
    from warp2.pieces_book import reread, run
    shelf = _home(tmp_path) / "bytes" / "edition-0001"
    shelf.mkdir(parents=True)
    for name in ("a.bin", "b.bin"):
        Shelf(shelf).add(name, b"x", 1, [], b"", b"")
    monkeypatch.setattr(run, "give_back", lambda folder, name, say=print: b"")
    record = reread.reread_all(tmp_path, say=lambda *a, **k: None)
    answers = [json.loads(l) for l in (_home(tmp_path) / record["answers"]).read_text().splitlines()]
    assert record["read_seconds"] == round(sum(a["seconds"] for a in answers), 3)


# Intention: checks that: an untimed answer leaves the sum unmade.
def test_an_untimed_answer_leaves_the_sum_unmade():
    from warp2.pieces_book.reread_length import read_seconds_of
    assert read_seconds_of([{"seconds": 2.0}, {"why": ""}]) is None
    assert read_seconds_of([{"seconds": 2.0}, {"seconds": 1.5}]) == 3.5


# Intention: checks that: the rest is the reading time not the wall time.
def test_the_rest_is_the_reading_time_not_the_wall_time(tmp_path):
    from warp2.pieces_book import reread
    # Wall 10 h (stretched across passes), reading 1 h.
    (_home(tmp_path) / "reread.json").write_text(json.dumps({"checked": 3, "not_matching": 0, "began_at": 0.0,
                                                             "ended_at": 36000.0, "read_seconds": 3600.0}))
    now, why = reread.due(tmp_path, now=36000.0 + 3700.0)
    assert now is True and "by reading" in why
    assert reread.due(tmp_path, now=36000.0 + 1800.0)[0] is False


# Intention: checks that: a wall only rest says so.
def test_a_wall_only_rest_says_so(tmp_path):
    from warp2.pieces_book import reread
    (_home(tmp_path) / "reread.json").write_text(json.dumps({"checked": 3, "not_matching": 0, "began_at": 1000.0,
                                                             "ended_at": 4600.0}))
    assert "wall time (reading not measured)" in reread.due(tmp_path, now=5000.0)[1]


# Intention: checks that: the card shows both lengths and stale by reading.
def test_the_card_shows_both_lengths_and_stale_by_reading(tmp_path):
    from warp2.progress.shelf_reread import reread_words, shelf_reread
    (_home(tmp_path) / "reread.json").write_text(json.dumps({"checked": 3, "not_matching": 0, "when": "W",
                                                             "began_at": 0.0, "ended_at": 36000.0,
                                                             "read_seconds": 3600.0}))
    words = reread_words(shelf_reread(tmp_path, now=36000.0 + 3 * 3600.0))
    assert words == "stale: 3 checked, 0 not the same · W · ended 3.0 h ago, took 10.0 h wall, 1.0 h reading"
