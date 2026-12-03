# WARP3/warp2/research/tests/test_papers_are_fetched_outside_the_turn.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/research/tests/test_papers_are_fetched_outside_the_turn.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/research/papers_waiting.py (Waiting), warp2/research/fetch_ahead.py (fetch_ahead, still_wanted,
#              window_for, shelf_in), warp2/research/whole_paper.py (WholePapers.each),
#              warp2/work/side/whole_papers.py (WholePapersStep), warp2/store/store.py; (stdlib) gzip, types.
#  Description:
#    THE WAITING IS OUT OF THE TURN. The shelf asks for papers and holds the
#    answers; `each` hands back one paper at a time so an answer is kept the
#    moment it arrives; the fetcher puts every answer down as it comes, skips
#    a paper already on the shelf, and stops when it is told to; the turn
#    takes as many off the shelf as its own MEASURED pace allows, writes them
#    into the KG, and only then takes them off the shelf - so a turn cut short
#    loses nothing; and a paper's answer that cannot be read stops the turn
#    rather than being taken for an empty answer.
#  User intention (Andrew, 2026-11-20): "it should keep all research papers and users intentions no matter
#    what" - which cannot be true while one turn of seconds means one paper.
#    BUILD_LOG 2505.
# ============================================================================
"""The fetching lives outside the turn, and the turn writes off the shelf at its own measured pace."""
from __future__ import annotations

import gzip
from types import SimpleNamespace

import pytest

from warp2.record.kept_file import UnreadableKept
from warp2.research import fetch_ahead
from warp2.research.papers_waiting import Waiting, name_of
from warp2.research.whole_paper import ARXIV_SPACING, WholePapers
from warp2.store.store import Store, store_home
from warp2.work.side.whole_papers import DIGEST, KEPT, STATE, WholePapersStep

TEX = b"\\documentclass{article}\n\\section{Introduction}\nThe whole paper, every section of it.\n"
ONE, TWO = "https://arxiv.org/abs/1111.00001", "https://arxiv.org/abs/2222.00002"


def test_the_shelf_asks_holds_and_measures_its_own_pace(tmp_path):
    """Intention: the shelf is the only thing the two sides share, so it has to be exact about all three."""
    shelf = Waiting(tmp_path / "shelf")
    assert shelf.asked() == [] and shelf.how_many() == 0 and shelf.how_many_fit(60.0) == 1
    assert shelf.ask_for([(ONE, ""), (TWO, "10.1/x")]) == 2
    assert shelf.asked() == [(ONE, ""), (TWO, "10.1/x")]
    before = (shelf.home / "to_fetch.json").stat().st_mtime_ns
    assert shelf.ask_for([(ONE, ""), (TWO, "10.1/x")]) == 2
    assert (shelf.home / "to_fetch.json").stat().st_mtime_ns == before   # the same list is not written again
    where = shelf.put({"url": ONE, "text": "words"})
    assert where.name == name_of(ONE) and shelf.holds_url(ONE) and not shelf.holds_url(TWO)
    assert shelf.read(where) == {"url": ONE, "text": "words"} and shelf.bytes_held() > 0
    # Intention: the pace is measured on both sides and kept apart; nothing measured is one paper, not a guess.
    shelf.wrote(4, 8.0)
    assert shelf.seconds_each() == 2.0 and shelf.last_took() == 4 and shelf.how_many_fit(9.0) == 4
    assert shelf.how_many_fit(0.0) == 1   # a turn with no room left still moves the work on by one
    shelf.fetched(2, 30.0)
    assert shelf.seconds_fetching() == 15.0 and shelf.seconds_each() == 2.0
    shelf.took(where)
    assert shelf.how_many() == 0 and not shelf.holds_url(ONE) and shelf.room_to_go_on()
    assert not shelf.told_to_stop()
    (shelf.home / "stop.flag").write_text("", encoding="utf-8")
    assert shelf.told_to_stop()


def test_an_answer_that_cannot_be_read_stops_instead_of_being_lost(tmp_path):
    """Intention: a shelf file is written whole and moved into place, so an unreadable one is real trouble. Taking
    it for an empty answer would settle the paper as a link for ever on a fluke."""
    shelf = Waiting(tmp_path / "shelf")
    where = shelf.put({"url": ONE, "text": "words"})
    where.write_text("{not json", encoding="utf-8")
    with pytest.raises(UnreadableKept):
        shelf.read(where)


