# WARP3/warp2/sweep/tests/test_the_judging_keeps_up.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/sweep/tests/test_the_judging_keeps_up.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : warp2/sweep/kg_sweep.py (by_models, waiting_to_be_judged, _a_batch), warp2/sweep/seen.py.
#  Description:
#    BUILD_LOG 2525. The judging is what the grade, the confidence and every judge's own score all rest on, and it
#    went one batch per turn on every other turn of a step that comes round about once a day - months to go over
#    2,407 concepts once. Now: batch after batch while the turn has time, the concepts read ONCE for the whole
#    turn, the batch as big as the models' own room allows, and nothing judged twice as it looks now. With no
#    seconds given it does exactly one batch, as it always did.
#  User intention (Andrew, 2026-12-02 09:43): "Then speed it up."
# ============================================================================
"""The judging keeps up: batch after batch while the turn has time."""
from __future__ import annotations

from warp2.sweep import kg_sweep
from warp2.sweep.seen import Seen


class _Store:
    """Intention: a store of many named concepts and nothing else - the one thing the batching reads."""

    # Intention: keeps what this made-up stand-in is given, for the test to read back.
    def __init__(self, many: int) -> None:
        self.many = int(many)
        self.wrote = []

    # Intention: the made-up stand-in's current, giving the code under test only what this test needs.
    def current(self, subject=None, attr=None, obj=None, relation=None) -> list:
        if attr == "name" and subject is None and relation is None:
            return [{"subject": f"concept:{n:04d}", "value": f"a thing {n}", "valid_from": f"2026-11-{n % 28 + 1:02d}"}
                    for n in range(self.many)]
        return []

    # Intention: the made-up stand-in's assert fact, giving the code under test only what this test needs.
    def assert_fact(self, *args, **kinds) -> None:
        self.wrote.append((args, kinds))

    # Intention: the made-up stand-in's pairs, giving the code under test only what this test needs.
    def pairs(self, relation: str) -> list:
        return []

    # Intention: the made-up stand-in's invalidate, giving the code under test only what this test needs.
    def invalidate(self, *args, **kinds) -> None:
        self.wrote.append(("invalidate", args, kinds))


class _Panel:
    """Intention: a panel that answers at once, counting how many times it was asked."""

    asked = 0

    # Intention: keeps what this made-up stand-in is given, for the test to read back.
    def __init__(self, fleet, ledger, state_dir=None) -> None:
        self.state_dir = state_dir

    # Intention: the made-up stand-in's judge, giving the code under test only what this test needs.
    def judge(self, level, what, answer, checks, **kinds) -> dict:
        type(self).asked += 1
        return {"score": 0.9, "by": {"one": 0.9, "two": 0.8}, "wrong_items": [], "wrong_by": {}, "why": {}}


def _no_slow_parts(monkeypatch):
    """Intention: the panel stood in for, and the three upkeep jobs left out - this test is about the batching."""
    monkeypatch.setattr("warp2.make.judges.Judges", _Panel)
    monkeypatch.setattr("warp2.store.calibration.reckon", lambda *a, **k: {"reckoned": 0})
    monkeypatch.setattr("warp2.store.sureness.grade_what_is_judged", lambda *a, **k: {"graded": 0})
    monkeypatch.setattr("warp2.store.sureness.measure_again", lambda *a, **k: {"restated": 0})
    monkeypatch.setattr("warp2.sweep.kg_sweep._keep_the_readings", lambda store, batch, verdict: len(batch) * 2)
    _Panel.asked = 0


# Intention: with no seconds it does one batch as it always did.
def test_with_no_seconds_it_does_one_batch_as_it_always_did(tmp_path, monkeypatch):
    _no_slow_parts(monkeypatch)
    said = kg_sweep.by_models(tmp_path, _Store(50), object(), object(), room=0)
    assert said["did"] == "judged" and said["batches"] == 1
    assert said["judged"] == kg_sweep.A_HANDFUL and _Panel.asked == 1


