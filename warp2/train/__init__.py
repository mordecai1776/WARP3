# WARP2/warp2/train/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/__init__.py
#  Used by   : warp2/run.py, callers.
#  Uses      : warp2.train.*
#  Description:
#    Package entrypoint for training, LoRA management, and practice generation.
#  User intention (Andrew):
#    Everything trainable when proven examples exist.
# ============================================================================
from __future__ import annotations

from warp2.train.dataset import GroundTruthSynthesizer
from warp2.train.evaluator import BENCHMARK_TASKS, BenchmarkEvaluator
from warp2.train.finetune import LoRATrainer
from warp2.train.lora import CheckpointManager, inject_lora
from warp2.train.projects import (
    create_model_spec,
    generate_project_from_failure,
    register_candidate_model,
    validate_project_spec,
)
from warp2.train.runner import TrainingRunner
from warp2.train.adaptive_budget import budget_share, gain_per_second, rank_budgets
from warp2.train.skills import cookbook_skill_spec, net_token_skill_spec, prepare_skill_dataset

__all__ = [
    "BENCHMARK_TASKS",
    "BenchmarkEvaluator",
    "CheckpointManager",
    "GroundTruthSynthesizer",
    "LoRATrainer",
    "TrainingRunner",
    "budget_share",
    "gain_per_second",
    "rank_budgets",
    "cookbook_skill_spec",
    "create_model_spec",
    "generate_project_from_failure",
    "inject_lora",
    "net_token_skill_spec",
    "prepare_skill_dataset",
    "register_candidate_model",
    "validate_project_spec",
]
