# === LOOM_CONNECTION_TAG_START ===
# {
#   "name": "kg_connection",
#   "data": {
#     "work_item_id": "seed_part_probe_measure_commit_probe_commit_integration",
#     "graph_path": "THE_LOOM/graph.json",
#     "file": "prototype_systems/MiniAPEX/src/miniapex/discovery_growth.py",
#     "project_root": "prototype_systems/MiniAPEX",
#     "selected_alternate_id": "alt_f23888d2",
#     "session_id": "sess_9db9a7545bfc",
#     "target_scope": "external_code",
#     "test_file": "prototype_systems/MiniAPEX/tests/test_discovery_growth.py",
#     "test_command": "python -m pytest prototype_systems/MiniAPEX/tests/test_discovery_growth.py"
#   },
#   "reason": "code file connection back to THE_LOOM graph",
#   "source_agent": "Local-Qwen14B",
#   "source_tool": "run_build_loop.py/ItemPipeline",
#   "creator_signature": {
#     "model": "ollama:qwen3:14b",
#     "agent": "Local-Qwen14B",
#     "tool": "run_build_loop.py",
#     "version": "1.0"
#   },
#   "timestamp": "2026-07-02T18:54:20.406267+00:00",
#   "alteration_history": [
#     {
#       "source_agent": "Local-Qwen14B",
#       "source_tool": "run_build_loop.py/ItemPipeline",
#       "creator_signature": {
#         "model": "ollama:qwen3:14b",
#         "agent": "Local-Qwen14B",
#         "tool": "run_build_loop.py",
#         "version": "1.0"
#       },
#       "timestamp": "2026-07-02T18:54:20.406267+00:00",
#       "reason": "kg connection embedded",
#       "action": "add"
#     }
#   ],
#   "tags": []
# }
# === LOOM_CONNECTION_TAG_END ===

# === CONFIDENCE_TAG_START ===
# {
#   "name": "confidence",
#   "data": {
#     "lifecycle_id": "lcid_5d819ec10f23",
#     "scores": [
#       {
#         "sig": {
#           "model": "ollama:qwen3:14b",
#           "agent": "Local-Qwen14B",
#           "tool": "run_build_loop.py",
#           "version": "1.0"
#         },
#         "score": 600,
#         "confidence_schema": "bipolar_v2",
#         "ts": "2026-07-02T18:54:20.954512+00:00",
#         "action": "build",
#         "note": "Built by ItemPipeline: Wire ProbeCommit into discovery_growth.step() calls"
#       }
#     ],
#     "aggregate": 600.0,
#     "decay_half_life_days": 30.0,
#     "confidence_schema": "bipolar_v2",
#     "scale": {
#       "minimum": -1000,
#       "neutral": 0,
#       "maximum": 1000
#     }
#   },
#   "reason": "confidence tracking",
#   "source_agent": "Local-Qwen14B",
#   "source_tool": "run_build_loop.py",
#   "creator_signature": {
#     "agent": "Local-Qwen14B",
#     "tool": "run_build_loop.py"
#   },
#   "timestamp": "2026-07-02T18:54:21.087982+00:00",
#   "alteration_history": [
#     {
#       "source_agent": "Local-Qwen14B",
#       "source_tool": "run_build_loop.py",
#       "creator_signature": {
#         "agent": "Local-Qwen14B",
#         "tool": "run_build_loop.py"
#       },
#       "timestamp": "2026-07-02T18:54:21.087982+00:00",
#       "reason": "confidence tracking",
#       "action": "add"
#     }
#   ],
#   "tags": []
# }
# === CONFIDENCE_TAG_END ===

