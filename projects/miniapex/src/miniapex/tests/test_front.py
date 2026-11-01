# === LOOM_CONNECTION_TAG_START ===
# {
#   "name": "kg_connection",
#   "data": {
#     "work_item_id": "test_seed_part_popup_graph_every_subnet_input_router_popup",
#     "graph_path": "THE_LOOM/graph.json",
#     "file": "prototype_systems/MiniAPEX/src/miniapex/tests/test_front.py",
#     "project_root": "prototype_systems/MiniAPEX",
#     "selected_alternate_id": "alt_8d3878c0",
#     "session_id": "sess_36e30358d23a",
#     "target_scope": "external_code",
#     "test_file": "prototype_systems/MiniAPEX/src/miniapex/tests/test_front.py",
#     "test_command": "python -m pytest prototype_systems/MiniAPEX/src/miniapex/tests/test_front.py"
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
#   "timestamp": "2026-07-01T19:11:10.798118+00:00",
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
#       "timestamp": "2026-07-01T19:11:10.798118+00:00",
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
#     "lifecycle_id": "lcid_8f67c7589d4b",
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
#         "ts": "2026-07-01T19:11:10.801872+00:00",
#         "action": "build",
#         "note": "Built by ItemPipeline: Test for Patch InputRouter to use make_block instead of nn.L"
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
#   "timestamp": "2026-07-01T19:11:10.835179+00:00",
#   "alteration_history": [
#     {
#       "source_agent": "Local-Qwen14B",
#       "source_tool": "run_build_loop.py",
#       "creator_signature": {
#         "agent": "Local-Qwen14B",
#         "tool": "run_build_loop.py"
#       },
#       "timestamp": "2026-07-01T19:11:10.835179+00:00",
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
#     "history_file": "file_history/logs/2db94e81a8ba9162.history.jsonl",
#     "current_lifecycle": "lcid_8f67c7589d4b",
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
#   "timestamp": "2026-07-01T19:11:10.867478+00:00",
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
#       "timestamp": "2026-07-01T19:11:10.867478+00:00",
#       "reason": "initial history tag",
#       "action": "add"
#     }
#   ],
#   "tags": []
# }
# === HISTORY_TAG_END ===

from __future__ import annotations

import sys
from pathlib import Path

import torch
from torch import nn


SRC = Path(__file__).resolve().parents[2]
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from miniapex import front


class _RecordedBlock(nn.Module):
    def __init__(self, dim: int) -> None:
        super().__init__()
        self.dim = dim

    def forward(self, value: torch.Tensor) -> torch.Tensor:
        return torch.zeros_like(value)


def test_input_router_uses_make_block_instead_of_nn_linear(monkeypatch):
    calls = []

    def make_block(kind, in_dim, out_dim, **kwargs):
        calls.append((kind, in_dim, out_dim, kwargs))
        return _RecordedBlock(out_dim)

    monkeypatch.setattr(front, "make_block", make_block)

    router = front.InputRouter(4, node_bank=12, levels=3)
    result = router(torch.randn(2, 4))

    assert calls == [
        ("input_router", 4, 4, {"node_bank": 12, "levels": 3})
    ]
    assert not any(
        isinstance(module, nn.Linear)
        for module in router.modules()
    )
