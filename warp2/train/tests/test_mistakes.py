# WARP3/warp2/train/tests/test_mistakes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_mistakes.py
#  Used by   : pytest.
#  Uses      : warp2/train/mistakes.py, warp2/store/store.py.
#  Description:
#    That a refusal is counted where it happens, that the same refusal twice
#    counts twice, and that the tally at the door forgets at a steady rate.
#  User intention (Andrew, 2026-09-11):
#    "when a mistake is made it should be added to the training weighted to
#    where it needs to be." Nothing could be weighted by a mistake while
#    nothing could count one.
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.train.mistakes import COMPLAINT, KEEP, Mistakes, digest_of


def _seen(tmp_path) -> Mistakes:
    return Mistakes(Store(tmp_path / "state"))


def test_nothing_refused_is_no_mistakes(tmp_path):
    """Intention: an empty record is not an error and not a mistake."""
    seen = _seen(tmp_path)
    assert seen.targets() == []
    assert seen.worst() == []
    assert seen.latest("anything")["repeats"] == 0
    assert seen.door() == {"accepted": 0.0, "refused": 0.0}


def test_no_store_at_all_answers_rather_than_raising(tmp_path):
    """Intention: this is written from inside the loop's own write path and
    read while deciding a training budget. Neither may raise."""
    seen = Mistakes(None)
    assert seen.targets() == []
    assert seen.repeats("x") == 0
    assert seen.note("x", "no")["refusals"] == 0
    seen.note_accepted()
    assert seen.door() == {"accepted": 0.0, "refused": 0.0}


def test_the_same_complaint_twice_counts_twice(tmp_path):
    """THE WHOLE POINT, IN ONE ASSERTION, AND THE REASON IT IS A COUNTER.

    Intention: this was first built by walking the fact lane's history of the
    complaint text, and it counted ONE. The store refuses to record a
    restatement of something already exactly true, so a file refused sixteen
    times for one identical complaint is one row there for ever. A number is a
    belief that CHANGES, so every increment is a real new fact.
    """
    seen = _seen(tmp_path)
    for expected in (1, 2, 3):
        assert seen.note("a/b.py", "parameter declared and never used")["for_this"] == expected
    assert seen.repeats("a/b.py") == 3
    assert seen.repeats("a/b.py", "parameter declared and never used") == 3
    assert seen.repeats("a/b.py", "something else entirely") == 0


def test_a_different_complaint_is_a_different_mistake(tmp_path):
    """Intention: refused three times for three reasons is a file being worked
    on. Refused three times for ONE reason is a lesson that is not landing, and
    only the second should bend a training round towards it."""
    store = Store(tmp_path / "state")
    seen = Mistakes(store)
    seen.note("a/b.py", "one")
    seen.note("a/b.py", "two")
    seen.note("a/b.py", "two")
    store.assert_fact("a/b.py", "has", attr=COMPLAINT, value="two")
    assert seen.repeats("a/b.py") == 3                  # of the file
    assert seen.latest("a/b.py")["repeats"] == 2        # of the reason
    assert seen.latest("a/b.py")["said"] == "two"


def test_the_worst_comes_first(tmp_path):
    """Intention: the round is bent towards ONE thing, so the order has to be
    the answer and not a list somebody else has to sort."""
    store = Store(tmp_path / "state")
    seen = Mistakes(store)
    seen.note("quiet.py", "once")
    store.assert_fact("quiet.py", "has", attr=COMPLAINT, value="once")
    for _ in range(4):
        seen.note("loud.py", "again")
    store.assert_fact("loud.py", "has", attr=COMPLAINT, value="again")
    worst = seen.worst()
    assert worst[0]["target"] == "loud.py"
    assert worst[0]["repeats"] == 4
    assert seen.worst(1) == worst[:1]


def test_one_reason_always_lands_on_one_counter(tmp_path):
    """Intention: a complaint is four hundred characters of prose with colons
    and quotes in it and cannot be part of an attribute name. The digest is the
    same length whatever was said, and the same words must always give the same
    name or every refusal would look like a new one."""
    assert digest_of("a reason") == digest_of("  a reason  ")
    assert digest_of("a reason") != digest_of("another reason")
    assert len(digest_of("x" * 4000)) == 12


def test_the_tally_at_the_door_moves_both_ways(tmp_path):
    """Intention: counting only refusals would make a machine that is asked to
    do more look worse than one that is asked to do nothing — and that number
    decides how much of its time goes to training."""
    seen = _seen(tmp_path)
    seen.note("a.py", "no")
    seen.note_accepted()
    seen.note_accepted()
    tally = seen.door()
    assert tally["accepted"] > tally["refused"] > 0.0


def test_the_tally_forgets_at_a_steady_rate(tmp_path):
    """WHAT MAKES IT ABOUT NOW RATHER THAN ABOUT ALWAYS.

    Intention: Andrew asked for a training share that goes "down as it makes
    less mistakes". A lifetime ratio could never recover from a bad first week,
    and the share would stay high long after it stopped being deserved. Both
    tallies decay on every event, so the pair keeps its meaning as a ratio
    while forgetting at a steady rate.
    """
    seen = _seen(tmp_path)
    for _ in range(30):
        seen.note("a.py", "no")
    bad = seen.door()
    assert bad["refused"] > bad["accepted"]
    for _ in range(200):
        seen.note_accepted()
    good = seen.door()
    assert good["accepted"] > good["refused"]
    assert good["refused"] < bad["refused"]
    # Nothing runs away: a decaying tally settles at 1 / (1 - keep).
    assert good["accepted"] <= 1.0 / (1.0 - float(KEEP)) + 1.0


def test_an_unreadable_count_reads_as_none(tmp_path):
    """Intention: a value that will not parse must not throw in the middle of
    recording that something already went wrong."""
    store = Store(tmp_path / "state")
    store.assert_fact("a.py", "has", attr="refusals", value="not a number")
    assert Mistakes(store).repeats("a.py") == 0
    assert Mistakes(store).note("a.py", "no")["refusals"] == 1
