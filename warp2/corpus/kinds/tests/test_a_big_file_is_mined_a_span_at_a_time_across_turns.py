# WARP3/warp2/corpus/kinds/tests/test_a_big_file_is_mined_a_span_at_a_time_across_turns.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/corpus/kinds/tests/test_a_big_file_is_mined_a_span_at_a_time_across_turns.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/corpus/kinds/spans.py (Spans, how_many, mined_already, seconds_a_byte, SECONDS_A_BYTE,
#              MINED, QUICK), warp2/corpus/kinds/zipf.py (head_bytes), warp2/corpus/kinds/way.py (keeping_ways,
#              quick_ways, ways, given_back, kept_form), warp2/corpus/kinds/framing.py (apart),
#              warp2/corpus/varint.py (first),
#              projects/behemoth_eye/eye/turn_clock.py (turn).
#  Description:
#    A file too big to mine inside one turn is kept as spans: each span mined while the turn has the seconds for
#    it, the rest kept the quick way. A later turn mines the spans not mined yet and leaves the mined ones byte
#    for byte as they were, so the same file gets smaller every turn until there is nothing left to mine. Every
#    form gives the very bytes back, through the ways' own door too. How many spans a file is cut into follows
#    the seconds the turn has and never makes a span smaller than the quick coder's own head.
#    HOW LONG MINING TAKES IS STOOD IN FOR wherever a test is about which spans are mined, so the test says the
#    same thing on a fast machine and a slow one (one real mining run is kept, with no end to its turn).
#  User intention (Andrew, 2026-11-28 18:58): of mining one big file across several turns - "5 do it".
#    BUILD_LOG 2395.
# ============================================================================
"""A big file mined a span at a time, turn after turn, giving its very bytes back each time."""
from __future__ import annotations

import random

import pytest

from projects.behemoth_eye.eye.turn_clock import turn
from warp2.corpus.kinds import spans as module
from warp2.corpus.kinds.framing import apart
from warp2.corpus.kinds.spans import MINED, SECONDS_A_BYTE, Spans, how_many, mined_already, seconds_a_byte
from warp2.corpus.kinds.way import given_back, keeping_ways, kept_form, quick_ways, ways
from warp2.corpus.kinds.zipf import head_bytes
from warp2.corpus.varint import first


def _text(seed: int, words: int = 12000) -> bytes:
    """Intention: bytes the pieces book can mine well - words that stand again and again, as the warp's text does."""
    rng = random.Random(seed)
    return " ".join("w%03d" % rng.randrange(200) for _ in range(words)).encode("utf-8")


def _spans(body: bytes) -> list:
    """Intention: the spans of a kept form, as they are written."""
    _step, used = first(body)
    return apart(body[used:])


