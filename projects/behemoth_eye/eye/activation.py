# WARP2/projects/behemoth_eye/eye/activation.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/activation.py
#  Used by   : eye/concept_cycle.py, eye/action_cycle.py, eye/eye.py.
#  Uses      : pairs/pop_pair.py, pairs/fronts.py; torch.
#  Description:
#    The activation layer — an adaptive layer, not a concept pair. It takes
#    in all the data there is at that point and activates the networks; it
#    is trained to do only that. It is built from the same pop networks as
#    everything else in the Eye (a normal one and an inverse one), answering
#    with a share for every pair it can activate plus one for "rest" (none).
#    A pair is activated when its share is at least an even share, it has
#    not already fired in this cascade, and it is not "rest". When nothing is
#    activated, the loop that asked has settled.
#    The same layer is used in two places, as two instances:
#      * after the heads — it takes the continual input and lets it settle
#        into a conclusion, activating the concept side's pairs;
#      * on the action side — it activates the action pairs.
#    How continual input truly settles is still open: eye/NOTES.md, open §1.
#  User intention (Andrew, 2026-09-19):
#    "That is not a concept pair that is a fucking adaptive layer ... That
#    layer just takes in all data at that point that is there and activates
#    the networks and it is trained to only do that." (2026-09-08) "that
#    loop should continue until that layer no longer activates".
# ============================================================================
"""The activation layer: what to activate next, from everything there is."""
from __future__ import annotations

import math

import torch

from ..pairs.fronts import VECTOR
from ..pairs.pop_pair import PopPair

REST = "(rest)"


