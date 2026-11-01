# WARP2/projects/behemoth_eye/eye/synthetic/__init__.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/synthetic/__init__.py
#  Used by   : eye/eye.py (train_set, learn_raw, made_from, tokens held by
#              synthetic pairs), eye/keeping.py, eye/tests.
#  Uses      : synthetic/making.py, synthetic/converging.py.
#  Description:
#    Synthetic data for small sets: variations of a raw example (what it
#    is), void and near misses (what it is not). And when a tag-token held
#    by a synthetic pair has converged into a concept (converging.py).
#  User intention (Andrew, 2026-09-19): "use synthetic data"; raw concept
#    training is "one raw example + synthetic", as in SINGLE_POINT_OF_TRUTH.
# ============================================================================
"""Synthetic data."""
from __future__ import annotations

from .converging import Convergence, agreement
from .making import near_miss, synthetic_set, variation, void

__all__ = ["Convergence", "agreement", "near_miss", "synthetic_set", "variation", "void"]
