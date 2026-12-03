# WARP3/projects/behemoth_eye/eye/tensegrity/influence.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tensegrity/influence.py
#  Used by   : tensegrity/trainer.py.
#  Uses      : torch, tensegrity/simulated.py (the tables worked out on
#              copies of the weights, checked against one real unit).
#  Description:
#    How much everything changes everything. For each unit (one example, or
#    a group of examples trained together), from the checkpoint: train it a
#    number of times (as a weight), measure the change in loss on every
#    example — and on every watched example, never trained on — and go
#    back. The rows of the table are the units, the columns
#    the examples; a negative number is a pull toward being right.
#    Whether the pattern is clear is read from the tables themselves: each
#    table divided by its count is what one train does; when that stops
#    becoming more alike from one count to the next, the pattern has shown
#    itself.
#  User intention (Andrew, 2026-09-19): "it will take that data and see how
#    much everything changes everything" — "until it gets a clear pattern of
#    what and how what pulls what".
# ============================================================================
"""Measuring what pulls what."""
from __future__ import annotations

import torch

from .trainable import TrainingBudgetExpired


def measure(trainable, base, units: list, count: int) -> tuple:
    """The change from training each unit `count` times, each from the checkpoint.

    Intention: two tables — on every example of the set, and on every
    watched example (never trained on) — so what a training does to the
    whole is measured, not only to what it was taught.
    """
    trainable.restore(base)
    start, watched_start = trainable.losses(), trainable.watched_losses()
    worked = _worked_out(trainable, base, units, count, start, watched_start)
    if worked is not None:
        return worked
    rows, watched = [], []
    for unit in units:
        trainable.restore(base)
        trainable.train(unit, [float(count)] * len(unit))
        rows.append(trainable.losses() - start)
        watched.append(trainable.watched_losses() - watched_start)
    trainable.restore(base)
    return torch.stack(rows), torch.stack(watched)


def _worked_out(trainable, base, units: list, count: int, start: torch.Tensor, watched_start: torch.Tensor):
    """The tables worked out on copies of the weights, when one unit trained for real agrees; else None.

    Intention (Andrew, 2026-11-08: "use the best of everything"; tensegrity/simulated.py): the same
    numbers without restoring the pair for every unit. Each call checks a different unit for real,
    so over a round every kind of unit is checked; one that does not agree sends the whole table
    the real way.
    """
    from .simulated import agree, simulated
    if not units or not hasattr(trainable, "inputs"):
        return None
    try:
        rows, watched = simulated(trainable, units, count, start, watched_start)
    except TrainingBudgetExpired:
        raise
    except Exception:  # fault: ok - a pair the copy cannot step is measured the real way
        return None
    turn = int(getattr(trainable, "checked", 0))
    trainable.checked = turn + 1
    u = turn % len(units)
    trainable.restore(base)
    trainable.train(units[u], [float(count)] * len(units[u]))
    real, real_watched = trainable.losses() - start, trainable.watched_losses() - watched_start
    trainable.restore(base)
    if not (agree(rows[u], real) and agree(watched[u], real_watched)):
        trainable.worked_out_missed = int(getattr(trainable, "worked_out_missed", 0)) + 1
        return None
    rows[u], watched[u] = real, real_watched
    trainable.worked_out = int(getattr(trainable, "worked_out", 0)) + 1
    return rows, watched


def alike(a: torch.Tensor, b: torch.Tensor) -> float:
    """Intention: how alike two tables are, -1 to 1 (cosine of the whole table)."""
    a, b = a.reshape(-1), b.reshape(-1)
    size = float(a.norm() * b.norm())
    return float((a * b).sum()) / size if size > 0 else 1.0


def clear(likeness: list) -> bool:
    """The pattern is clear once one-train tables stop becoming more alike.

    Intention: likeness is between each count's per-train table and the one
    before. While it keeps rising, more counts still sharpen the picture;
    when it stops rising (or is already the same table), they no longer do.
    """
    if likeness and likeness[-1] >= 1.0 - 1e-9:
        return True
    return len(likeness) >= 2 and likeness[-1] <= likeness[-2]
