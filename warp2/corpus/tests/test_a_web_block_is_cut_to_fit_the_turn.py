# WARP3/warp2/corpus/tests/test_a_web_block_is_cut_to_fit_the_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/tests/test_a_web_block_is_cut_to_fit_the_turn.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/corpus/convert/webs.py; warp2/corpus/columns.py; the
#              helpers of test_the_connection_web_is_kept_in_corpus_form.py.
#  Description:
#    BUILD_LOG 2441. A block of the connection-web picture is sized from the
#    time left in the turn, not only from free memory: no block starts that
#    would run past the turn's end (once a row's time is measured), a block
#    that would not fit is made smaller, and when not even the smallest
#    useful block fits the picture stops and goes on next turn. The picture
#    made this way still gives the database back row for row.
#  User intention (Andrew, 2026-11-14 11:16): "lets make sure the connection
#    web that should be over it is dehydrated like it is and that it will be
#    there and working when we get the new kg into the warp." Muse 2738:
#    "Size the next block from the time left in the turn".
# ============================================================================
"""Intention: no block of a web picture is lost to the turn's end, and the picture still comes out whole."""
from warp2.corpus.columns import Columns
from warp2.corpus.convert import webs
from warp2.corpus.tests.test_the_connection_web_is_kept_in_corpus_form import _all_of, _fill
from warp2.webs.home import folder


def test_no_block_runs_past_the_turns_end_and_the_picture_comes_out_whole(tmp_path, monkeypatch):
    """Intention: each row costs a tenth of a second; every block lands before its turn's end, cut smaller to fit."""
    monkeypatch.setattr(webs, "free_bytes", lambda: 2 * 60 * webs._bytes_a_row([(1, 2, 0.5)], 3))
    monkeypatch.setattr(webs, "FEWEST_ROWS", 5)
    whole_state = tmp_path / "whole"
    _fill(whole_state)
    whole = webs.keep_webs(whole_state, say=lambda _line: None)
    state = tmp_path / "state"
    _fill(state)
    clock = {"at": 0.0, "until": 0.0}
    monkeypatch.setattr(webs.time, "monotonic", lambda: clock["at"])
    monkeypatch.setattr(webs, "_seconds", lambda: clock["at"])
    real, overran, sizes = webs.atomic_write_bytes, [], []

    def write_taking_time(path, raw):
        """Intention: a block takes a tenth of a second a row; one that ends past the turn's end is noted."""
        rows = Columns(raw).head.get("rows", 0)   # Intention: the word table has no rows of its own
        if rows:
            sizes.append(rows)
        clock["at"] += 0.1 * rows
        if clock["at"] > clock["until"] + 1e-9:
            overran.append((path.name, rows))
        real(path, raw)

    monkeypatch.setattr(webs, "atomic_write_bytes", write_taking_time)
    runs, said = 0, {"did": "stopped part way"}
    while said.get("did") == "stopped part way":
        clock["until"] = clock["at"] + 8.0
        said = webs.keep_webs(state, say=lambda _line: None, until=clock["until"])
        runs += 1
        assert runs < 200
    assert overran == []
    assert runs > 1
    assert any(0 < size < 53 for size in sizes[:-1]) or len(sizes) > sum(len(e["blocks"]) for e in whole["tables"].values())
    assert said["rows"] == whole["rows"] and said["words"] == whole["words"]
    back = webs.give_back(state, tmp_path / "back.sqlite3", say=lambda _line: None)
    assert _all_of(back) == _all_of(folder(state) / "webs.sqlite3")


def test_the_rows_that_fit_the_time_left(monkeypatch):
    """Intention: no turn or no measure - memory alone; past the end or too few rows - none; unmeasured table - the
    slowest rate so far."""
    monkeypatch.setattr(webs.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(webs, "FEWEST_ROWS", 10)
    assert webs._rows_that_fit(None, {"row_seconds": {"a": 1.0}}, "a") is None
    assert webs._rows_that_fit(200.0, {}, "a") is None
    assert webs._rows_that_fit(100.0, {"row_seconds": {"a": 0.01}}, "a") == 0
    assert webs._rows_that_fit(115.0, {"row_seconds": {"a": 1.0}}, "a") == 10
    assert webs._rows_that_fit(114.0, {"row_seconds": {"a": 1.0}}, "a") == 0
    assert webs._rows_that_fit(250.0, {"row_seconds": {"a": 0.1, "b": 1.0}}, "c") == 100
