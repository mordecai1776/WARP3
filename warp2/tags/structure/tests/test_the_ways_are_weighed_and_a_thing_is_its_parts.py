# WARP3/warp2/tags/structure/tests/test_the_ways_are_weighed_and_a_thing_is_its_parts.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/tags/structure/tests/test_the_ways_are_weighed_and_a_thing_is_its_parts.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/tags/structure/ways.py (Counts, Mixed, FirstTime),
#              warp2/tags/structure/made_of.py (Made, Whole).
#  Description:
#    The two things the whole package stands on, held to what was measured.
#    THE MIXTURE CANNOT LOSE: a way that predicts nothing loses its own weight
#    and costs almost nothing, and the mixture comes out level with its best
#    way. Measured 2026-12-01 on the record's numbers - seven ways, four of
#    them worse than plain, mixture 0.539 of form 2, exactly its best way.
#    A THING IS SAID AS ITS PARTS: each part against its own kind's history,
#    and a kind met for the first time costs what the simpler way would have
#    cost, never more - which is what keeps every form exact.
#  User intention (Andrew, 2026-12-01): "Table size does not matter only the
#    part"; nothing is an atom while it is made of smaller things that repeat.
#    BUILD_LOG 2483.
# ============================================================================
"""The ways weighed by how they have done, and a thing said as its parts."""
import math

from warp2.tags.structure.made_of import WAYS, Made, Whole
from warp2.tags.structure.ways import Counts, FirstTime, Mixed


def test_a_way_that_says_nothing_falls_back_on_the_simpler_one():
    """Intention: a context never met gives the whole chance to the simpler way, so nothing is unsayable."""
    counts = Counts()
    assert counts.share("a kind nobody has met", "a thing", falling_back=0.25) == 0.25
    counts.saw("a kind", "a thing")
    assert counts.share("a kind", "a thing", falling_back=0.25) > 0.25     # now its own count speaks
    assert counts.share("a kind", "another thing", falling_back=0.25) < 0.25
    assert counts.how_many() == 1


def test_the_mixture_comes_out_level_with_its_best_way():
    """Intention: the measured promise. One way is always right, one is always hopeless; the mixture must end up
    with the good one and must not pay much for the bad one on the way."""
    mixed = Mixed(["the good one", "the hopeless one"])
    for _ in range(400):
        mixed.said([0.5, 1e-6])
    good = 400 * -math.log2(0.5)
    assert mixed.bits < good * 1.05                      # within a twentieth of having only the good way
    assert mixed.leading() == "the good one"
    assert mixed.weights()["the good one"] > 0.99


def test_a_way_that_is_wrong_at_first_can_still_take_the_weight_over():
    """Intention: the weights are a record, not a verdict - a way that starts badly and then predicts well wins."""
    mixed = Mixed(["steady", "slow to start"])
    for _ in range(20):
        mixed.said([0.5, 1e-3])
    assert mixed.leading() == "steady"
    for _ in range(400):
        mixed.said([0.5, 0.9])
    assert mixed.leading() == "slow to start"


def test_a_thing_never_met_costs_the_same_in_every_way():
    """Intention: a new thing cannot be said by any history, so it must not tilt which way is trusted."""
    first = FirstTime()
    assert first.new("a") and first.cost() == 1.0
    first.saw("a")
    assert not first.new("a")
    for letter in "bcdefgh":
        first.saw(letter)
    assert first.cost() == math.log2(10)                 # eight met, plus the new one, plus one


def nothing_in_common(how_many: int, seed: int = 12345) -> list:
    """Intention: numbers with NO pattern of any kind - no value repeats and no step repeats - made the same way
    every time so the measurement is exact. A stream that merely climbs is not patternless: the step way says a
    climbing stream almost for nothing, which is the whole of what it is for."""
    out, at = [], seed
    for _ in range(how_many):
        at = (1103515245 * at + 12345) % (2 ** 31)
        out.append(at)
    return out


def test_a_thing_made_of_repeating_parts_beats_the_same_thing_whole():
    """Intention: the point of the package. Four hundred things built from a handful of parts, where no whole
    thing repeats often but every part does."""
    built = [(a, b, c) for a in range(4) for b in range(5) for c in range(5)] * 4
    def parts_of(thing):
        return (("first", thing[0]), ("second", thing[1]), ("third", thing[2]))
    made, whole = Made(parts_of), Whole()
    for thing in built:
        made.read(thing); whole.read(thing)
    assert made.says()["bits"] < whole.says()["bits"]
    assert made.says()["parts_a_thing"] == 3.0 and whole.says()["parts_a_thing"] == 1.0
    assert made.says()["kinds"] == 3


