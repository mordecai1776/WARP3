# WARP3/projects/pop_growth_lab/lab/rules/the_rules.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/rules/the_rules.py
#  Used by   : lab/rules/__init__ (found by itself), lab/long_run.py.
#  Uses      : lab/rules/base.py, lab/ways (as_now, born_reading_and_heard).
#  Description:
#    THE RULES TRIED OVER TIME.
#      nothing_changed            - taught; no node grown (the network's own pruning still runs).
#      taught_only                - taught, and the network's own pruning held too: truly nothing changed.
#      the_eyes_own               - the network left to its own controller: what the Eye does today.
#      grow_when_stalled_as_now   - a node the Eye's way when the probe's loss stops falling.
#      grow_when_stalled_heard    - the same moment, the node born reading and heard.
#      grow_when_pull_is_stronger - a node (heard) when the loss pulls harder on a new node than on any it has.
#      grow_and_drop_least_share  - grow when stalled (heard), and each turn take out the node with the least
#                                   share of the answer, if the network's guard lets it go.
#      grow_and_drop_by_silence   - grow when stalled (heard), and each turn take out the node whose silencing
#                                   costs the probe least.
#  User intention (Andrew, 2026-11-27 13:11): "all of it" (when to grow, when to take one out, grow and prune as a pair).
# ============================================================================
"""Rules for when a network grows a node and when it lets one go."""
from __future__ import annotations

from ..ways.as_now import AsNow
from ..ways.born_reading_and_heard import BornReadingAndHeard
from ..ways.heard_where_it_pulls import HeardWhereItPulls
from .base import Rule, pull_on_new_against_old, shares, silence_cost, take_out


class NothingChanged(Rule):
    """Intention: taught and nothing else."""

    name = "nothing_changed"


class TaughtOnly(Rule):
    """Intention: taught, and truly nothing else - the network's own removal is held too (seen 14:08: with only
    growth held, the dog pair went from 58 nodes to 36 by the network's own pruning)."""

    name = "taught_only"

    def setup(self, net) -> None:
        """Intention: growth held, and the network's own offer of removals made to do nothing on this copy."""
        super().setup(net)
        net._offer_removals = lambda: None
        # the controller's own turns merge and prune too (seen 2026-11-27: a network made with three nodes came
        # back with two); held here as well, so this line is the teaching and nothing else
        net._batch_turn = lambda: None
        net._epoch_turn = lambda: None


class TheEyesOwn(Rule):
    """Intention: the network's own controller grows and removes as it does in the Eye."""

    name = "the_eyes_own"

    def setup(self, net) -> None:
        """Intention: not held - today's behaviour."""
        super().setup(net)
        net.growth_held = False
        self.nodes_at_start = net.nodes()


class GrowWhenStalledAsNow(Rule):
    """Intention: when the loss stops falling, one node the Eye's way."""

    name = "grow_when_stalled_as_now"
    way = AsNow()

    def turn(self, net) -> None:
        """Intention: stalled - grow one."""
        if self.stalled(net):
            self.grow_one(net, self.way)


class GrowWhenStalledHeard(GrowWhenStalledAsNow):
    """Intention: the same moment, the node born reading and heard."""

    name = "grow_when_stalled_heard"
    way = BornReadingAndHeard()


class GrowWhenStalledHeardWhereItPulls(GrowWhenStalledAsNow):
    """Intention: the same moment and the same start, on the level the loss pulls hardest - beside the nodes
    there are when that is what is lacking, not always above them."""

    name = "grow_when_stalled_heard_where_it_pulls"
    way = HeardWhereItPulls()


class GrowThenTidy(GrowWhenStalledHeardWhereItPulls):
    """Intention: grow freely while the loss is stalled, where it pulls hardest; once it is falling again and
    nodes have been added, offer the node cheapest to silence to the guard each turn - wide first, then the
    least that still does the task."""

    name = "grow_then_tidy"

    def turn(self, net) -> None:
        """Intention: stalled - grow one; falling after growth - offer one for removal."""
        if self.stalled(net):
            self.grow_one(net, self.way)
            return
        nodes = list(shares(net))
        if self.grew and len(nodes) > 1 and take_out(net, *min(nodes, key=lambda node: silence_cost(net, *node))):
            self.removed += 1


class GrowWhenPullIsStronger(Rule):
    """Intention: grow when a new node would be pulled on harder than any node the network has."""

    name = "grow_when_pull_is_stronger"
    way = BornReadingAndHeard()

    def turn(self, net) -> None:
        """Intention: compare the two pulls; grow when the new one's is the larger."""
        new, old = pull_on_new_against_old(net)
        if new > old:
            self.grow_one(net, self.way)


class GrowAndDropLeastShare(GrowWhenStalledHeard):
    """Intention: grow when stalled; each turn the node with the least share is offered to the guard for removal."""

    name = "grow_and_drop_least_share"

    def least(self, net):
        """Intention: the node to offer - the one carrying the least of the answer."""
        got = shares(net)
        return min(got, key=got.get) if len(got) > 1 else None

    def turn(self, net) -> None:
        """Intention: grow if stalled, then offer one node for removal."""
        super().turn(net)
        node = self.least(net)
        if node is not None and take_out(net, *node):
            self.removed += 1


class GrowAndDropBySilence(GrowAndDropLeastShare):
    """Intention: as above, but the node offered is the one whose silencing costs the probe least."""

    name = "grow_and_drop_by_silence"

    def least(self, net):
        """Intention: silence each node in turn; the cheapest is offered."""
        nodes = list(shares(net))
        return min(nodes, key=lambda node: silence_cost(net, *node)) if len(nodes) > 1 else None
