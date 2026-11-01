from __future__ import annotations

import pytest

from miniapex.lifecycle import TokenLifecycle
from miniapex.pair_bank import PairBank


def _candidate():
    bank = PairBank("hidden")
    return bank.upsert(
        source="unit",
        index=1,
        score=0.8,
        reason="Unit candidate.",
        timestamp="2026-06-05T10:40:00-05:00",
    )


def test_token_lifecycle_records_candidate_decision() -> None:
    lifecycle = TokenLifecycle()
    candidate = _candidate()

    decision = lifecycle.record(
        candidate,
        action="promote",
        reason="Score is high enough for a test promotion.",
        timestamp="2026-06-05T10:40:01-05:00",
    )

    assert decision.id == "lifecycle:hidden:unit:1:0"
    assert decision.candidate_id == candidate.id
    assert decision.status == "candidate_promote"
    assert decision.tags[0]["name"] == "candidate-score"
    assert decision.tags[0]["alteration_history"]
    assert decision.alteration_history[0]["action"] == "promote"
    assert lifecycle.to_list()[0]["candidate_id"] == candidate.id


def test_token_lifecycle_rejects_unknown_action() -> None:
    lifecycle = TokenLifecycle()

    with pytest.raises(ValueError, match="unsupported lifecycle action"):
        lifecycle.record(_candidate(), action="invent", reason="Nope.")
