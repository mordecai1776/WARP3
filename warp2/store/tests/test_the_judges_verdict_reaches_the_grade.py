# WARP3/warp2/store/tests/test_the_judges_verdict_reaches_the_grade.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/tests/test_the_judges_verdict_reaches_the_grade.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/store/sureness.py (confer, grade_what_is_judged, not_measured_yet, measure_again,
#              weighted_middle), warp2/integrity/agree.py, warp2/chat_learning/ledger.py, warp2/tags/grounding.py,
#              warp2/store/store.py, warp2/store/calibration.py.
#  Description:
#    BUILD_LOG 2524. The grade is what governs what a model is handed and what a training row weighs, so the
#    judges' verdict has to reach it. Enough judges agreeing on the same bytes, carrying weight, raises every fact
#    of the thing that stands below "judged" - and NOTHING is ever lowered. A bench where no judge has ever been
#    right settles nothing. The middle they give is weighed by how right each has been. And the facts still
#    carrying the old typed 700 are found and stated again at what their subject really measures.
#  User intention (Andrew, 2026-12-02 09:03): "then get it done" - the lever that makes the measured confidence
#    change what reaches a model.
# ============================================================================
"""The judges' verdict reaches the grade, and the old unmeasured magnitudes are restated."""
from __future__ import annotations

from warp2.chat_learning.ledger import JUDGING, Ledger
from warp2.integrity.agree import Agreement
from warp2.store import sureness
from warp2.store.store import Store, store_home
from warp2.tags import grounding

THING = "finding:something three models looked at"
BYTES = b"the exact bytes every judge read"


def _store(tmp_path):
    """Intention: a store of its own holding one finding, written as findings are - "not known"."""
    store = Store(store_home(tmp_path / "state"))
    store.assert_fact(THING, "has", attr="kind", value="finding")
    store.assert_fact(THING, "has", attr="summary", value="what it says")
    return store


def _agreed(store, scores=(800, 900, 850)):
    """Intention: judges who agree on the same bytes."""
    judge = Agreement(store)
    for at, score in enumerate(scores, 1):
        judge.judged(THING, f"model-{at}", score, saw=BYTES, why="read it")
    return judge


def test_the_middle_is_weighed_by_how_right_each_judge_has_been(tmp_path):
    ledger = Ledger(tmp_path / "ledger")
    readings = [("steady", 400), ("wild", 900)]
    # Intention: with nothing measured they weigh the same, and the middle is the upper of the two, which is what
    # agree.py itself reports.
    assert sureness.weighted_middle(readings, ledger) == (900, 2.0)
    # Intention: now the wild one has been as wrong as a reading can be, twice, and the steady one exactly right.
    for _ in range(2):
        ledger.add(JUDGING, "wild", "*", 1.0)
    ledger.add(JUDGING, "steady", "*", 0.0)
    middle, weight = sureness.weighted_middle(readings, ledger)
    assert middle == 400 and 0.0 < weight < 2.0
    # Intention: and a bench where nobody has ever been right settles nothing at all.
    ledger.add(JUDGING, "steady", "*", 1.0)
    ledger.add(JUDGING, "steady", "*", 1.0)
    assert sureness.weighted_middle([("wild", 900)], ledger) == (None, 0.0)


def test_enough_judges_agreeing_raises_the_grade_and_nothing_is_lowered(tmp_path):
    store = _store(tmp_path)
    try:
        _agreed(store)
        # Intention: one fact of it is already PROVEN - a test on the exact bytes. It must come out untouched.
        store.assert_fact(THING, "has", attr="proved_by", value="a test on the exact bytes")
        before = {str(f.get("attr")): grounding.of(f) for f in store.current(subject=THING)}
        assert before["summary"] == grounding.NOT_KNOWN and before["proved_by"] == grounding.PROVEN
        said = sureness.confer(store, THING)
        # Intention: two facts raised - the two that stood below judged. The reason given here is ground truth's,
        # because this thing also holds a proven fact, and ground truth needs no jury; the judges' own wording is
        # checked in the work-list test below, on a thing that has no proven fact.
        assert said["raised"] == 2
        after = {str(f.get("attr")): grounding.of(f) for f in store.current(subject=THING)}
        assert after["summary"] == grounding.JUDGED and after["kind"] == grounding.JUDGED
        assert after["proved_by"] == grounding.PROVEN          # never lowered
        # Intention: and what a model is handed is weighted by this, which is the whole point.
        assert grounding.weight(grounding.JUDGED) > grounding.weight(grounding.NOT_KNOWN)
        # Intention: asked again it does nothing - the grade has caught up.
        assert sureness.confer(store, THING)["raised"] == 0
        assert sureness.waiting_to_be_graded(store) == []
    finally:
        store.close()