def _stood_in(monkeypatch, mined: list):
    """Intention: mining and the clock both stood in for - mining a span gives two bytes back and takes a second a
    byte OF THE STOOD-IN CLOCK, so the turn runs out exactly where the test says and nowhere else. `mined` keeps
    the spans that were mined, in order."""
    import warp2.pieces_book.one_file as one_file
    now = [0.0]

    def keep_one(raw, seconds):
        mined.append(bytes(raw))
        now[0] += len(raw) * 1.0
        return b"m" + bytes([len(raw) % 251])
    monkeypatch.setattr(module, "SECONDS_A_BYTE", 1.0)        # a second a byte, by the stood-in clock
    monkeypatch.setattr(module, "seconds_a_byte", lambda watched: 1.0)
    monkeypatch.setattr(module.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(one_file, "keep_one", keep_one)


def test_how_many_spans_follows_the_turn_and_never_goes_under_the_quick_coders_head():
    size, floor = 2 ** 26, head_bytes()
    assert floor > 1
    assert how_many(size, None) == 1                                      # no end to the turn: the file whole
    # Intention (BUILD_LOG 2395): the way itself takes no file whose own mining fits the turn - that is the
    # whole-file ways' work, and this way never stands in front of them.
    with turn(float(size) * SECONDS_A_BYTE * 2.0):
        assert Spans().keep(b"x" * 4096, {}) is None
    assert how_many(floor * 2 - 1, 600.0) == 1                            # too small to hold two spans
    many = how_many(size, 310.0)
    assert many >= 2 and size // many > floor                             # a span the turn can mine
    assert how_many(size, 1.0) > many                                     # less time, more spans
    assert size // how_many(size, 1e-9) >= floor                          # never finer than the head, ever
    assert seconds_a_byte([]) == SECONDS_A_BYTE                           # the first guess
    assert seconds_a_byte([(1000, 2.0)]) == 0.002                          # then what mining really took


def test_a_turn_mines_the_spans_it_has_time_for_and_a_later_turn_mines_the_rest(monkeypatch):
    raw, way = _text(11), Spans()
    mined: list = []
    _stood_in(monkeypatch, mined)
    with turn(float(len(raw)) * 0.75):                                    # a second a byte: time for one span of two
        body, inside = way.keep(raw, {})
    assert inside["spans"] == 2 and inside["mined"] == 1                  # one mined, one kept quick
    was = _spans(body)
    assert mined_already(was[0]) and not mined_already(was[1]) and len(mined) == 1
    with turn(None):                                                      # no end to the turn: the rest is mined
        body2, inside2 = way.improve(raw, body)
    assert inside2 == {"spans": 2, "mined": 2, "mined_now": 1}
    now = _spans(body2)
    assert now[0] == was[0] and now[1] != was[1]                          # the mined span is untouched
    assert len(body2) < len(body)
    with turn(None):
        assert way.improve(raw, body2) is None                            # nothing left: it is left alone
    # Intention (BUILD_LOG 2395): this way is offered only where mining does not fit the turn, never in the draw
    # the whole-file ways share - and a form it kept is always read back.
    assert way.number in quick_ways() and way.number not in keeping_ways() and way.number in ways()


def test_a_span_with_no_time_to_mine_is_kept_quick_and_still_reads_back():
    raw, way = _text(12), Spans()
    with turn(1e-9):                                                      # no time to mine any span
        body, inside = way.keep(raw, {})
    assert inside["spans"] >= 2 and inside["mined"] == 0
    assert way.back(body) == raw                                          # the very bytes, every span quick
    assert given_back(kept_form(way.number, body)) == raw                 # through the ways' own door


def test_mining_every_span_gives_the_very_bytes_back_and_beats_the_file():
    """Intention: one real mining run, no stand-in - a turn too short to mine the file whole but long enough for
    a span of two, then a turn with no end, so the file ends fully mined whether this machine managed both spans
    the first time or only one."""
    raw, way = _text(13), Spans()
    whole = len(raw) * SECONDS_A_BYTE
    with turn(whole * 0.7):
        body, inside = way.keep(raw, {})
    assert inside["spans"] == 2 and way.back(body) == raw
    with turn(None):
        got = way.improve(raw, body)
    body2 = body if got is None else got[0]
    assert all(piece[0] == MINED for piece in _spans(body2))              # every span mined in the end
    assert way.back(body2) == raw and len(body2) < len(raw)
    assert given_back(kept_form(way.number, body2)) == raw


def test_a_file_too_small_to_cut_is_left_to_the_whole_file_ways():
    way = Spans()
    with turn(600.0):
        assert way.keep(b"", {}) is None and way.keep(b"ab", {}) is None
    with turn(None):
        assert way.keep(_text(14), {}) is None                            # no end to the turn: one span, so none


def test_a_span_kept_by_newer_code_is_said_not_guessed_at():
    with pytest.raises(ValueError):
        Spans().back(b"\x01\x02\x07nothing")                              # a span marked 7: no such way here
    with pytest.raises(ValueError):
        Spans().back(b"\x01\x00")                                         # a span with no first byte
