# WARP3/warp2/pieces_book/tests/test_mining_observes_its_turn_inside_a_stretch.py
# Pathway   : warp2/pieces_book/tests/test_mining_observes_its_turn_inside_a_stretch.py
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : warp2/pieces_book/miner.py, one_file.py; numpy.
# Description: BUILD_LOG 2566. A mining stretch checks its caller's time before each candidate, rather than only after a whole stretch.
# User intention: Andrew's moment-to-moment adaptation and bounded mining; observed dehydration child 36032 remained inside box-rule mining past its turn.
"""A turn that ended cannot start more mining candidates; existing ways and exact readback survive."""
import numpy as np

from warp2.pieces_book import miner


def test_an_expired_turn_never_starts_a_stretch(monkeypatch):
    """Intention: zero time is already spent, not permission to perform one whole search."""
    def forbidden(*args, **kwargs):
        """Intention: even entering the search would violate the already-ended turn."""
        raise AssertionError("a stretch started after the turn ended")
    monkeypatch.setattr(miner, "_mine_stretch", forbidden)
    known = [("bk", 1)]
    assert miner.mine(np.zeros(16, dtype=np.int64), known, seconds=0) == (known, 0)


def test_a_turn_ending_inside_a_stretch_stops_before_the_next_candidate(monkeypatch):
    """Intention: the current candidate finishes; another cannot allocate after its time is gone."""
    now = [0.0]
    tried = []
    offer = miner.vec_offer

    def measured(*args, **kwargs):
        """Intention: one real offer uses the rest of the measured turn."""
        tried.append(args[0])
        value = offer(*args, **kwargs)
        now[0] = 2.0
        return value

    monkeypatch.setattr(miner.time, "time", lambda: now[0])
    monkeypatch.setattr(miner, "vec_offer", measured)
    known = [("bk", 1), ("bk", 2)]
    ways, count = miner.mine(np.zeros(16, dtype=np.int64), known,
                             say=lambda *args, **kwargs: None, seconds=1)
    assert tried == [("bk", 1)]
    assert count == 1
    assert all(way in ways for way in known)


def test_a_file_kept_with_no_mining_time_still_reads_back_exactly():
    """Intention: ending optional mining never changes the bytes the keeper proves it retained."""
    from warp2.pieces_book.one_file import keep_one, back_one
    raw = bytes(range(32))
    assert back_one(keep_one(raw, seconds=0)) == raw
