from __future__ import annotations

from miniapex.discovery_growth import DiscoveryGrowth
from miniapex.lifecycle import TokenLifecycle
from miniapex.pair_bank import PairBank


class FakeConceptModule:
    def __init__(self) -> None:
        self.active: dict[int, str] = {}
        self.next_slot = 0

    def activate_ghost_slot(self, *, candidate_id: str, score: float = 0.0):
        slot = self.next_slot
        self.next_slot += 1
        self.active[slot] = candidate_id
        return slot

    def deactivate_ghost_slot(self, slot_idx: int) -> None:
        self.active.pop(slot_idx, None)


def candidate_with_decision(action: str = "promote"):
    bank = PairBank("hidden")
    candidate = bank.upsert(
        source="probe",
        index=0,
        score=0.75,
        reason="strong co-firing",
    )
    decision = TokenLifecycle().record(
        candidate,
        action=action,
        reason=f"{action} after review",
    )
    return candidate, decision


def test_promote_commits_when_measurement_improves():
    model = FakeConceptModule()
    measurements = iter([1.0, 1.5])
    growth = DiscoveryGrowth(
        model,
        measure_fn=lambda: next(measurements),
        min_improvement=0.1,
    )
    candidate, decision = candidate_with_decision()

    record = growth.apply(decision, candidate)

    assert record.committed is True
    assert record.slot_idx == 0
    assert record.delta == 0.5
    assert model.active == {0: candidate.id}
    assert candidate.status == "promoted"
    assert growth.to_list()[0]["candidate_id"] == candidate.id


def test_promote_rolls_back_when_measurement_declines():
    model = FakeConceptModule()
    measurements = iter([2.0, 1.5])
    growth = DiscoveryGrowth(model, measure_fn=lambda: next(measurements))
    candidate, decision = candidate_with_decision()

    record = growth.apply(decision, candidate)

    assert record.committed is False
    assert record.slot_idx == 0
    assert record.delta == -0.5
    assert model.active == {}
    assert candidate.status == "candidate"


def test_non_promote_decision_does_not_mutate_model():
    model = FakeConceptModule()
    growth = DiscoveryGrowth(model)
    candidate, decision = candidate_with_decision("watch")

    records = growth.step([decision], [candidate])

    assert len(records) == 1
    assert records[0].action == "watch"
    assert records[0].committed is False
    assert model.active == {}
    assert candidate.status == "candidate_watch"


def test_step_rejects_a_missing_candidate():
    model = FakeConceptModule()
    growth = DiscoveryGrowth(model)
    _, decision = candidate_with_decision()

    try:
        growth.step([decision], [])
    except KeyError as exc:
        assert decision.candidate_id in str(exc)
    else:
        raise AssertionError("missing candidate should raise KeyError")
