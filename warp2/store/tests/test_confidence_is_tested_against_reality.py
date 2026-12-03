# WARP3/warp2/store/tests/test_confidence_is_tested_against_reality.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_confidence_is_tested_against_reality.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/store/calibration.py, warp2/integrity/agree.py, warp2/chat_learning/ledger.py,
#              warp2/tags/grounding.py, warp2/store/store.py, warp2/sweep/kg_sweep.py (take_out leaves a thing
#              with nothing true of it, which is what "came false" reads).
#  Description:
#    BUILD_LOG 2511. A thing nothing has settled is scored by nobody. A thing that reached ground truth came true
#    and a judge that said it was good is barely off, while one that said it was nonsense pays for it. A thing
#    taken out of the KG came false and the readings swap places. The measure is the Brier score, so being exactly
#    right costs nothing and being as wrong as possible costs one. A reading is paid for ONCE. And it lands on the
#    model's own score in the ledger, where what a model is worth is already kept - a judge whose confidence has
#    matched reality stands at one, and one that has been confidently wrong stands low.
#  User intention (Andrew, 2026-12-01 21:47): "confidence should be tested to reality and affect a models personal
#    score."
# ============================================================================
"""What a judge said, against what turned out to be true, on the judge's own score."""
from __future__ import annotations

from warp2.chat_learning.ledger import JUDGING, Ledger
from warp2.integrity.agree import Agreement
from warp2.store import calibration
from warp2.store.store import Store, store_home
from warp2.sweep.kg_sweep import take_out
from warp2.tags import grounding

THING = "concept:a claim the models were asked about"
BYTES = b"the exact bytes every judge read"


def _world(tmp_path):
    """Intention: a store with one judged thing, and a ledger of its own."""
    store = Store(store_home(tmp_path / "state"))
    store.assert_fact(THING, "has", attr="name", value="a claim")
    judge = Agreement(store)
    judge.judged(THING, "sure-and-right", 900, saw=BYTES, why="it holds up")
    judge.judged(THING, "sure-and-wrong", 100, saw=BYTES, why="nonsense")
    return store, Ledger(tmp_path / "ledger"), judge


def test_nothing_settled_is_scored_by_nobody(tmp_path):
    store, ledger, _judge = _world(tmp_path)
    try:
        happened, why = calibration.reality_of(store, THING)
        assert happened is None and "not tested yet" in why
        assert calibration.reckon_one(store, ledger, THING) == []
        assert calibration.waiting(store) == []
        assert ledger.mean(JUDGING, "sure-and-right", "*") == (0.0, 0)
    finally:
        store.close()


def test_a_thing_that_came_true_pays_the_judge_that_doubted_it(tmp_path):
    store, ledger, _judge = _world(tmp_path)
    try:
        # Intention: reality - a test passed on the exact bytes. The ladder reads that as ground truth.
        store.assert_fact(THING, "has", attr="proved_by", value="a test on the exact bytes")
        assert grounding.of_thing(store, THING) >= grounding.GROUND
        happened, why = calibration.reality_of(store, THING)
        assert happened == 1.0 and why.startswith("came true")
        assert calibration.waiting(store) == [THING]
        paid = {one["judge"]: one for one in calibration.reckon_one(store, ledger, THING)}
        # Intention: the Brier score - (900/1000 - 1)^2 = 0.01 against (100/1000 - 1)^2 = 0.81.
        assert round(paid["sure-and-right"]["how_far_off"], 6) == 0.01
        assert round(paid["sure-and-wrong"]["how_far_off"], 6) == 0.81
        right = calibration.of_judge(ledger, "sure-and-right")
        wrong = calibration.of_judge(ledger, "sure-and-wrong")
        assert right["score"] == 0.99 and right["readings"] == 1
        assert round(wrong["score"], 6) == 0.19
        assert calibration.standing(ledger, ["sure-and-right", "sure-and-wrong"])[0]["judge"] == "sure-and-wrong"
    finally:
        store.close()


def test_a_thing_taken_out_of_the_kg_came_false_and_the_readings_swap(tmp_path):
    store, ledger, _judge = _world(tmp_path)
    try:
        assert take_out(store, THING, "judged wrong by the models") > 0
        happened, why = calibration.reality_of(store, THING)
        assert happened == 0.0 and why == calibration.CAME_FALSE
        paid = {one["judge"]: one for one in calibration.reckon_one(store, ledger, THING)}
        assert round(paid["sure-and-right"]["how_far_off"], 6) == 0.81
        assert round(paid["sure-and-wrong"]["how_far_off"], 6) == 0.01
        assert round(calibration.of_judge(ledger, "sure-and-right")["score"], 6) == 0.19
    finally:
        store.close()


def test_a_reading_is_paid_for_once(tmp_path):
    store, ledger, _judge = _world(tmp_path)
    try:
        store.assert_fact(THING, "has", attr="proved_by", value="a test on the exact bytes")
        first = calibration.reckon(store, ledger)
        assert first["readings_paid"] == 2 and first["reckoned"] == 1
        again = calibration.reckon(store, ledger)
        assert again["readings_paid"] == 0 and again["settled"] == 0
        # Intention: and the mark says WHAT reality it was tested against, on the judgement itself.
        marks = [str(f["value"]) for f in store.current(attr=calibration.RECKONED)]
        assert len(marks) == 2 and all(mark.startswith("came true") for mark in marks)
        assert calibration.of_judge(ledger, "sure-and-right")["readings"] == 1   # not two
    finally:
        store.close()


def test_a_judge_with_nothing_measured_stands_at_one(tmp_path):
    store, ledger, _judge = _world(tmp_path)
    try:
        assert calibration.of_judge(ledger, "never-judged-anything") == {
            "judge": "never-judged-anything", "score": 1.0, "readings": 0, "usually_off_by": 0.0}
        assert calibration.of_judge(None, "no-ledger-at-all")["score"] == 1.0
    finally:
        store.close()


def test_being_exactly_right_costs_nothing_and_being_as_wrong_as_possible_costs_one():
    """Intention: the ends of the measure, so nothing drifts in what "off" means."""
    assert calibration.how_far_off(1000, 1.0) == 0.0
    assert calibration.how_far_off(0, 0.0) == 0.0
    assert calibration.how_far_off(1000, 0.0) == 1.0
    assert calibration.how_far_off(0, 1.0) == 1.0
    assert calibration.how_far_off(500, 1.0) == 0.25
