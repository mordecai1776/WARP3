# Path: APEX/MiniAPEX/src/miniapex/pair_bank.py
#
# Used by: front.py
#
# Description:
#   Lightweight records for hidden/synthetic pair candidates discovered by the
#   MiniAPEX front. This is not the full learned pair bank yet; it is the
#   tagged, timestamped candidate layer that later training/token lifecycle code
#   can promote, merge, or reject.

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


def current_timestamp() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def history_entry(source_agent: str, source_tool: str, timestamp: str, reason: str, action: str) -> dict[str, str]:
    return {
        "source_agent": source_agent,
        "source_tool": source_tool,
        "timestamp": timestamp,
        "reason": reason,
        "action": action,
    }


def make_tag(
    name: str,
    data: Any,
    reason: str,
    *,
    source_agent: str = "MiniAPEX",
    source_tool: str = "DiscoveryFront",
    timestamp: str | None = None,
    action: str = "add",
) -> dict[str, Any]:
    stamp = timestamp or current_timestamp()
    return {
        "name": name,
        "data": data,
        "reason": reason,
        "source_agent": source_agent,
        "source_tool": source_tool,
        "timestamp": stamp,
        "alteration_history": [
            history_entry(source_agent, source_tool, stamp, reason, action)
        ],
    }


@dataclass
class PairCandidate:
    id: str
    kind: str
    source: str
    index: int
    score: float
    reason: str
    status: str
    created_at: str
    updated_at: str
    tags: list[dict[str, Any]] = field(default_factory=list)
    alteration_history: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class PairBank:
    """Tagged candidate records for one pair kind, such as hidden or synthetic."""

    def __init__(self, kind: str) -> None:
        self.kind = kind
        self._items: dict[str, PairCandidate] = {}

    def __len__(self) -> int:
        return len(self._items)

    def _candidate_id(self, source: str, index: int) -> str:
        return f"{self.kind}:{source}:{index}"

    def upsert(
        self,
        *,
        source: str,
        index: int,
        score: float,
        reason: str,
        tags: list[dict[str, Any]] | None = None,
        timestamp: str | None = None,
        source_agent: str = "MiniAPEX",
        source_tool: str = "PairBank",
    ) -> PairCandidate:
        stamp = timestamp or current_timestamp()
        candidate_id = self._candidate_id(source, index)
        action = "update" if candidate_id in self._items else "add"
        entry = history_entry(source_agent, source_tool, stamp, reason, action)
        if candidate_id not in self._items:
            self._items[candidate_id] = PairCandidate(
                id=candidate_id,
                kind=self.kind,
                source=source,
                index=index,
                score=float(score),
                reason=reason,
                status="candidate",
                created_at=stamp,
                updated_at=stamp,
                alteration_history=[entry],
            )
        else:
            item = self._items[candidate_id]
            item.score = float(score)
            item.reason = reason
            item.updated_at = stamp
            item.alteration_history.append(entry)

        item = self._items[candidate_id]
        for tag in tags or []:
            if tag not in item.tags:
                item.tags.append(tag)
        return item

    def get(self, candidate_id: str) -> PairCandidate | None:
        return self._items.get(candidate_id)

    def items(self) -> list[PairCandidate]:
        return list(self._items.values())

    def to_list(self) -> list[dict[str, Any]]:
        return [item.to_dict() for item in self.items()]