# Intention: with a turn it keeps going until the time is up.
def test_with_a_turn_it_keeps_going_until_the_time_is_up(tmp_path, monkeypatch):
    _no_slow_parts(monkeypatch)
    said = kg_sweep.by_models(tmp_path, _Store(50), object(), object(), room=0, seconds=30.0)
    # Intention: fifty concepts, ten a batch, and nothing slow in the way - so it does all five in the one turn
    # instead of one and then waiting a day for the next.
    assert said["batches"] == 5 and said["judged"] == 50 and _Panel.asked == 5
    assert said["readings"] == 100                      # every judge's reading of every concept
    assert kg_sweep.waiting_to_be_judged(tmp_path, _Store(50)) == 0


# Intention: the batch is as big as the models own room allows.
def test_the_batch_is_as_big_as_the_models_own_room_allows(tmp_path, monkeypatch):
    _no_slow_parts(monkeypatch)
    store = _Store(50)
    seen = Seen(tmp_path, "kg_judged")
    small = kg_sweep._a_batch(store, seen, kg_sweep._concepts(store), room=200)
    wide = kg_sweep._a_batch(store, seen, kg_sweep._concepts(store), room=4000)
    assert 0 < len(small) < len(wide)                   # the room decides, not a number in here
    assert len(wide) == 50


# Intention: what is waiting is what has not been judged as it looks now.
def test_what_is_waiting_is_what_has_not_been_judged_as_it_looks_now(tmp_path, monkeypatch):
    _no_slow_parts(monkeypatch)
    store = _Store(12)
    assert kg_sweep.waiting_to_be_judged(tmp_path, store) == 12
    kg_sweep.by_models(tmp_path, store, object(), object(), room=0, seconds=30.0)
    assert kg_sweep.waiting_to_be_judged(tmp_path, store) == 0
    # Intention: and a concept that CHANGES is waiting again - it has not been judged as it looks now.
    store.many = 13
    assert kg_sweep.waiting_to_be_judged(tmp_path, store) == 1


class _CountingStore(_Store):
    """Intention: the same store, counting the per-concept reads (a concept's definition and links)."""

    # Intention: keeps what this made-up stand-in is given, for the test to read back.
    def __init__(self, many: int) -> None:
        super().__init__(many)
        self.line_reads = 0

    # Intention: the made-up stand-in's current, giving the code under test only what this test needs.
    def current(self, subject=None, attr=None, obj=None, relation=None) -> list:
        if subject is not None:
            self.line_reads += 1
        return super().current(subject=subject, attr=attr, obj=obj, relation=relation)


def test_asking_whether_anything_waits_stops_at_the_first_and_agrees_with_the_count(tmp_path, monkeypatch):
    """BUILD_LOG 2823: the doctor's `behind` is asked between steps; it needs yes or no, not a count. Fails on the
    old code: there was no any_waiting_to_be_judged, and `behind` counted every concept's lines."""
    _no_slow_parts(monkeypatch)
    store = _CountingStore(400)
    assert kg_sweep.any_waiting_to_be_judged(tmp_path, store) is True
    assert store.line_reads == 0                        # a concept never judged answers with no line read
    kg_sweep.by_models(tmp_path, store, object(), object(), room=0, seconds=30.0)
    assert kg_sweep.waiting_to_be_judged(tmp_path, store) == 0
    assert kg_sweep.any_waiting_to_be_judged(tmp_path, store) is False
    store.many = 401                                    # one new concept: waiting again, both agree
    assert kg_sweep.waiting_to_be_judged(tmp_path, store) == 1
    assert kg_sweep.any_waiting_to_be_judged(tmp_path, store) is True


def test_the_doctor_asks_yes_or_no_not_the_count(tmp_path, monkeypatch):
    """BUILD_LOG 2823: `behind` no longer counts every concept between steps."""
    from types import SimpleNamespace
    from warp2.work.side.doctor import DoctorSweepStep

    # Intention: the made-up stand-in's no count, giving the code under test only what this test needs.
    def no_count(*args, **kinds):
        raise AssertionError("behind counted every concept")

    monkeypatch.setattr(kg_sweep, "waiting_to_be_judged", no_count)
    step = DoctorSweepStep.__new__(DoctorSweepStep)
    step.shared = SimpleNamespace(state=tmp_path, loop=SimpleNamespace(store=_Store(5)))
    assert step.behind() is True
