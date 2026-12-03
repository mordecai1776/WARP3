# WARP3/warp2/corpus/tests/test_a_web_picture_cut_part_way_goes_on_from_where_it_stopped.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/tests/test_a_web_picture_cut_part_way_goes_on_from_where_it_stopped.py
#  Used by   : pytest; WARP3/CHECK_FIXES.bat.
#  Uses      : warp2/corpus/convert/{webs,rest}.py; warp2/webs/home.py (db,
#              folder); the helpers of
#              test_the_connection_web_is_kept_in_corpus_form.py; (stdlib) time.
#  Description:
#    BUILD_LOG 2440. A picture of the connection web stops between blocks at
#    the turn's end and goes on from that block in a later run - and the
#    whole picture still gives the database back row for row, with the same
#    blocks and words as a picture made in one go. A picture cut with no
#    chance to stop (a kill) goes on from its last landed block. It goes on
#    only from the same working copy it began on; any other starts anew. A
#    new picture waits for the time its first stretch takes, not the whole.
#  User intention (Andrew, 2026-11-14 11:16): "lets make sure the connection
#    web that should be over it is dehydrated like it is and that it will be
#    there and working when we get the new kg into the warp." Muse 2735
#    (on rest.py's "a picture never runs past the turn"): make it resumable.
# ============================================================================
"""Intention: a web picture cut part way loses no work and comes out the same as one made in one go."""
import os
import time

from warp2.corpus.convert import rest, webs
from warp2.corpus.tests.test_the_connection_web_is_kept_in_corpus_form import _all_of, _fill
from warp2.webs.home import folder


def _small_blocks(monkeypatch) -> None:
    """Intention: blocks small enough that member_n takes several."""
    monkeypatch.setattr(webs, "free_bytes", lambda: 2 * 60 * webs._bytes_a_row([(1, 2, 0.5)], 3))


def test_a_picture_stopped_at_the_turns_end_goes_on_and_comes_out_the_same(tmp_path, monkeypatch):
    """Intention: stopped after every block, it still ends whole - the same tables, blocks and words as in one go."""
    _small_blocks(monkeypatch)
    whole_state = tmp_path / "whole"
    _fill(whole_state)
    whole = webs.keep_webs(whole_state, say=lambda _line: None)
    state = tmp_path / "state"
    _fill(state)
    landed = []
    clock = {"at": 0.0}
    monkeypatch.setattr(webs.time, "monotonic", lambda: clock["at"])
    real = webs.atomic_write_bytes

    def write_and_end_the_turn(path, raw):
        """Intention: each block that lands ends the turn."""
        real(path, raw)
        landed.append(path.name)
        clock["at"] = 100.0

    monkeypatch.setattr(webs, "atomic_write_bytes", write_and_end_the_turn)
    runs, said = 0, {"did": "stopped part way"}
    while said.get("did") == "stopped part way":
        clock["at"] = 0.0
        said = webs.keep_webs(state, say=lambda _line: None, until=50.0)
        runs += 1
        assert runs < 200
    assert runs > 3
    assert said["rows"] == whole["rows"] and said["words"] == whole["words"]
    assert {t: e["blocks"] for t, e in said["tables"].items()} == {t: e["blocks"] for t, e in whole["tables"].items()}
    assert len(said["tables"]["member_n"]["blocks"]) >= 3
    back = webs.give_back(state, tmp_path / "back.sqlite3", say=lambda _line: None)
    assert _all_of(back) == _all_of(folder(state) / "webs.sqlite3")
    now = state / "corpus" / "webs" / "now"
    assert not (now / webs.PROGRESS).exists() and not (now / webs.WORDS_SO_FAR).exists()
    assert webs.under_way(state) == (None, {})


def test_a_picture_killed_part_way_goes_on_from_its_last_landed_block(tmp_path, monkeypatch):
    """Intention: a cut with no chance to stop - the next run goes on from the progress line, a torn words line too."""
    _small_blocks(monkeypatch)
    state = tmp_path / "state"
    _fill(state)
    real, count = webs.atomic_write_bytes, {"n": 0}

    def killed_on_the_third_block(path, raw):
        """Intention: the run dies as its third block is written (a kill leaves the copy and no clean-up)."""
        count["n"] += 1
        if count["n"] == 3:
            raise SystemExit("killed")
        real(path, raw)

    monkeypatch.setattr(webs, "atomic_write_bytes", killed_on_the_third_block)
    try:
        webs.keep_webs(state, say=lambda _line: None)
    except SystemExit:
        pass
    making, progress = webs.under_way(state)
    assert making is not None and progress["words"] > 0
    with open(making / webs.WORDS_SO_FAR, "a", encoding="utf-8") as out:
        out.write('"a torn li')          # Intention: a line the kill cut, past the words the progress line counts
    monkeypatch.setattr(webs, "atomic_write_bytes", real)
    said = webs.keep_webs(state, say=lambda _line: None)
    assert said["rows"] > 0
    back = webs.give_back(state, tmp_path / "back.sqlite3", say=lambda _line: None)
    assert _all_of(back) == _all_of(folder(state) / "webs.sqlite3")


def test_a_picture_goes_on_only_from_the_same_copy(tmp_path, monkeypatch):
    """Intention: a copy written since it was made is not trusted - a new picture begins, the old folder left be."""
    _small_blocks(monkeypatch)
    state = tmp_path / "state"
    _fill(state)
    clock = {"at": 0.0}
    monkeypatch.setattr(webs.time, "monotonic", lambda: clock["at"])
    real = webs.atomic_write_bytes

    def write_and_end_the_turn(path, raw):
        """Intention: the first block ends the turn."""
        real(path, raw)
        clock["at"] = 100.0

    monkeypatch.setattr(webs, "atomic_write_bytes", write_and_end_the_turn)
    assert webs.keep_webs(state, say=lambda _line: None, until=50.0)["did"] == "stopped part way"
    making, progress = webs.under_way(state)
    os.utime(progress["copy"], ns=(1, 1))
    assert webs.under_way(state) == (None, {})
    monkeypatch.setattr(webs, "atomic_write_bytes", real)
    said = webs.keep_webs(state, say=lambda _line: None)
    assert said["rows"] > 0 and making.is_dir()


def test_a_new_picture_waits_only_for_its_first_stretch(tmp_path):
    """Intention: with the copy and longest block measured, the turn needs that much - not the whole picture's time."""
    kept = {"seconds": 8000.0, "copy_seconds": 40.0, "longest_block_seconds": 1700.0}
    assert rest._first_stretch(kept) == 1740.0
    assert rest._first_stretch({"seconds": 310.5}) == 310.5
