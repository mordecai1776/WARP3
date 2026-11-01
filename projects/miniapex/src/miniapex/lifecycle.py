# Path: APEX/MiniAPEX/src/miniapex/lifecycle.py
#
# Used by: future self-training/token lifecycle code
#
# Description:
#   Lightweight lifecycle decision records for PairCandidate objects. This is
#   the first concrete layer for promote/merge/discard/watch decisions; it does
#   not yet train token networks or mutate pair banks.

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from miniapex.pair_bank import PairCandidate, current_timestamp, history_entry, make_tag


ALLOWED_LIFECYCLE_ACTIONS = {"promote", "merge", "discard", "watch"}


@dataclass
class LifecycleDecision:
    id: str
    candidate_id: str
    action: str
    reason: str
    status: str
    timestamp: str
    tags: list[dict[str, Any]] = field(default_factory=list)
    alteration_history: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class TokenLifecycle:
    """Decision records for candidate pair promotion, merge, discard, or watch."""

    def __init__(self) -> None:
        self.decisions: list[LifecycleDecision] = []

    def record(
        self,
        candidate: PairCandidate,
        *,
        action: str,
        reason: str,
        tags: list[dict[str, Any]] | None = None,
        timestamp: str | None = None,
        source_agent: str = "MiniAPEX",
        source_tool: str = "TokenLifecycle",
    ) -> LifecycleDecision:
        if action not in ALLOWED_LIFECYCLE_ACTIONS:
            raise ValueError(f"unsupported lifecycle action: {action!r}")
        stamp = timestamp or current_timestamp()
        decision_id = f"lifecycle:{candidate.id}:{len(self.decisions)}"
        status = "candidate_" + action
        decision_tags = list(tags or [])
        decision_tags.append(
            make_tag(
                "candidate-score",
                {"candidate_id": candidate.id, "score": candidate.score},
                "Attach the candidate score at lifecycle decision time.",
                source_agent=source_agent,
                source_tool=source_tool,
                timestamp=stamp,
            )
        )
        decision = LifecycleDecision(
            id=decision_id,
            candidate_id=candidate.id,
            action=action,
            reason=reason,
            status=status,
            timestamp=stamp,
            tags=decision_tags,
            alteration_history=[
                history_entry(source_agent, source_tool, stamp, reason, action)
            ],
        )
        self.decisions.append(decision)
        return decision

    def to_list(self) -> list[dict[str, Any]]:
        return [decision.to_dict() for decision in self.decisions]
