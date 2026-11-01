# WARP2/projects/behemoth_eye/eye/need_rule.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/need_rule.py
#  Used by   : eye/hierarchy/node_pairs.py (whether a group gets its own
#              pair), eye/hierarchy/rebuild.py (whether the tree is built
#              again), eye/tests/test_hierarchy.py. Meant for every part of
#              the code that grows something.
#  Uses      : eye/pace.py (Pace — the measured gain a second of what is
#              already running).
#  Description:
#    THE ONE RULE FOR GROWING. Nothing is grown up to a set number and
#    stopped. A new thing (a model, a layer, a pair, a group, a rebuild) is
#    grown when what it is expected to bring, per second it costs, is at
#    least what the things already running are certainly bringing per
#    second. So growth follows need: while new things would learn more than
#    old ones, they are made; when they would learn less, growth waits by
#    itself; when need comes back, it starts again.
#      * Need.worth(gain, seconds, going) — the rule.
#      * Need.rate(gain, seconds) — what a thing brings a second.
#      * Need.bar(going) — what running things certainly bring a second: the
#        mean less one standard error (pace.py). Nothing measured yet, the
#        bar is nothing, so the first things are always tried.
#  User intention (Andrew, 2026-09-25): "This should be bound by a growing
#    need vs a set computation limit. That should be a general practice in
#    the code."
# ============================================================================
"""Grow by need: a new thing is made when it would learn at least as fast as what is running."""
from __future__ import annotations

from .pace import Pace


class Need:
    """Whether something new is worth its cost, against what is already running."""

    @staticmethod
    def rate(gain: float, seconds: float) -> float:
        """Intention: what a thing brings per second of its cost; a thing that costs nothing measured brings its whole gain."""
        seconds = float(seconds)
        return float(gain) / seconds if seconds > 0.0 else float(gain)

    @staticmethod
    def bar(going: Pace = None) -> float:
        """Intention: what the running things certainly bring a second — nothing while they are unmeasured."""
        if going is None or going.rounds < 2:
            return 0.0
        return max(going.mean - going.error(), 0.0)

    @classmethod
    def worth(cls, gain: float, seconds: float, going: Pace = None) -> bool:
        """Intention: grow when a thing would bring something, at least as fast a second as what is running does."""
        if float(gain) <= 0.0:
            return False
        return cls.rate(gain, seconds) >= cls.bar(going)