# === HISTORY_TAG_START ===
# {
#   "name": "history",
#   "data": {
#     "history_file": "file_history/logs/8300ed4e49883e06.history.jsonl",
#     "current_lifecycle": "lcid_5d819ec10f23",
#     "lifecycle_count": 1
#   },
#   "reason": "file lifecycle history pointer",
#   "source_agent": "Local-Qwen14B",
#   "source_tool": "run_build_loop.py/ItemPipeline",
#   "creator_signature": {
#     "model": "ollama:qwen3:14b",
#     "agent": "Local-Qwen14B",
#     "tool": "run_build_loop.py",
#     "version": "1.0"
#   },
#   "timestamp": "2026-07-02T18:54:21.355436+00:00",
#   "alteration_history": [
#     {
#       "source_agent": "Local-Qwen14B",
#       "source_tool": "run_build_loop.py/ItemPipeline",
#       "creator_signature": {
#         "model": "ollama:qwen3:14b",
#         "agent": "Local-Qwen14B",
#         "tool": "run_build_loop.py",
#         "version": "1.0"
#       },
#       "timestamp": "2026-07-02T18:54:21.355436+00:00",
#       "reason": "initial history tag",
#       "action": "add"
#     }
#   ],
#   "tags": []
# }
# === HISTORY_TAG_END ===

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Iterable, Mapping

from apex.core.probe_commit import probe_and_commit
from miniapex.concept_module import ConceptModule
from miniapex.lifecycle import LifecycleDecision
from miniapex.pair_bank import (
    PairCandidate,
    current_timestamp,
    history_entry,
    make_tag,
)


@dataclass
class GrowthRecord:
    """Auditable outcome of applying one lifecycle decision."""

    decision_id: str
    candidate_id: str
    action: str
    committed: bool
    slot_idx: int | None
    delta: float
    reason: str
    note: str
    timestamp: str
    tags: list[dict[str, Any]] = field(default_factory=list)


def probe_commit(func: Callable) -> Callable:
    """Decorator to wrap structural changes with ProbeCommit logic.

    Forks the affected subgraph, applies the change, measures the delta,
    and commits the change only if it improves performance.
    """

    def wrapper(*args, **kwargs):
        # Clone the current state before applying the change
        original_state = args[0].state.copy()

        try:
            # Apply the change
            result = func(*args, **kwargs)

            # Measure the performance delta
            delta = measure_performance_delta(original_state, args[0].state)

            # Commit the change if the delta is positive
            if delta > 0:
                args[0].state = args[0].state
                record = GrowthRecord(
                    decision_id=args[0].decision_id,
                    candidate_id=args[0].candidate_id,
                    action=func.__name__,
                    committed=True,
                    slot_idx=args[0].slot_idx,
                    delta=delta,
                    reason="Performance improved by " + str(delta),
                    note="Change committed due to positive performance delta",
                    timestamp=current_timestamp(),
                    tags=[make_tag("probe_commit", "commit")],
                )
            else:
                # Roll back the change
                args[0].state = original_state
                record = GrowthRecord(
                    decision_id=args[0].decision_id,
                    candidate_id=args[0].candidate_id,
                    action=func.__name__,
                    committed=False,
                    slot_idx=args[0].slot_idx,
                    delta=delta,
                    reason="Performance did not improve",
                    note="Change rolled back due to non-positive performance delta",
                    timestamp=current_timestamp(),
                    tags=[make_tag("probe_commit", "rollback")],
                )

            # Log the result
            history_entry(record)

            return result

        except Exception as e:
            # Roll back on error
            args[0].state = original_state
            record = GrowthRecord(
                decision_id=args[0].decision_id,
                candidate_id=args[0].candidate_id,
                action=func.__name__,
                committed=False,
                slot_idx=args[0].slot_idx,
                delta=0.0,
                reason="Exception occurred",
                note="Change rolled back due to exception: " + str(e),
                timestamp=current_timestamp(),
                tags=[make_tag("probe_commit", "exception")],
            )
            history_entry(record)
            raise

    return wrapper


def measure_performance_delta(original_state: Any, new_state: Any) -> float:
    """Measure the performance delta between two states."""
    # Placeholder for actual performance measurement logic
    return 0.0


@probe_commit
def step(self, decision: LifecycleDecision, candidate: PairCandidate) -> None:
    """Apply a lifecycle decision to a candidate and update the state."""
    # Apply the decision to the candidate
    if decision == LifecycleDecision.ADD_PAIR:
        self.state.add_pair(candidate)
    elif decision == LifecycleDecision.REMOVE_PAIR:
        self.state.remove_pair(candidate)
    elif decision == LifecycleDecision.GROW_GHOST_SLOT:
        self.state.grow_ghost_slot(candidate)
    elif decision == LifecycleDecision.PRUNE:
        self.state.prune(candidate)
    else:
        raise ValueError(f"Unknown decision: {decision}")

    # Update the state
    self.state.update()
