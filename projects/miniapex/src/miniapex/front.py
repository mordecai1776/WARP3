# prototype_systems/MiniAPEX/src/miniapex/front.py
# path: prototype_systems/MiniAPEX/src/miniapex/front.py
# used-by: DiscoveryMonitor, PairCandidateManager
# uses: PopUpGraph, EMA, HiddenBank
# intention: Monitor concept uncertainty using EMA and flag persistently uncertain concepts as PairCandidate records in hidden_bank.
# description: DiscoveryFront is responsible for monitoring and flagging uncertain concepts using PopUpGraph for uncertainty tracking.

# === LOOM_CONNECTION_TAG_START ===
# {
#   "name": "kg_connection",
#   "data": {
#     "work_item_id": "seed_part_discovery_front_cofiring_front_popupgraph_verify",
#     "graph_path": "THE_LOOM/graph.json",
#     "file": "prototype_systems/MiniAPEX/src/miniapex/front.py",
#     "project_root": "prototype_systems/MiniAPEX",
#     "selected_alternate_id": "alt_77e3ac36",
#     "session_id": "sess_44973cb9502b",
#     "target_scope": "external_code",
#     "test_file": "prototype_systems/MiniAPEX/tests",
#     "test_command": "python -m pytest prototype_systems/MiniAPEX/tests"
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
#   "timestamp": "2026-07-02T03:48:19.378819+00:00",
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
#       "timestamp": "2026-07-02T03:48:19.378819+00:00",
#       "reason": "kg connection embedded",
#       "action": "add"
#     }
#   ],
#   "tags": []
# }
# === LOOM_CONNECTION_TAG_END ===

# === HISTORY_TAG_START ===
# {
#   "name": "history",
#   "data": {
#     "history_file": "file_history/logs/2fa75e7ef7ab03bb.history.jsonl",
#     "current_lifecycle": "lcid_0dd91ae47770",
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
#   "timestamp": "2026-07-02T03:48:19.423180+00:00",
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
#       "timestamp": "2026-07-02T03:48:19.423180+00:00",
#       "reason": "initial history tag",
#       "action": "add"
#     }
#   ],
#   "tags": []
# }
# === HISTORY_TAG_END ===

from PopUpGraph import PopUpGraph
from EMA import EMA
from HiddenBank import HiddenBank

class DiscoveryFront:
    def __init__(self, config):
        self.config = config
        self.ema = EMA(config.ema_window)
        self.hidden_bank = HiddenBank(config.hidden_bank_size)
        self.model = PopUpGraph(config.model_dim, config.hidden_dim)

    def process_concept(self, concept):
        # Track uncertainty using EMA
        uncertainty = self.model.forward(concept)
        self.ema.update(uncertainty)

        # Check if uncertainty is persistently high
        if self.ema.get_average() > self.config.uncertainty_threshold:
            # Flag as PairCandidate
            self.hidden_bank.add(PairCandidate(concept, uncertainty))

    def get_pair_candidates(self):
        return self.hidden_bank.get_all()

    def reset(self):
        self.ema.reset()
        self.hidden_bank.clear()

# === CONFIDENCE_TAG_START ===
# {
#   "name": "confidence",
#   "data": {
#     "lifecycle_id": "lcid_0dd91ae47770",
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
#         "ts": "2026-06-30T04:56:50.643390+00:00",
#         "action": "build",
#         "note": "Built by ItemPipeline: Patch InputRouter"
#       },
#       {
#         "sig": {
#           "model": "ollama:qwen3:14b",
#           "agent": "Local-Qwen14B",
#           "tool": "run_build_loop.py",
#           "version": "1.0"
#         },
#         "score": 600,
#         "confidence_schema": "bipolar_v2",
#         "ts": "2026-07-02T03:48:19.385155+00:00",
#         "action": "build",
#         "note": "Built by ItemPipeline: Verify/patch DiscoveryFront uses PopUpGraph (front.py)"
#       }
#     ],
#     "ts": "2026-06-30T04:56:50.643390+00:00",
#     "aggregate": 600.0
#   },
#   "timestamp": "2026-07-02T03:48:19.410933+00:00",
#   "alteration_history": [
#     {
#       "source_agent": "Local-Qwen14B",
#       "source_tool": "run_build_loop.py",
#       "timestamp": "2026-07-02T03:48:19.410933+00:00",
#       "reason": "score: build",
#       "action": "merge"
#     }
#   ]
# }
# === CONFIDENCE_TAG_END ===