def test_where_no_part_repeats_the_split_costs_almost_nothing_either_way():
    """Intention: THE OTHER SIDE OF IT - and once the naming price is honest it is SMALL, which was not what an
    earlier reading said. Writing a thing nobody has met costs the thing itself: a run of three numbers can never
    cost less than the three numbers and its length, so taking it apart does not multiply the naming, it only
    drops the length. Measured here on a stream with no pattern of any kind: 53,010 bits apart against 54,510
    whole - 0.97, level within three per cent.
    (An earlier 3.68 TIMES WORSE came from charging a thing never met the price of POINTING INTO THE LIST OF
    THINGS ALREADY MET - which a new thing is not in. That flattered the whole side, badly for runs, and is
    withdrawn. `Either` is still right to read both: a stream where the whole thing repeats and its parts do not
    still picks whole, as the test below holds.)"""
    numbers = nothing_in_common(900)
    built = [(numbers[at], numbers[at + 300], numbers[at + 600]) for at in range(300)]
    def parts_of(thing):
        return (("first", thing[0]), ("second", thing[1]), ("third", thing[2]))
    made, whole = Made(parts_of), Whole()
    for thing in built:
        made.read(thing); whole.read(thing)
    assert 0.9 < made.says()["bits"] / whole.says()["bits"] < 1.1
    assert made.says()["leading"] == "plain"      # no way has anything to say, so the simplest holds the weight


def test_the_better_way_of_saying_a_stream_is_measured_not_assumed():
    """Intention: Andrew, 2026-12-01: "we need the best for that form as well". Both ways are read and the
    smaller is the answer, whichever it turns out to be - the same rule the ways themselves follow."""
    from warp2.tags.structure.made_of import Either
    def parts_of(thing):
        return (("first", thing[0]), ("second", thing[1]), ("third", thing[2]))
    repeating = Either(parts_of)
    for thing in [(a, b, c) for a in range(4) for b in range(5) for c in range(5)] * 4:
        repeating.read(thing)
    assert repeating.says()["better"] == "its parts"
    # Intention: and the other way round - eight whole things that come round and round, where every part
    # belongs to exactly one of them. The whole thing is the cheap unit here and the split cannot pay, so the
    # same reading picks whole: 927 bits whole against 1,673 as its parts.
    together = Either(parts_of)
    few = [(at * 1000 + 1, at * 1000 + 2, at * 1000 + 3) for at in range(8)]
    for at in range(600):
        together.read(few[(at * 5 + at // 8) % 8])
    assert together.says()["better"] == "whole"
    said = together.says()
    assert said["whole_bits"] < said["parts_bits"] and said["of_the_better"] == 1.0


def test_what_a_turn_can_say_about_it():
    """Intention: a step has to be able to say what happened in its own words."""
    made = Made(lambda thing: (("only", thing),))
    for at in range(50):
        made.read(at % 7)
    said = made.says()
    assert set(said) >= {"bits", "things", "parts", "bits_a_thing", "leading", "weights", "kinds"}
    assert said["things"] == 50 and said["parts"] == 50
    assert said["leading"] in WAYS
    assert abs(sum(said["weights"].values()) - 1.0) < 0.01


def test_a_value_nobody_has_ever_seen_is_still_said_cheaply_when_its_step_is_known():
    """Intention: ANDREW'S IDEA, AND THE BIGGEST SINGLE WIN IN THIS PACKAGE - the pattern of what came before
    says what comes next. Three kinds each climbing by one: not one value ever repeats, so every way that says a
    VALUE pays a first-time naming every single time and the whole stream costs 2,050 bits said whole. Said as
    its parts with the step way allowed to speak, the same stream costs 110 against 18,656 - 169 times smaller.
    It also holds the fix that made it possible: before `fresh` was asked of each way separately, a value nobody
    had met priced EVERY way at the naming and the step way was never heard at all.
    Measured with the honest naming price: 110 bits apart against 18,656 whole - 169 times."""
    def parts_of(thing):
        return (("first", thing[0]), ("second", thing[1]), ("third", thing[2]))
    climbing = [(at, at + 1000, at + 2000) for at in range(300)]
    made, whole = Made(parts_of), Whole()
    for thing in climbing:
        made.read(thing); whole.read(thing)
    assert made.says()["leading"] == "by its kind's step"
    assert made.says()["bits"] < whole.says()["bits"] / 100.0
    # Intention: and it is the STEP it knows, not the value - every value in the stream is met exactly once.
    assert len(made.first.met) == 900 and made.parts == 900
