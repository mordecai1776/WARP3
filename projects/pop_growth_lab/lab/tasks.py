# WARP3/projects/pop_growth_lab/lab/tasks.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/tasks.py
#  Used by   : lab/stuck.py, lab/measure.py, lab/run.py, tests.
#  Uses      : torch.
#  Description:
#    THE TASKS THE WAYS ARE TRIED ON. Each task makes batches (inputs, a spread over the classes) from a seed, so
#    every way sees the very same batches. Each is a thing one node cannot do and a node on the next level can:
#    two halves of the input that must be combined (both_halves), a class that is the middle of a line (middle),
#    and a class set by how far from the centre a point is (rings).
#  User intention (Andrew, 2026-11-27 00:50): "a project where we can test as many ideas as we can".
# ============================================================================
"""Tasks that need a node on the next level, made the same every time from a seed."""
from __future__ import annotations

import torch


class Task:
    """Intention: one task - its name, how wide its inputs are, how many classes, and its rule."""

    def __init__(self, name: str, width: int, classes: int, rule) -> None:
        """Intention: the rule turns inputs into the class each belongs to."""
        self.name, self.width, self.classes, self.rule = name, int(width), int(classes), rule

    def batch(self, rows: int, seed: int) -> tuple:
        """Intention: (inputs, spread) - the same for the same seed, whoever asks."""
        draw = torch.Generator().manual_seed(int(seed))
        inputs = torch.randn(int(rows), self.width, generator=draw)
        spread = torch.nn.functional.one_hot(self.rule(inputs), self.classes).float()
        return inputs, spread


def _both_halves(inputs):
    """Intention: class 1 when the two halves of the input agree in sign of their sums, else 0 (an XOR of halves)."""
    half = inputs.size(1) // 2
    return ((inputs[:, :half].sum(1) > 0) == (inputs[:, half:].sum(1) > 0)).long()


def _middle(inputs):
    """Intention: class 1 when the first number is near nought, class 0 out on either side."""
    return (inputs[:, 0].abs() < inputs[:, 0].abs().median()).long()


def _rings(inputs):
    """Intention: three classes by how far the point is from the centre, a third of the points in each."""
    far = inputs.norm(dim=1)
    cuts = torch.quantile(far, torch.tensor([1 / 3, 2 / 3]))
    return (far > cuts[0]).long() + (far > cuts[1]).long()


TASKS = (Task("both_halves", 16, 2, _both_halves), Task("middle", 16, 2, _middle), Task("rings", 16, 3, _rings))


# ---- the ladder: tasks in rising order of what they ask of a network -------------------------------------------
# Intention (Andrew, 2026-11-27 14:21): "look how complex a thing needs to be to require more than a single node
# and start from there." Each rung asks a little more than the one before: one line a single node can draw; then
# things no single line can do.

def _one_line(inputs):
    """Intention: class by which side of one line the point is on - what one node can do."""
    return (inputs[:, 0] + inputs[:, 1] > 0).long()


def _corner(inputs):
    """Intention: class 1 only where two lines both say yes (a corner) - two lines, joined by AND."""
    return ((inputs[:, 0] > 0) & (inputs[:, 1] > 0)).long()


def _band(inputs):
    """Intention: class 1 between two lines that run side by side (a band) - the same direction read twice."""
    return (inputs[:, 0].abs() < inputs[:, 0].abs().median()).long()


def _crossed(inputs):
    """Intention: class 1 where two lines agree (opposite corners) - XOR, which no one line gets right."""
    return ((inputs[:, 0] > 0) == (inputs[:, 1] > 0)).long()


def _three_slices(inputs):
    """Intention: three classes by the direction of the point round the centre, a third of the circle each."""
    angle = torch.atan2(inputs[:, 1], inputs[:, 0])
    return ((angle + torch.pi) / (2 * torch.pi / 3)).long().clamp(max=2)


LADDER = (Task("1_one_line", 8, 2, _one_line), Task("2_corner", 8, 2, _corner), Task("3_band", 8, 2, _band),
          Task("4_crossed", 8, 2, _crossed), Task("5_three_slices", 8, 3, _three_slices), Task("6_rings", 8, 3, _rings))


# ---- harder rungs (Andrew, 2026-11-27 15:13: "do them all") ------------------------------------------------------

def _five_slices(inputs):
    """Intention: five classes by the direction of the point round the centre."""
    angle = torch.atan2(inputs[:, 1], inputs[:, 0])
    return ((angle + torch.pi) / (2 * torch.pi / 5)).long().clamp(max=4)


def _noisy_corner(inputs):
    """Intention: the corner, with the answer wrong for the rows whose last number is furthest out (about a tenth) -
    labels that cannot all be learned."""
    right = ((inputs[:, 0] > 0) & (inputs[:, 1] > 0)).long()
    wrong = inputs[:, -1].abs() > torch.quantile(inputs[:, -1].abs(), torch.tensor(0.9))
    return torch.where(wrong, 1 - right, right)


HARDER = (Task("7_five_slices", 8, 5, _five_slices), Task("8_noisy_corner", 8, 2, _noisy_corner),
          Task("9_hidden_corner", 64, 2, _corner))   # the corner's two numbers among sixty-two that say nothing