def test_each_hands_back_one_paper_at_a_time_and_keeps_the_spacing(monkeypatch):
    """Intention: the whole reason the fetching can leave the turn - an answer is in hand before the next paper is
    asked for, and the spacing is kept across the walk because one WholePapers does all of them."""
    asked, waited = [], []
    monkeypatch.setattr("warp2.research.whole_paper.time.sleep", waited.append)

    def get(url: str, until: float) -> bytes:
        asked.append(url)
        return gzip.compress(TEX)

    work = WholePapers([(ONE, ""), (TWO, "")], 30.0, get)
    walk = work.each(fetch_ahead.time.monotonic() + 30.0)
    first = next(walk)
    assert first["url"] == ONE and "every section of it" in first["text"] and len(asked) == 1
    second = next(walk)
    assert second["url"] == TWO and len(asked) == 2
    assert waited and max(waited) == ARXIV_SPACING   # the second paper waited arXiv's own spacing
    with pytest.raises(StopIteration):
        next(walk)


def test_the_fetcher_puts_every_answer_down_as_it_comes_and_skips_what_is_there(tmp_path, monkeypatch):
    """Intention: a fetcher stopped half way must have lost nothing, and must never ask for a paper twice."""
    # Intention: no waiting between requests here, but the WALK still gets arXiv's spacing as its window, which is
    # what the fetcher really does with nothing measured yet.
    monkeypatch.setattr("warp2.research.whole_paper.ARXIV_SPACING", 0.0)
    state = tmp_path / "state"
    shelf = fetch_ahead.shelf_in(state)
    shelf.ask_for([(ONE, ""), (TWO, "")])
    shelf.put({"url": ONE, "text": "already here"})
    assert fetch_ahead.still_wanted(shelf) == [(TWO, "")]
    assert fetch_ahead.window_for(shelf, 2) == ARXIV_SPACING * 2

    asked = []

    def get(url: str, until: float) -> bytes:
        asked.append(url)
        return gzip.compress(TEX)

    monkeypatch.setattr("warp2.research.fetch_ahead.WholePapers",
                        lambda papers, seconds: WholePapers(papers, seconds, get))
    out = fetch_ahead.fetch_ahead(state)
    assert out["fetched"] == 1 and out["why"] == "the list is done"
    assert asked == ["https://arxiv.org/e-print/2222.00002"]       # the paper already on the shelf was not asked for
    assert {shelf.read(path)["url"] for path in shelf.holds()} == {ONE, TWO}
    # Intention: it measured ITSELF for the next window. The mean is not asserted, because a walk this small can
    # take less time than the clock can see (it did, on Windows); what matters is that the fetching was counted.
    assert shelf.pace().get("fetched_papers") == 1 and shelf.pace().get("fetched_last") == 1
    again = fetch_ahead.fetch_ahead(state)
    assert again["fetched"] == 0 and "already on the shelf" in again["why"]


