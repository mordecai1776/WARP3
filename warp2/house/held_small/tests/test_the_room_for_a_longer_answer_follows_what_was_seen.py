# WARP3/warp2/house/held_small/tests/test_the_room_for_a_longer_answer_follows_what_was_seen.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_the_room_for_a_longer_answer_follows_what_was_seen.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/held_small/book_linear.py (Carried, AnswerHold),
#              warp2/house/held_small/hold_tally.py (HoldTally), warp2/record/kept_file.py (read_kept).
#  Description:
#    The room a device keeps free for an answer longer than any seen is worked out from the longest seen, by
#    length, and never more than half the room. What was seen is kept in a file, so a house started again begins
#    from it. A stretched guess that is too big falls back to half; the answer's own stated need always stands.
#  User intention (Andrew, 2026-11-26 20:36): "all the models should all be spread out like air llm it should not
#    ever have to paws for ram". Measured 2026-12-04: granite-4.1-3b at 30.8 s a token with half the card kept
#    free for 6.5 MB of work. BUILD_LOG 2653.
# ============================================================================
"""A longer answer's room by proportion to what was seen, kept between house starts, never over half."""
from __future__ import annotations

from warp2.house.held_small import book_linear
from warp2.house.held_small.book_linear import AnswerHold, Carried, held_by
from warp2.record.kept_file import read_kept
from warp2.house.held_small.hold_tally import HoldTally


def _tally(work: int) -> HoldTally:
    """Intention: one answer's tally whose own work on the card was `work` bytes."""
    tally = HoldTally()
    tally.room("cuda:0", 1000, 500, 0, 1000, own=100)
    tally.room("cuda:0", 0, 0, 0, 700, own=100 + work)
    return tally


def test_a_longer_prompt_than_any_seen_is_expected_by_its_length():
    carried = Carried()
    assert carried.expected(50) is None and not carried.stretches(50)       # nothing seen: half, as before
    carried.learn(20, _tally(40))
    assert carried.expected(20) == 40 and not carried.stretches(20)
    assert carried.expected(100) == 200 and carried.stretches(100)           # 40 for 20, so 200 for 100
    carried.learn(100, _tally(60))
    assert carried.expected(100) == 60 and not carried.stretches(100)        # seen now: the measure, not the guess
    assert carried.expected(200) == 120


def test_a_stretched_guess_keeps_no_more_than_half_and_the_stated_need_stands():
    hold = AnswerHold(room=lambda device: 1000)
    hold.expected, hold.stretched = 50, True
    assert hold.floor_of(1000) == 100                                        # the guess, and as much again
    hold.expected = 900
    assert hold.floor_of(1000) == 500                                        # a guess over half falls back to half
    hold.stretched = False
    assert hold.floor_of(1000) == 1800                                       # a measure is kept as it was
    hold.expected, hold.stretched, hold.keep = 50, True, 700
    assert hold.floor_of(1000) == 700                                        # the answer's own stated need stands


def test_what_was_seen_is_kept_for_the_next_house(tmp_path):
    kept = tmp_path / "seen_work" / "tiny.json"
    first = Carried(kept=kept)
    first.learn(20, _tally(40))
    first.learn(20, _tally(10))                                              # no more than was seen: nothing written anew
    assert read_kept(kept, {}) == {"20": 40}
    again = Carried(kept=kept)
    assert again.seen == {20: 40} and again.expected(40) == 80
    kept.write_text("not json", encoding="utf-8")
    assert Carried(kept=kept).seen == {}                                     # an unreadable record is a fresh start


def test_the_card_is_given_back_what_torch_only_keeps_before_the_room_is_read(monkeypatch):
    """Intention (BUILD_LOG 2657): the give-back comes before the carried weights are offered and before any room
    is read, so the answer's start is the true start and its work is not hidden in room torch was keeping."""
    order = []
    monkeypatch.setattr(book_linear, "give_back_card", lambda layers: order.append("given back") or False)

    class Offers:
        """Intention: a stand-in for a model's Carried that notes when it is asked."""

        def offer(self, hold) -> int:
            order.append("offered")
            return 0

        def take(self, layers, seconds, read_bytes) -> None:
            order.append("taken")

        def learn(self, tokens, tally, live=None) -> None:
            order.append("learned")

    with held_by(None, AnswerHold(room=lambda device: order.append("room read") or 1000), Offers()):
        order.append("answering")
    assert order[:3] == ["given back", "offered", "answering"]
    assert order[-1] == "given back"                                         # and again as the answer ends, as before


def test_an_answer_that_looked_at_no_room_teaches_nothing():
    """Intention (BUILD_LOG 2659): an answer made wholly from carried weights measured nothing - it is not kept as
    a work of nought, and a measured nought is not kept either."""
    carried = Carried()
    carried.learn(50, HoldTally())                                           # no device's room was looked at
    assert carried.seen == {} and carried.expected(50) is None               # so half the room is still kept
    carried.learn(50, _tally(0))                                             # looked, and the work came to nought
    assert carried.seen == {}
    carried.learn(50, _tally(30))
    carried.learn(50, HoldTally())
    assert carried.seen == {50: 30}


def test_a_nought_kept_before_is_dropped_when_read(tmp_path):
    from warp2.record.kept_file import write_kept
    kept = tmp_path / "seen_work" / "tiny.json"
    write_kept(kept, {"18": 0, "19": 88, "1824": 0})
    assert Carried(kept=kept).seen == {19: 88}


def test_between_two_seen_lengths_the_work_is_by_proportion():
    carried = Carried()
    carried.seen = {20: 80, 600: 300}
    assert carried.expected(20) == 80 and carried.expected(600) == 300
    assert carried.expected(310) == 190                                      # half way between
    assert carried.expected(21) == 81                                        # rounded up, just past the shorter
    assert carried.expected(10) == 80                                        # shorter than any seen: the shortest's
    carried.seen = {20: 80, 40: 10, 600: 300}
    assert carried.expected(40) == 80 and carried.expected(320) == 190       # never under what a shorter took


def test_the_work_is_what_was_live_not_what_torch_kept_reserved():
    """Intention (BUILD_LOG 2667): live bytes at their peak, less what was live before the first weight and less
    the weights the answer held - whatever the reserved room did meanwhile."""
    live = {"now": 500, "peak": 500}
    hold = AnswerHold(room=lambda device: 10_000, own=lambda device: 9_000, peak=lambda device, reset=False: 9_999)
    hold.live = lambda device, peak=False: live["peak"] if peak else live["now"]
    live["now"] = 500 + 48                      # the first weight is on the device as it is asked about
    assert hold.keeps("cuda:0", 48)
    assert hold.live_start == {"cuda:0": 500}, "what was live before that weight"
    hold.keeps("cuda:0", 48)                    # a second weight held
    live["peak"] = 500 + 96 + 70                # two weights and 70 bytes of the work, at the most
    hold.end()
    assert hold.live_took == {"cuda:0": 70}
    carried = Carried()
    carried.learn(30, hold.tally, hold.live_took)
    assert carried.seen == {30: 70}, "the reserved room read 9,000 throughout and is not what is kept"


def test_with_nothing_live_to_read_the_older_measure_stands():
    """Intention: off a card (or a card that cannot be read) the work is measured as it was before."""
    carried = Carried()
    carried.learn(20, _tally(40), {})
    carried.learn(21, _tally(41), None)
    assert carried.seen == {20: 40, 21: 41}
