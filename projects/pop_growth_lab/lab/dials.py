# WARP3/projects/pop_growth_lab/lab/dials.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/dials.py
#  Used by   : lab/dial_run.py, tests.
#  Uses      : lab/tasks.py (Task); torch.
#  Description:
#    A RUNG THAT CAN BE TURNED. Between a task one node can do and one it cannot there is a point where it stops
#    being enough. A dial is a task with one number, its turn, from 0 to 1: at 0 it is a single line (one node's
#    work), at 1 it is the harder thing, and in between it is partly each - so the lab can find the turn at which
#    more than one node is first needed.
#      corner_opens  - a second line comes in from far away: at 0 it cuts nothing off, at 1 it makes a full corner.
#      lines_cross   - a growing share of the rows follow the crossed rule (XOR) and the rest the single line.
#  User intention (Andrew, 2026-11-27 14:21): "look how complex a thing needs to be to require more than a single
#    node and start from there"; 14:42: "then lets get it done".
# ============================================================================
"""Tasks with a turn from a single line to something one node cannot do."""
from __future__ import annotations

import torch

from .tasks import Task

WIDTH = 8  # fault: ok how wide the made-up inputs are; the rule reads the first two numbers, the rest is noise to ignore


def _corner_opens(turn: float):
    """Intention: class 1 where the first line says yes and the second does too; the second line stands where it
    cuts off half of `turn` of the rows - none at 0, half at 1 (a full corner)."""
    def rule(inputs):
        second = torch.quantile(inputs[:, 1], torch.tensor(float(turn) / 2)) if turn > 0 else inputs[:, 1].min() - 1
        return ((inputs[:, 0] > 0) & (inputs[:, 1] > second)).long()
    return rule


def _lines_cross(turn: float):
    """Intention: the rows furthest along a third number, a share `turn` of them, follow the crossed rule; the
    others follow the single line."""
    def rule(inputs):
        line = (inputs[:, 0] > 0).long()
        crossed = ((inputs[:, 0] > 0) == (inputs[:, 1] > 0)).long()
        if turn <= 0:
            return line
        chosen = inputs[:, 2] >= torch.quantile(inputs[:, 2], torch.tensor(1.0 - float(turn)))
        return torch.where(chosen, crossed, line)
    return rule


DIALS = {"corner_opens": _corner_opens, "lines_cross": _lines_cross}


def at(dial: str, turn: float) -> Task:
    """Intention: the dial's task at this turn. A dial named "eye:<rank>" is one of the Eye's own pairs, cut
    down by the turn (lab/eye_rungs.py)."""
    if dial.endswith("/concept"):
        from .modalities import as_concept
        return as_concept(at(dial.rsplit("/", 1)[0], turn))
    if dial.startswith("eye:"):
        from .eye_rungs import eye_rung
        return eye_rung(int(dial.split(":")[1]), float(turn))
    return Task(f"{dial}@{turn:.3f}", WIDTH, 2, DIALS[dial](float(turn)))
