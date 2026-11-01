from __future__ import annotations

from miniapex.training_pressure import ActiveTrainingPressure


def test_active_training_pressure_tracks_persistence_and_tags() -> None:
    pressure = ActiveTrainingPressure(base_weight=1.0, persistence_gain=0.25)

    first = pressure.update(
        "item-a",
        loss=0.5,
        accuracy=0.25,
        confidence=0.5,
        timestamp="2026-06-05T10:44:00-05:00",
    )
    second = pressure.update(
        "item-a",
        loss=0.6,
        accuracy=0.25,
        confidence=0.4,
        timestamp="2026-06-05T10:44:01-05:00",
    )

    assert first.persistence == 0
    assert second.persistence == 1
    assert second.weight > first.weight
    assert len(second.alteration_history) == 2
    assert second.tags[-1]["alteration_history"][0]["action"] == "update"
    assert pressure.weights()["item-a"] == second.weight


def test_active_training_pressure_resets_persistence_when_loss_improves() -> None:
    pressure = ActiveTrainingPressure()

    pressure.update("item-a", loss=0.7, accuracy=0.0, confidence=0.5)
    pressure.update("item-a", loss=0.8, accuracy=0.0, confidence=0.5)
    improved = pressure.update("item-a", loss=0.2, accuracy=0.75, confidence=0.9)

    assert improved.persistence == 0
    assert improved.weight < 2.0
