# Path: APEX/UHE/src/uhe/primitives/adaptive_best.py
#
# Used by: uhe/config.py (default_config)
# Uses:    APEX/Adaptive layers by attention/profiles/all-analysis-v2/trials.json
#
# Description:
#   Reads the best completed pop_up_graph training hyperparameters from the
#   Adaptive Layers sweep profile and returns them for use as UHE defaults.
#
#   The Adaptive Layers sweep is the authoritative source for PopUpGraph
#   training settings — its trial runner has already searched the space.
#   UHE must not re-invent those values or expose them as user-tunable knobs.
#
# User intention:
#   ADAPTIVE: if Adaptive Layers continues to run and finds better configs,
#     UHE automatically picks them up on next launch — no manual update needed.
#   CLEAN: a single function owns the coupling between the two projects.
#     Nothing else in UHE references the Adaptive Layers file system.
#   Fallback values are the known best as of trial #47 (score=0.8096) so the
#   system works even in portable environments where the AL project is absent.

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

# ── Fallback constants (Adaptive Layers all-analysis-v2, trial #47) ──────────
# pop_up_graph, score=0.8096, datasets=mnist+svhn
# Source: APEX/Adaptive layers by attention/profiles/all-analysis-v2/trials.json
_FALLBACK_LR        = 0.003222616868984284
_FALLBACK_MIN_LR    = 9.272982254970103e-05
_FALLBACK_WD        = 1.3784494125033315e-05
_FALLBACK_OPTIMIZER = "adamw"
_FALLBACK_SCHEDULER = "none"
_FALLBACK_DROPOUT   = 0.17701166706289523


class AdaptiveBestParams(NamedTuple):
    """Best training hyperparameters for the PopUpGraph backbone."""
    learning_rate:     float
    min_learning_rate: float
    weight_decay:      float
    optimizer:         str
    scheduler:         str
    dropout:           float
    source_trial_id:   int   # 0 = fallback
    source_score:      float # 0.0 = fallback


def get_best_params() -> AdaptiveBestParams:
    """Return the best PopUpGraph training hyperparameters.

    Searches the Adaptive Layers sweep profile for the highest-scoring
    completed pop_up_graph trial and returns its training config.
    Falls back to hardcoded values (trial #47, score=0.8096) if the
    profile file is not accessible.

    Intention: the caller (config.py default_config) never needs to know
    whether the values came from a live file or the fallback — the contract
    is just "give me the best known params".
    """
    # Navigate from this file up to APEX/ then across to Adaptive Layers.
    # APEX/UHE/src/uhe/primitives/adaptive_best.py → up 5 levels → APEX/
    _here    = Path(__file__).resolve()
    _apex    = _here.parent.parent.parent.parent.parent
    _trials  = (
        _apex
        / "adaptive_layers_by_attention"
        / "profiles"
        / "all-analysis-v2"
        / "trials.json"
    )

    if _trials.exists():
        try:
            return _read_best_from_trials(_trials)
        except Exception:
            pass  # Any parse / key error → fall through to fallback

    return AdaptiveBestParams(
        learning_rate     = _FALLBACK_LR,
        min_learning_rate = _FALLBACK_MIN_LR,
        weight_decay      = _FALLBACK_WD,
        optimizer         = _FALLBACK_OPTIMIZER,
        scheduler         = _FALLBACK_SCHEDULER,
        dropout           = _FALLBACK_DROPOUT,
        source_trial_id   = 47,
        source_score      = 0.8096,
    )


def _read_best_from_trials(path: Path) -> AdaptiveBestParams:
    """Parse trials.json and return params from the best pop_up_graph trial."""
    import json

    with open(path, encoding="utf-8") as fh:
        trials = json.load(fh)

    completed = [
        t for t in trials
        if t.get("model_family") == "pop_up_graph"
        and t.get("status") == "completed"
        and t.get("score") is not None
    ]
    if not completed:
        raise ValueError("No completed pop_up_graph trials found.")

    best = max(completed, key=lambda t: t["score"])
    p    = best["params"]

    return AdaptiveBestParams(
        learning_rate     = float(p["learning_rate"]),
        min_learning_rate = float(p["min_learning_rate"]),
        weight_decay      = float(p["weight_decay"]),
        optimizer         = str(p["optimizer"]),
        scheduler         = str(p["scheduler"]),
        dropout           = float(p["dropout"]),
        source_trial_id   = int(best["trial_id"]),
        source_score      = float(best["score"]),
    )
