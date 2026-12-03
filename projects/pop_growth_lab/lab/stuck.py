# WARP3/projects/pop_growth_lab/lab/stuck.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/stuck.py
#  Used by   : lab/run.py, tests.
#  Uses      : behemoth_eye/pairs/pop_net.py (PopNet - the Eye's own network), lab/tasks.py; stdlib copy, time.
#  Description:
#    A REAL POP NETWORK TAUGHT UNTIL IT STOPS GETTING BETTER. The network is the Eye's own (PopNet, a vector
#    front), taught the task batch after batch, growing by itself as the Eye's networks do. It is stuck when the loss over the latest stretch
#    of batches is no lower than over the stretch before (the stretch is as long as the probe holds batches) and no node has come or gone for two stretches.
#    What it is then is kept once (`kept`), and `again` gives a new copy of that very network to each way.
#  User intention (Andrew, 2026-11-27 00:50): the ideas are tested on the Eye's real networks.
# ============================================================================
"""The Eye's own network brought to the point where it would grow, and kept so every way starts the same."""
from __future__ import annotations

import copy
import time

from behemoth_eye.pairs.fronts import VECTOR
from behemoth_eye.pairs.pop_net import PopNet

ROWS = 256  # fault: ok rows in a batch of the lab's own made-up tasks; the Eye's batches are whatever its lessons are


def batch_seed(seed: int, number: int) -> int:
    """Intention: the seed of a run's batch by its number - the same for every way."""
    return int(seed) * 1_000_003 + int(number)


class Stuck:
    """Intention: one network at its stuck point - what it is, how many batches it took, and its loss there."""

    def __init__(self, task, seed: int, seconds: float, device: str = "", one_node: bool = False) -> None:
        """Intention: taught until stuck or the time given is up (then it is said it was not stuck)."""
        self.task, self.seed, self.device = task, int(seed), device
        # a concept task brings its own network - the Eye's concept pair (lab/modalities.py); plain rows get a
        # plain pop network
        net = (task.network(f"lab_{task.name}_{seed}", device) if hasattr(task, "network")
               else PopNet(f"lab_{task.name}_{seed}", task.classes, kind=VECTOR, device=device, width=task.width))
        # Intention (Andrew 2026-11-27 14:21: start from what one node cannot do): with one_node the network is held
        # at the one node it is born with - no growth and none of its own removals - so what it reaches is what a
        # single node can do on this task.
        self.one_node = bool(one_node)
        if self.one_node:
            net.growth_held = True
            net._offer_removals = lambda: None
        # the network grows by itself while it is taught, as the Eye's do, so it has its own nodes before a way adds one
        began, losses, grew_at, self.reached = time.monotonic(), [], 0, False
        while time.monotonic() - began < seconds:
            inputs, spread = task.batch(ROWS, batch_seed(seed, len(losses)))
            nodes = net.nodes()
            losses.append(float(net.learn(inputs.to(net.device), spread.to(net.device))["loss"]))
            grew_at = len(losses) if net.nodes() != nodes else grew_at
            stretch = max(len(net.probe), 1)
            settled = len(losses) - grew_at >= 2 * stretch          # no node came or went for two stretches
            # the network's own rule grows a node when an epoch ends no better than the one before; it cannot have
            # been asked that until two of its epochs have ended (seen in the first runs: called stuck after 32
            # batches, one node, before its first epoch - so every idea was tried on a network of one node)
            own_rule_asked = net.epoch > 2  # fault: ok two ended epochs is the least the network's own rule needs to compare
            if own_rule_asked and settled and sum(losses[-stretch:]) >= sum(losses[-2 * stretch:-stretch]):
                self.reached = True
                break
        self.batches, self.loss, self.nodes = len(losses), losses[-1], net.nodes()
        self.kept = net.kept()
        # the probe's batches are not part of what a network keeps; each copy is handed the stuck network's own
        self.probe = (list(net.probe.recent), list(net.probe.sample), net.probe.seen)

    def again(self) -> PopNet:
        """Intention: a new copy of the stuck network, growth held, for one way to grow its node on."""
        net = PopNet.restore(copy.deepcopy(self.kept), device=self.device)
        net.growth_held = True
        recent, sample, seen = self.probe
        net.probe.recent.extend(recent)
        net.probe.sample, net.probe.seen = list(sample), seen
        return net
