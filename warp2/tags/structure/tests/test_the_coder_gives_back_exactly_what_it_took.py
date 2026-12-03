# WARP3/warp2/tags/structure/tests/test_the_coder_gives_back_exactly_what_it_took.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/tests/test_the_coder_gives_back_exactly_what_it_took.py
#  Used by   : CHECK_FIXES.bat; bench/vm_tests.py.
#  Uses      : warp2/tags/structure/coder.py; (stdlib) math, random.
#  Description:
#    THAT THE CODER IS EXACT, AND THAT ITS COST IS THE CHANCE IT WAS GIVEN. Everything the package claims rests
#    on these two things. If the first fails the record is destroyed; if the second fails every bit figure the
#    package has ever reported was a story. The hard cases are here on purpose: all yes, all no, a single
#    decision, a stream long enough to force the carry through a run of 0xFF, and a chance pushed to its edge.
#  User intention (Andrew, 2026-12-01): "then lets get it done" - a byte-for-byte proof, so the proof is tested
#    before the record is. BUILD_LOG 2486.
# ============================================================================
"""That the coder gives back exactly what it took, and costs what the chance says it should."""
from __future__ import annotations

import math
import random

from warp2.tags.structure.coder import EDGE, WHOLE, Bits, Places, Reader, Writer


def there_and_back(decisions: list, name_of) -> tuple:
    """Intention: a list of yes/no written and read back, each at the place `name_of(at)` gives - the whole shape
    of using this coder, in one helper, so a test says only what it is testing."""
    writer, places = Writer(), Places()
    for at, yes in enumerate(decisions):
        writer.bit(places.at(name_of(at)), int(yes))
    raw = writer.done()
    reader, again = Reader(raw), Places()
    got = [reader.bit(again.at(name_of(at))) for at in range(len(decisions))]
    return got, raw


def test_one_decision_comes_back():
    """Intention: the smallest stream there is. A coder that needs a run-up is no use for a short field."""
    for yes in (0, 1):
        got, raw = there_and_back([yes], lambda at: "only")
        assert got == [yes] and len(raw) >= 1


def test_every_yes_and_every_no_come_back():
    """Intention: a place that has only ever said one thing pushes its chance to the edge, which is where a
    coder that lets a chance reach certain stops being able to write the other answer."""
    for yes in (0, 1):
        got, _raw = there_and_back([yes] * 5000, lambda at: "only")
        assert got == [yes] * 5000


def test_the_one_surprise_at_the_end_still_comes_back():
    """Intention: THE CASE THAT BREAKS A CODER THAT ROUNDS A CHANCE TO CERTAIN. Five thousand yeses teach the
    place to expect yes; the single no after them must still be writable and must come back."""
    decisions = [1] * 5000 + [0]
    got, _raw = there_and_back(decisions, lambda at: "only")
    assert got == decisions


def test_a_long_run_carries_through_and_comes_back():
    """Intention: the carry is the one hard part of a range coder - a byte held back, a run of 0xFF behind it,
    and a sum that grows past what fits. Only a long stream at a lopsided chance forces it."""
    random.seed(11)
    decisions = [1 if random.random() < 0.97 else 0 for _ in range(60000)]
    got, raw = there_and_back(decisions, lambda at: "only")
    assert got == decisions
    assert 0xFF in raw            # the run that has to be carried through really happens here


def test_nothing_is_ever_unsayable():
    """Intention: a chance is never allowed to reach certain, in either direction - the same rule the ways
    follow, here in the bits. A place pushed as hard as it can be pushed must still leave room."""
    place = Bits()
    for _ in range(10000):
        place.learn(1)
    assert place.chance <= WHOLE - EDGE and place.chance >= EDGE
    for _ in range(10000):
        place.learn(0)
    assert place.chance >= EDGE


def test_what_it_costs_is_what_the_chance_said_it_would():
    """Intention: THE OTHER HALF OF THE PROOF. The package reports its sizes in bits from the chances alone; if
    the coder did not spend those bits, every figure it ever reported was a story. Here a stream at a known
    chance is written and the bytes are checked against the chance's own entropy."""
    random.seed(13)
    how_likely = 0.9
    decisions = [1 if random.random() < how_likely else 0 for _ in range(40000)]
    _got, raw = there_and_back(decisions, lambda at: "only")
    each = -(how_likely * math.log2(how_likely) + (1 - how_likely) * math.log2(1 - how_likely))
    should_be = each * len(decisions) / 8.0
    assert should_be * 0.97 < len(raw) < should_be * 1.08


def test_places_are_made_by_name_on_first_use():
    """Intention: no side has to be told in advance how many places there will be or what they are called. That
    is what keeps the form free of set sizes - a decision can be asked at any name at all."""
    places = Places()
    assert places.how_many() == 0
    first = places.at(("form", 53, 4))
    assert places.at(("form", 53, 4)) is first and places.how_many() == 1
    places.at("something else")
    assert places.how_many() == 2


def test_many_places_each_learn_on_their_own():
    """Intention: the whole worth of the form is that a decision's chance depends on WHERE it is asked. Three
    places with three different habits must each find their own, and the stream must still come back exact."""
    random.seed(17)
    habits = (0.95, 0.5, 0.05)
    decisions = [1 if random.random() < habits[at % 3] else 0 for at in range(30000)]
    got, raw = there_and_back(decisions, lambda at: at % 3)
    assert got == decisions
    # Intention: told apart, the three cost about 0.286 + 1 + 0.286 bits a round; read as one place they would
    # cost 1 bit each, so this is also the proof that the places are doing something.
    assert len(raw) < 30000 / 8.0 * 0.85
