# WARP2/warp2/work/tests/test_card_beat.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_card_beat.py
#  Used by   : pytest (run_tests.py, RUN_TESTS.bat).
#  Uses      : warp2/work/card_beat.py, warp2/work/side/turn_book.py.
#  Description:
#    The card lane's beat: a lane that died (beat left and silent) is gone,
#    one that stopped cleanly or never ran is not; a runner silent past the
#    bound writes its thread stacks once per silence; and the one turn book
#    two lanes share keeps both lanes' turns.
#    A slow memory census leaves beats/keeper checks running and queues a
#    later request without overlapping the first census.
#  User intention (Andrew, 2026-09-25): "go on make improvements just make
#    sure they can be proven to be better".
# ============================================================================
from __future__ import annotations

import os
import time

from warp2.record.heartbeat import SILENT_SECONDS
from warp2.work import card_beat
from warp2.work.card_beat import CardBeat
from warp2.work.side.turn_book import TurnBook


def test_a_card_lane_that_died_is_gone_but_one_that_stopped_is_not(tmp_path):
    """Intention: no beat is not gone; a fresh beat is not gone; a beat left and silent is."""
    state = tmp_path / "state"
    assert card_beat.gone(state) is False
    beat = CardBeat(state)
    beat.beat()
    assert card_beat.gone(state) is False
    old = time.time() - float(SILENT_SECONDS) - 5
    os.utime(card_beat.beat_path(state), (old, old))
    assert card_beat.gone(state) is True
    beat.stop()
    assert card_beat.gone(state) is False


def test_a_silent_runner_writes_its_stacks_once_per_silence(tmp_path):
    """Intention: silent past the bound — the stacks are written; the same silence is not written twice; a new one is."""
    state = tmp_path / "state"
    last = {"at": time.time() - float(SILENT_SECONDS) - 10}
    beat = CardBeat(state, moved=lambda: last["at"])
    assert beat.watch() is True
    said = card_beat.stacks_path(state).read_text(encoding="utf-8")
    assert "has written nothing" in said and "test_a_silent_runner" in said
    assert beat.watch() is False
    last["at"] = time.time()
    assert beat.watch() is False
    last["at"] = time.time() - float(SILENT_SECONDS) - 1
    assert beat.watch() is True


def test_two_lanes_sharing_one_turn_book_keep_both_turns(tmp_path):
    """Intention: the card lane's turn survives the web lane writing the book (measured lost on 2026-09-25)."""
    path = tmp_path / "side_turns.json"
    card, web = TurnBook(path), TurnBook(path)
    card.ran("sweep_out_slop")
    web.ran("refine_datasets")
    kept = TurnBook(path)
    assert kept.waited("sweep_out_slop") != float("inf")
    assert kept.waited("refine_datasets") != float("inf")


def test_the_beat_also_keeps_what_it_is_given_and_never_dies_of_it(tmp_path):
    """Intention (2026-10-04): the web lane is kept from the beat too, so a long pass never leaves it down."""
    import time as _time
    from warp2.work.card_beat import CardBeat
    asked = []

    def also():
        asked.append(1)
        raise RuntimeError("a keeper that fails")
    beat = CardBeat(tmp_path, also=also)
    import warp2.record.heartbeat as hb
    was = hb.BEAT_SECONDS
    hb.BEAT_SECONDS = 0.01
    try:
        beat.keep_beating()
        _time.sleep(0.2)
    finally:
        beat.stop()
        hb.BEAT_SECONDS = was
    assert len(asked) >= 2, "asked every beat, and still beating after it failed"


def test_a_stopped_keeper_starts_nothing(tmp_path, monkeypatch):
    """Intention (2026-10-04): once the card lane ends its keeper, no beat starts a web lane again."""
    from warp2.work.web_lane import WebKeeper
    keeper = WebKeeper(tmp_path, tmp_path)
    started = []
    monkeypatch.setattr(keeper, "start", lambda: started.append(1))
    monkeypatch.setattr(keeper.beat, "alive", lambda: False)
    keeper.stop()
    assert keeper.check() == "" and started == []
    other = WebKeeper(tmp_path, tmp_path)
    monkeypatch.setattr(other, "start", lambda: started.append(1))
    monkeypatch.setattr(other.beat, "alive", lambda: False)
    other.check()
    assert started == [1]


def test_a_slow_memory_census_keeps_beating_and_queues_the_next_request(tmp_path, monkeypatch):
    """A blocked census must not stop beats/keeper checks or overlap another census."""
    import threading
    import warp2.control.inside as inside
    import warp2.record.heartbeat as hb

    entered, release, kept, answered_again = (threading.Event() for _ in range(4))
    request = tmp_path / 'control' / 'memory.card.request'
    request.parent.mkdir(parents=True)
    request.write_text('')
    calls = []
    baseline = {}

    def answer(state, lane):
        """Hold the first census open; acknowledge a queued request after release."""
        if not request.exists():
            return False
        request.unlink()
        calls.append(lane)
        if len(calls) == 1:
            entered.set()
            assert release.wait(3)
        else:
            answered_again.set()
        return True

    def keeper():
        """Observe an actual later beat while the first census is still blocked."""
        if (entered.is_set() and not release.is_set() and baseline
                and card_beat.beat_path(tmp_path).read_text() != baseline['text']):
            kept.set()

    monkeypatch.setattr(inside, 'answer_memory', answer)
    monkeypatch.setattr(hb, 'BEAT_SECONDS', 0.01)
    beat = CardBeat(tmp_path, also=keeper)
    thread = beat.keep_beating()
    try:
        assert entered.wait(1)
        baseline['text'] = card_beat.beat_path(tmp_path).read_text()
        request.write_text('')
        assert kept.wait(1), 'memory census blocked the beat and lane keeper'
        assert card_beat.beat_path(tmp_path).read_text() != baseline['text']
        assert calls == ['card'], 'a second census overlapped the first'
        release.set()
        assert answered_again.wait(1), 'request arriving during census was lost'
    finally:
        release.set()
        beat.stop()
        thread.join(1)
        worker = getattr(beat, '_memory_thread', None)
        if worker is not None:
            worker.join(1)