def test_a_turn_writes_off_the_shelf_at_its_measured_pace_and_only_then_takes(tmp_path, monkeypatch):
    """Intention: the turn's own work - no network at all, as many as its room allows, and a paper off the shelf
    only once the KG holds it."""
    state = tmp_path / "state"
    store = Store(store_home(state))
    told, started = [], []
    try:
        for paper in (ONE, TWO):
            store.assert_fact(paper, "has", attr="content_scope", value="abstract")
        shelf = fetch_ahead.shelf_in(state)
        shelf.put({"url": ONE, "text": "the whole of paper one, every section of it"})
        shelf.put({"url": TWO, "why": "no open copy of it is known"})
        step = WholePapersStep(SimpleNamespace(state=state, root=tmp_path,
                                              loop=SimpleNamespace(store=store), tell=told.append))
        # Intention: nothing is spawned in a test; what the step would start is recorded instead.
        monkeypatch.setattr("warp2.record.detached.start_once",
                            lambda *a, **k: started.append(a[0]) or {"started": True})
        fetching = {"now": {}}
        monkeypatch.setattr("warp2.record.detached.running", lambda name: fetching["now"])
        monkeypatch.setattr(step, "_seconds", lambda: 30.0)
        # Intention (BUILD_LOG 2523): the FIRST turn takes everything its thirty seconds allow - it does not wait
        # for a measurement to tell it what it may do, because the clock is the measurement. Before this, a first
        # turn took exactly one paper however long it had, and a shelf of 1,289 drained at one a turn.
        first = step.body()
        assert started == ["papers_fetched_ahead"] and first["asked"] == 2
        assert first["wrote"] == 2 and first["on_the_shelf"] == 0
        assert "in_the_turn" not in first                        # something was written, so no fetching here
        assert shelf.seconds_each() is not None and shelf.last_took() == 2
        assert first["kept"] == 1                                # one had words; one had only a reason
        states = dict(store.attributed(STATE))
        assert states[ONE] == KEPT and states[TWO].startswith("link only")
        assert "every section of it" in store.evidence.text(dict(store.attributed(DIGEST))[ONE])
        assert len(told) == 1 and "still on the shelf" in told[0] and "1 kept whole" in told[0]
        assert step.waiting() == []                              # both settled; nothing is asked for again

        # Intention: with a fetcher already going the turn does NOT work the list out again - that is four reads
        # of the whole store for an answer nothing is waiting on.
        fetching["now"] = {"pid": 1}
        quiet = step.body()
        assert quiet["wrote"] == 0 and quiet["asked"] is None and "in_the_turn" not in quiet
        assert started == ["papers_fetched_ahead"]               # only while none was going
    finally:
        store.close()


def test_with_nothing_on_the_shelf_and_nothing_fetching_the_turn_still_fetches(tmp_path, monkeypatch):
    """Intention: the old way kept. One paper a turn is slow; it is never nothing, and it is what proves the step
    works with no process of its own at all."""
    monkeypatch.setattr("warp2.research.whole_paper.ARXIV_SPACING", 0.0)
    state = tmp_path / "state"
    store = Store(store_home(state))
    try:
        store.assert_fact(ONE, "has", attr="content_scope", value="abstract")
        step = WholePapersStep(SimpleNamespace(state=state, root=tmp_path,
                                               loop=SimpleNamespace(store=store), tell=print))
        monkeypatch.setattr("warp2.record.detached.start_once", lambda *a, **k: {"started": False, "why": "no"})
        monkeypatch.setattr("warp2.record.detached.running", lambda name: {})
        monkeypatch.setattr("warp2.work.side.whole_papers.WholePapers",
                            lambda papers, seconds: WholePapers(papers, seconds, lambda url, until: gzip.compress(TEX)))
        monkeypatch.setattr(step, "_seconds", lambda: 30.0)
        answer = step.body()
        assert answer["wrote"] == 0 and answer["in_the_turn"]["fetched"] == 1
        assert dict(store.attributed(STATE))[ONE] == KEPT
    finally:
        store.close()


def test_the_step_says_it_is_behind_while_the_shelf_is_fuller_than_its_last_turn(tmp_path):
    """Intention: how the writing ever catches up with the fetching. A turn comes round every ten to fifteen hours
    on its own; a step that says it is behind is given the next turn that is not training, so a full shelf drains
    instead of growing until the drive stops the fetching."""
    state = tmp_path / "state"
    shelf = fetch_ahead.shelf_in(state)
    step = WholePapersStep(SimpleNamespace(state=state, root=tmp_path, loop=SimpleNamespace(store=None), tell=print))
    assert not step.behind()                                 # an empty shelf: the fetching is the slow part
    for at in range(3):
        shelf.put({"url": f"{ONE}-{at}", "text": "words"})
    assert step.behind() and shelf.how_many() == 3
    shelf.wrote(3, 1.0)                                      # a turn that took three
    assert not step.behind()                                 # it is keeping up with what arrives
    shelf.put({"url": f"{ONE}-x", "text": "words"})
    shelf.put({"url": f"{ONE}-y", "text": "words"})
    assert shelf.how_many() == 5 and shelf.last_took() == 3 and step.behind()
