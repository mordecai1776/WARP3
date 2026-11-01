from __future__ import annotations

import torch

from miniapex.front import DiscoveryFront
from miniapex.pair_bank import PairBank, make_tag


def test_pair_bank_upsert_records_tags_and_history() -> None:
    bank = PairBank("hidden")
    tag = make_tag(
        "generic:test",
        {"value": 1},
        "Attach test data.",
        timestamp="2026-06-05T10:35:00-05:00",
    )

    item = bank.upsert(
        source="unit",
        index=2,
        score=0.75,
        reason="Unit test candidate.",
        tags=[tag],
        timestamp="2026-06-05T10:35:01-05:00",
    )
    updated = bank.upsert(
        source="unit",
        index=2,
        score=0.95,
        reason="Unit test candidate update.",
        timestamp="2026-06-05T10:35:02-05:00",
    )

    assert item.id == "hidden:unit:2"
    assert updated.score == 0.95
    assert len(bank) == 1
    assert len(updated.alteration_history) == 2
    assert updated.tags[0]["alteration_history"][0]["timestamp"] == "2026-06-05T10:35:00-05:00"


def test_discovery_front_records_hidden_candidates() -> None:
    front = DiscoveryFront(dim=4, num_concepts=3)

    out = front.discover(torch.tensor([[0.0, 0.0, 10.0]]))

    assert out["num_proposals"] == 1
    assert out["hidden_candidate_ids"] == ["hidden:uncertainty_ema:2"]
    assert len(front.hidden_bank) == 1
    candidate = front.hidden_bank.get("hidden:uncertainty_ema:2")
    assert candidate is not None
    assert candidate.tags[0]["name"] == "discovery:uncertainty_ema"
    assert candidate.tags[0]["alteration_history"]
    assert front.events[-1]["candidate_ids"] == ["hidden:uncertainty_ema:2"]
