# WARP3/warp2/store/tests/test_confidence_is_measured_and_judged_by_many.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_confidence_is_measured_and_judged_by_many.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/store/sureness.py, warp2/integrity/agree.py (Agreement.judged - a judge's reading),
#              warp2/tags/grounding.py, warp2/store/store.py.
#  Description:
#    BUILD_LOG 2510. Confidence is measured, and nothing is sure until many have said: a thing nobody has judged
#    carries only what its grounding supports and may not be the ground of a decision; one judge is a reading and
#    not a verdict; two judges who read the SAME bytes and agree give their middle, and a decision may rest on it;
#    two who disagree give the LOWEST of what they said and may not be decided on; two who read DIFFERENT bytes are
#    not a verdict at all; and ground truth needs no jury. The measurement is written back onto the thing.
#  User intention (Andrew, 2026-12-01 21:27): "confidence should be measured not just size it should be judged by
#    many before and decisions."
# ============================================================================
"""Confidence is measured from the judges and the grounding, and a decision waits for many."""
from __future__ import annotations

from warp2.integrity.agree import Agreement
from warp2.store import sureness
from warp2.store.store import Store, store_home
from warp2.tags import grounding

THING = "finding:something the warp found out"
BYTES = b"the exact bytes every judge read"


def _store(tmp_path):
    """Intention: a store of its own for one test."""
    store = Store(store_home(tmp_path / "state"))
    store.assert_fact(THING, "has", attr="kind", value="finding")
    store.assert_fact(THING, "has", attr="summary", value="what it says")
    return store


def test_nothing_judged_carries_only_what_its_grounding_supports(tmp_path):
    store = _store(tmp_path)
    try:
        # Intention: a finding is written "not known" on purpose - a search alone stands behind it - so what it
        # carries is the bottom step of the ladder across the range, not a number anyone typed.
        assert grounding.of_thing(store, THING) == grounding.NOT_KNOWN
        said = sureness.measured(store, THING)
        # Intention: the bottom step of a six-step ladder, read across the range the schema allows:
        # (1 + 0) / (1 + 5) x 1000 = 167. Where it came from, and not a step more.
        assert said["confidence"] == 167 == sureness.grounded(store, THING)
        assert said["judges"] == 0 and said["agree"] is None and said["rests_on"] == "its grounding alone"
        assert sureness.unjudged(store, THING) == said["confidence"]
        yes, why = sureness.may_decide_on(store, THING)
        assert not yes and "contender, not a ground" in why
    finally:
        store.close()


def test_one_judge_is_a_reading_and_not_a_verdict(tmp_path):
    store = _store(tmp_path)
    try:
        Agreement(store).judged(THING, "model-one", 900, saw=BYTES, why="it looks right")
        said = sureness.measured(store, THING)
        assert said["judges"] == 1 and said["agree"] is None
        assert said["confidence"] == sureness.grounded(store, THING)   # the one reading raised nothing
        assert not sureness.may_decide_on(store, THING)[0]
    finally:
        store.close()


def test_many_who_agree_on_the_same_bytes_give_their_middle_and_may_be_decided_on(tmp_path):
    store = _store(tmp_path)
    try:
        judge = Agreement(store)
        for who, score in (("model-one", 800), ("model-two", 900), ("model-three", 850)):
            judge.judged(THING, who, score, saw=BYTES, why="read it")
        said = sureness.measured(store, THING)
        assert said["judges"] == 3 and said["agree"] is True
        # Intention (BUILD_LOG 2524): the middle is now WEIGHED by how right each judge has been, and with nothing
        # measured about any of them they all weigh the same, so it is still the plain middle.
        assert said["confidence"] == 850 and said["rests_on"].startswith("the judges")
        assert said["weight"] == 3.0
        yes, why = sureness.may_decide_on(store, THING)
        assert yes and "3 judges within" in why
    finally:
        store.close()


def test_when_they_disagree_the_lowest_reading_stands_and_nothing_decides_on_it(tmp_path):
    store = _store(tmp_path)
    try:
        judge = Agreement(store)
        judge.judged(THING, "model-one", 950, saw=BYTES, why="certain")
        judge.judged(THING, "model-two", 120, saw=BYTES, why="nonsense")
        said = sureness.measured(store, THING)
        assert said["judges"] == 2 and said["agree"] is False
        assert said["confidence"] == 120 and "lowest" in said["rests_on"]
        yes, why = sureness.may_decide_on(store, THING)
        assert not yes and "do not agree" in why and "APART" in why
    finally:
        store.close()


def test_two_judges_who_read_different_bytes_are_not_a_verdict(tmp_path):
    store = _store(tmp_path)
    try:
        judge = Agreement(store)
        judge.judged(THING, "model-one", 900, saw=b"one version of the page", why="read v1")
        judge.judged(THING, "model-two", 880, saw=b"another version of the page", why="read v2")
        said = sureness.measured(store, THING)
        # Intention: agree.py groups by what was SEEN, so these are two single readings, not agreement.
        assert said["judges"] == 1 and said["agree"] is None
        assert said["confidence"] == sureness.grounded(store, THING)
        assert not sureness.may_decide_on(store, THING)[0]
    finally:
        store.close()


def test_ground_truth_needs_no_jury(tmp_path):
    store = _store(tmp_path)
    try:
        want = "need:what Andrew asked for"
        with store.as_source(grounding.STATED):
            store.assert_fact(want, "has", attr="kind", value="need")
        said = sureness.measured(store, want)
        assert said["confidence"] == sureness.MOST and said["rests_on"] == "stated"
        assert said["says"] == "stated: it needs no jury"
        yes, why = sureness.may_decide_on(store, want)
        assert yes and "needs no jury" in why
    finally:
        store.close()


def test_the_measurement_is_written_back_onto_the_thing(tmp_path):
    store = _store(tmp_path)
    try:
        judge = Agreement(store)
        for who, score in (("model-one", 600), ("model-two", 700)):
            judge.judged(THING, who, score, saw=BYTES, why="read it")
        said = sureness.restate(store, THING)
        assert said["confidence"] == 700 and said["agree"] is True
        held = {f["attr"]: str(f["value"]) for f in store.current(subject=THING) if f.get("attr")}
        assert held["sureness"] == "700" and held["sureness_rests_on"].startswith("the judges")
    finally:
        store.close()
