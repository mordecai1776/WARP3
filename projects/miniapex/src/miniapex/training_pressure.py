# Path: APEX/MiniAPEX/src/miniapex/training_pressure.py
#
# Used by: future trainer sampling / active-grok loops
#
# Description:
#   Per-item adaptive training pressure records. This is the first concrete
#   active/grok layer: it tracks loss, accuracy, confidence, and persistence so
#   later loaders can sample stubborn or low-confidence items more often.

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from miniapex.pair_bank import current_timestamp, history_entry, make_tag


@dataclass
class ItemPressure:
    item_id: str
    loss: float
    accuracy: float
    confidence: float
    persistence: int
    weight: float
    updated_at: str
    tags: list[dict[str, Any]] = field(default_factory=list)
    alteration_history: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ActiveTrainingPressure:
    """Track adaptive per-item pressure for future active/grok sampling."""

    def __init__(self, *, base_weight: float = 1.0, persistence_gain: float = 0.1) -> None:
        self.base_weight = base_weight
        self.persistence_gain = persistence_gain
        self._items: dict[str, ItemPressure] = {}

    def __len__(self) -> int:
        return len(self._items)

    def update(
        self,
        item_id: str,
        *,
        loss: float,
        accuracy: float,
        confidence: float,
        timestamp: str | None = None,
        source_agent: str = "MiniAPEX",
        source_tool: str = "ActiveTrainingPressure",
    ) -> ItemPressure:
        stamp = timestamp or current_timestamp()
        prior = self._items.get(item_id)
        if prior is None:
            persistence = 0
            action = "add"
            reason = "Create item training pressure record."
        else:
            persistence = prior.persistence + 1 if loss >= prior.loss else 0
            action = "update"
            reason = "Update item training pressure record."

        pressure = max(0.0, loss) + max(0.0, 1.0 - accuracy) + max(0.0, 1.0 - confidence)
        weight = self.base_weight + pressure + self.persistence_gain * persistence
        tags = [
            make_tag(
                "training-pressure",
                {
                    "loss": loss,
                    "accuracy": accuracy,
                    "confidence": confidence,
                    "persistence": persistence,
                    "weight": weight,
                },
                "Attach per-item active/grok pressure inputs and result.",
                source_agent=source_agent,
                source_tool=source_tool,
                timestamp=stamp,
                action=action,
            )
        ]
        entry = history_entry(source_agent, source_tool, stamp, reason, action)
        if prior is not None:
            tags = prior.tags + tags
            history = prior.alteration_history + [entry]
        else:
            history = [entry]
        item = ItemPressure(
            item_id=item_id,
            loss=float(loss),
            accuracy=float(accuracy),
            confidence=float(confidence),
            persistence=persistence,
            weight=float(weight),
            updated_at=stamp,
            tags=tags,
            alteration_history=history,
        )
        self._items[item_id] = item
        return item

    def get(self, item_id: str) -> ItemPressure | None:
        return self._items.get(item_id)

    def weights(self) -> dict[str, float]:
        return {item_id: item.weight for item_id, item in self._items.items()}

    def to_list(self) -> list[dict[str, Any]]:
        return [item.to_dict() for item in self._items.values()]
