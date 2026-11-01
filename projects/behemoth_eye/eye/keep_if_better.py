# WARP2/projects/behemoth_eye/eye/keep_if_better.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/keep_if_better.py
#  Used by   : projects/behemoth_eye/eye/eye.py (Eye.train_set, Eye.block_set),
#              projects/behemoth_eye/eye/warp_eye.py (the master's pass and
#              practice in WarpEye.train_pending),
#              projects/behemoth_eye/eye/tests/test_training_is_kept_only_if_held_out_holds.py.
#  Uses      : copy (the pair's networks, held in memory for one training).
#  Description:
#    A training is kept only when what it does to pieces it was never trained
#    on does not fall by more than that reading's own noise. Before it, the
#    pair's networks are copied in memory; after it, if the held-back share
#    fell past the noise, the copy is put back, and the turn says so.
#    The noise of a share right on n held-back rows is its standard error,
#    sqrt(p(1 - p) / n), read from the reading itself (p smoothed by one half
#    a row each way, so a share of 0 or 1 still has a width) — a temperature,
#    not a fixed bar. A reading with no measured noise keeps the training.
#  User intention (Andrew, 2026-11-01): "If there is no improvement from
#    training there is a problem. It means we need better training." The
#    area held_out_delta: "Measure what a proposed pair actually changed
#    against data it was not trained on, and let that measurement — not the
#    training loss ... — decide."
# ============================================================================
"""Keep a training only if the held-back pieces do not get worse."""
from __future__ import annotations

import copy
import logging
import math

_LOG = logging.getLogger(__name__)


def share_noise(share, rows) -> float | None:
    """The standard error of a share right read on `rows` held-back rows, or None when it cannot be read."""
    try:
        n = int(rows)
        p = float(share)
    except (TypeError, ValueError):
        return None
    if n < 1 or p != p:
        return None
    p = (p * n + 0.5) / (n + 1.0)
    return math.sqrt(p * (1.0 - p) / n)


def worse(before, after, noise) -> bool:
    """Whether `after` fell below `before` by more than `noise` (unread on either side, or no noise: not worse)."""
    if not isinstance(before, (int, float)) or not isinstance(after, (int, float)) or noise is None:
        return False
    return float(after) < float(before) - float(noise)


def snapshot(pair):
    """The pair's networks and share copied in memory, or None when they cannot be copied (the training is then kept)."""
    try:
        return {name: copy.deepcopy(getattr(pair, name)) for name in ("normal", "inverse", "share", "seen")
                if hasattr(pair, name)}
    except Exception as exc:  # noqa: BLE001 — a copy that fails only means this training cannot be undone
        _LOG.warning("keep_if_better snapshot: %s: %s", type(exc).__name__, exc)
        return None


def restore(pair, kept) -> bool:
    """The copied state put back into the same pair (and the same network objects); whether it was."""
    if not kept:
        return False
    try:
        for name, value in kept.items():
            here = getattr(pair, name, None)
            if name in ("normal", "inverse") and here is not None and hasattr(here, "__dict__"):
                # Intention: the network objects stay the ones everything else holds; only what is in them goes back.
                vars(here).clear()
                vars(here).update(vars(copy.deepcopy(value)))
            else:
                setattr(pair, name, copy.deepcopy(value))
        return True
    except Exception as exc:  # noqa: BLE001
        _LOG.warning("keep_if_better restore: %s: %s", type(exc).__name__, exc)
        return False
