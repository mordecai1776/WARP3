# WARP3/projects/pop_growth_lab/lab/cost.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/cost.py
#  Used by   : lab/paths.py (State, step_from, better, frontier), lab/shapes.py (made), lab/path_run.py, tests.
#  Uses      : behemoth_eye/pairs/node_reading.py (active); torch.
#  Description:
#    WHAT A NETWORK COSTS, AND WHAT "BETTER" MEANS. The lab is not looking for a score close to some other score.
#    It is looking for what keeps getting MORE RIGHT with LESS: fewer weights in use, and less teaching work.
#      weights_in_use(net) - the weights its active nodes read with and answer with (what it costs to run);
#      work(weights, batches) - weights x batches: what it cost to teach that far (what it costs to make);
#      beats(a, b) - a is at least as right as b, uses no more weights and took no more work, and is strictly
#                    ahead in one of the three. Nothing counts as "the same": there is no allowance;
#      frontier(things) - those nothing beats: for what they cost, nothing is more right.
#  User intention (Andrew, 2026-11-27 17:31): "We are not looking for some close score we are looking for a
#    continuing better and more accurate score with less resources."
# ============================================================================
"""More right with less: the cost of a network, and which of two is ahead."""
from __future__ import annotations

from behemoth_eye.pairs.node_reading import active


def weights_in_use(net) -> int:
    """Intention: every weight an active node reads with (level 0 reads the whole input; a higher node reads the
    nodes below it is connected to) and answers with (one for each answer)."""
    model, total = net.model, 0
    for level in range(int(model.max_levels)):
        there = active(model, level)
        if not there:
            continue
        if level == 0:
            total += len(there) * int(model.level_zero.weight.shape[1])
        else:
            below = active(model, level - 1)
            total += int((model.connection_mask[level - 1][there][:, below] > 0.5).sum())
        total += len(there) * int(model.classifier.weight.shape[0])
    return total


def work(weights: int, batches: int) -> int:
    """Intention: what teaching cost - each batch moves every weight in use once."""
    return int(weights) * int(batches)


def beats(a, b) -> bool:
    """Intention: a is ahead of b - no less right, no more weights, no more work, and strictly ahead in one."""
    no_worse = a.right >= b.right and a.weights <= b.weights and a.spent <= b.spent
    return no_worse and (a.right > b.right or a.weights < b.weights or a.spent < b.spent)


class Cost:
    """Intention: one line of a table as something that can be ahead or beaten - what it is called, how right it
    is, the weights it uses, the work it took (a table's means, a made shape, a rule's end)."""

    def __init__(self, name, right: float, weights: float, spent: float) -> None:
        """Intention: hold the three numbers `beats` reads, and the name to say."""
        self.name, self.right, self.weights, self.spent = name, float(right), float(weights), float(spent)


def frontier(things: list) -> list:
    """Intention: those that nothing else beats, the cheapest to teach first."""
    return sorted((one for one in things if not any(beats(other, one) for other in things if other is not one)),
                  key=lambda one: (one.spent, one.weights, -one.right))