class ActivationLayer:
    """One activation layer, for one side (concepts or actions)."""

    def __init__(self, role: str, width: int, device: str = "") -> None:
        """Intention: made with nothing to activate; its networks are built when the first pair joins."""
        self.role, self.width, self.device = str(role), int(width), str(device)
        self.pair = None
        self.retired: set = set()

    def join(self, name: str) -> None:
        """Intention: a new pair can now be activated; everything already learned is kept."""
        if self.pair is None:
            self.pair = PopPair(f"activation:{self.role}", [REST, str(name)], VECTOR,
                                self.device, width=self.width)
        else:
            self.pair.widen([str(name)])

    def rename(self, old: str, new: str) -> None:
        """Intention: a pair's new name keeps its place, so what was learned about it stays with it."""
        if self.pair is not None and str(old) in self.pair.classes:
            self.pair.classes[self.pair.classes.index(str(old))] = str(new)

    def shares(self, inputs: torch.Tensor) -> dict:
        """Intention: how much the layer gives each pair (and rest) for one state of everything."""
        if self.pair is None:
            return {}
        return self.pair.read(inputs.float().reshape(1, -1))[0]

    def activated(self, inputs: torch.Tensor, fired: set, point: float = 1.0) -> list:
        """The pairs to run now.

        Intention: at least an even share of the layer (times `point`, which
        starts at 1 and is moved only by a meta pair, through the creation
        cycle), not already fired in this cascade (a pair fires once per
        cascade), never "rest", and never a retired pair. The even share is
        the layer's own undecided point.
        """
        return self.pick(self.shares(inputs), fired, point)

    def fires(self, given: dict, name: str, point: float = 1.0) -> bool:
        """Intention: the rule `activated` states, for one pair, with no cap on how many may fire - for the parts a
        concept is made of (Andrew, 2026-11-05 19:07: "no limits on how many subnetworks a concept can have going
        into it. The activation system should be what determines whether it fires or not")."""
        if not given or name not in given or name == REST or name in self.retired:
            return False
        return float(given[name]) >= float(point) / len(given)

    def pick(self, given: dict, fired: set, point: float = 1.0) -> list:
        """Intention: from shares already read, the pairs to run now — the rule `activated` states."""
        if not given:
            return []
        even = float(point) / len(given)
        eligible = [name for name, share in given.items()
                    if name != REST and name not in fired and name not in self.retired and share >= even]
        # Intention (Andrew, 2026-11-05 19:11: "There should never be a hard cap anywhere ever"): every pair the
        # rule says, however many.
        return [name for name in eligible if name not in fired]

    def signed(self, given: dict, point: float = 1.0) -> dict:
        """Every pair's answer from the layer, -1..1, around its own undecided point.

        Intention: THE ACTIVATION SYSTEM, MINED. For one state the layer
        answers for every pair it knows, not only the ones it runs. At the
        middle of all its answers it is undecided (0); above it, "this is
        here" (up to 1); below it, "this is not" (down to -1) — the log of the
        share less the mean log share of all, squashed into -1..1. What the
        relations read, for every name at once, from what the layer already
        worked out. `point` is kept for the callers that pass it: it moves
        which pairs run, not what they say.
        """
        if not given:
            return {}
        # Intention: A RATIO, NOT A DIFFERENCE — AND WITHOUT WHAT THEY ALL
        # SHARE. Shares always add up to one, so their differences from the
        # even share always add up to nothing: read that way, any two halves
        # of the names are exact opposites (measured on the real Eye,
        # 2026-09-26: whole groups at -1.00, mixes a trillion strong). The log
        # of a share still carries one term every name has (the layer's total),
        # so every quiet name rose and fell with every other (548 real
        # concepts read exactly alike). Taking each log share less the mean of
        # them all (the centred log-ratio of compositional data) leaves each
        # name's own answer; tanh keeps it -1..1.
        tiny = torch.finfo(torch.float32).tiny
        kept = {name: share for name, share in given.items() if name != REST and name not in self.retired}
        if not kept:
            return {}
        logs = {name: math.log(max(float(share), tiny)) for name, share in given.items()}
        centre = sum(logs.values()) / len(logs)
        return {name: math.tanh(logs[name] - centre) for name in kept}

    def retire(self, name: str) -> None:
        """Intention: a retired pair is never activated again; its place is kept so nothing else shifts."""
        self.retired.add(str(name))

    def settle(self, inputs: torch.Tensor, name: str, point: float = 1.0, clock=None) -> int:
        """The layer taught that a state activates a pair, keeping every pair it already activates there.

        Intention: the state's target is shared evenly among everything it
        activates now and the new pair, so teaching one does not push the
        others out; it is taught again while the new pair's share still
        rises, and stops once the pair is activated or a step raises its
        share no more (as measured — no count is set). Measured 2026-09-20:
        taught once, new hidden pairs were never activated, never fired, and
        were retired — 40 made and 20 retired in 60 pieces.
        """
        if self.pair is None or str(name) not in self.pair.classes:
            return 0
        from .turn_clock import over
        wanted = set(self.activated(inputs, set(), point)) | {str(name)}
        spread = torch.zeros(1, len(self.pair.classes))
        for w in wanted:
            spread[0, self.pair.classes.index(w)] = 1.0 / len(wanted)
        state, before, steps = inputs.float().reshape(1, -1), self.shares(inputs).get(str(name), 0.0), 0
        while str(name) not in self.activated(inputs, set(), point):
            self.pair.learn_soft(state, spread, holdable=[False])
            steps += 1
            now = self.shares(inputs).get(str(name), 0.0)
            if now <= before:
                break
            # Intention (BUILD_LOG 1001; Remy 2026-11-01): a share that still rises by any amount kept this going for
            # minutes inside one look; at the turn's end (`clock`, the Eye's, or the process's own turn) it stops,
            # keeping what it was taught.
            if over(clock):
                break
            before = now
        return steps

    def learn(self, inputs: torch.Tensor, wanted: list) -> dict:
        """Intention: teach it which pair (or rest) a state of everything should activate."""
        if self.pair is None:
            return {}
        return self.pair.learn(inputs.float(), [str(w) for w in wanted])