def test_a_bench_that_has_never_been_right_confers_nothing(tmp_path):
    store = _store(tmp_path)
    ledger = Ledger(tmp_path / "ledger")
    try:
        _agreed(store)
        for at in (1, 2, 3):
            ledger.add(JUDGING, f"model-{at}", "*", 1.0)      # each as wrong as a reading can be
        may, why = sureness.may_decide_on(store, THING, ledger)
        assert not may and "no judge of it carries any weight" in why
        assert sureness.confer(store, THING, ledger)["raised"] == 0
        assert grounding.of_thing(store, THING) == grounding.NOT_KNOWN
        said = sureness.measured(store, THING, ledger)
        assert said["weight"] == 0.0 and said["rests_on"] == "its grounding alone"
    finally:
        store.close()


def test_the_work_list_is_what_the_judges_have_agreed_on_and_the_grade_has_not_caught_up(tmp_path):
    store = _store(tmp_path)
    try:
        _agreed(store)
        assert sureness.waiting_to_be_graded(store) == [THING]
        assert "judges within" in sureness.may_decide_on(store, THING)[1]   # the judges' own wording
        done = sureness.grade_what_is_judged(store)
        assert done["waiting"] == 1 and done["graded"] == 1 and done["facts_restated"] >= 2
        assert sureness.grade_what_is_judged(store)["waiting"] == 0
    finally:
        store.close()


def test_the_old_unmeasured_magnitudes_are_found_and_restated(tmp_path):
    store = _store(tmp_path)
    try:
        source = "https://example.org/a-page"
        # Intention: exactly how look.py used to write it - the setting's 700, for everything.
        store.assert_fact(source, "has", attr="title", value="a page")
        store.assert_fact(source, "supports", THING, confidence=700)
        stale = sureness.not_measured_yet(store)
        assert len(stale) == 1 and int(stale[0]["confidence"]) == 700
        said = sureness.measure_again(store)
        # Intention: the page has no bytes kept, so it is "not known" and measures 167 - not 700.
        assert said["restated"] == 1 and said["was"] == {"700": 1} and said["now"] == {"167": 1}
        held = [f for f in store.current(relation="supports") if str(f["subject"]) == source]
        assert len(held) == 1 and int(held[0]["confidence"]) == 167
        assert sureness.not_measured_yet(store) == []          # nothing is restated twice
    finally:
        store.close()


def test_each_judges_own_reading_of_each_thing_is_written_down(tmp_path):
    """Intention (BUILD_LOG 2524): the link that was missing. The panel's verdict used to be used and thrown away -
    measured on the live store, all 673 judgements were signed by one signer and all 196 judged things rested on a
    single reading, so nothing could ever be judged by many. Now each judge's reading of each THING is recorded
    against the exact line it read, which is what agree.py groups by - and from that the agreement is measurable,
    the grade can be conferred and the judge can be scored against reality."""
    from warp2.sweep.kg_sweep import _keep_the_readings
    store = _store(tmp_path)
    try:
        batch = [("concept:a real one", "a real one: a definition"),
                 ("concept:a bad one", "a bad one: (no definition)")]
        verdict = {"by": {"model-one": 0.9, "model-two": 0.8},
                   "wrong_by": {"model-one": [2], "model-two": [2]},
                   "why": {"model-one": "the second is nonsense", "model-two": "item two"}}
        assert _keep_the_readings(store, batch, verdict) == 4
        good = sureness.judged(store, "concept:a real one")
        bad = sureness.judged(store, "concept:a bad one")
        assert good["judges"] == 2 and good["agree"] is True and good["middle"] == 900
        # Intention: both judges called the second item wrong, so both are recorded as that much UNSURE of it -
        # they agree, and what they agree on is that it is not to be relied on.
        assert bad["judges"] == 2 and bad["agree"] is True and bad["middle"] == 200
        assert sureness.measured(store, "concept:a real one")["confidence"] == 900
        assert sureness.measured(store, "concept:a bad one")["confidence"] == 200
    finally:
        store.close()


def test_the_remeasured_histograms_keep_exactly(tmp_path):
    """Intention (BUILD_LOG 2564): main 23431 sealed because the sweep's result held measure_again's histograms with
    number keys, and exact persistence refused them ($.judged_kg.remeasured.was.167). The result must survive a JSON
    round trip exactly, as the exactness gate checks it - fixed at the source, not by weakening the gate."""
    import json
    from warp2.util import exactness_gap
    store = _store(tmp_path)
    try:
        store.assert_fact("https://example.org/b-page", "has", attr="title", value="b page")
        store.assert_fact("https://example.org/b-page", "supports", THING, confidence=700)
        said = sureness.measure_again(store)
        assert said["restated"] == 1
        kept = {"judged_kg": {"remeasured": said}}
        assert exactness_gap(kept, json.loads(json.dumps(kept))) == ""
    finally:
        store.close()
