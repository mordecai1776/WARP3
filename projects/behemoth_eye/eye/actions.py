# WARP3/projects/behemoth_eye/eye/actions.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/actions.py
#  Used by   : eye/action_cycle.py, eye/eye.py, eye/keeping.py, eye/actions_kept.py.
#  (BUILD_LOG 2279): besides actions made by need, the action side has HIDDEN networks (made by the Eye at a gap in
#  the master's order) and SYNTHETIC ones (named, not yet defined) - each with its own activation node; they only
#  work inside the Eye (no effect) until a need makes them an action.
#  Uses      : pairs/pop_pair.py, pairs/fronts.py, eye/space.py,
#              eye/activation.py (REST); torch; (stdlib) dataclasses.
#  Description:
#    The action side's pairs, mirroring the concept side. An action pair is
#    two separate pop networks choosing among its choices — plus "rest",
#    doing nothing — from the master's answer and the actions already taken
#    in this cascade. Whatever the Eye produces (a word, a number, a sound, a
#    picture's pixels) is produced by action pairs. They are made when a
#    need for one appears; each can carry the effect that carries it out.
#    The Eye notices needs it keeps meeting from outside (needs.py); a person
#    approves each new action (Eye.approve_need).
#  User intention (Andrew, 2026-09-19):
#    "the production will be handled by a action pair. Which should be able
#    to be created and trained by need." (2026-09-08) "that leads out into
#    the action system that works the same way with actions".
# ============================================================================
"""Action pairs, and the book that makes them by need."""
from __future__ import annotations

from dataclasses import dataclass

import torch

from ..pairs.fronts import VECTOR
from ..pairs.pop_pair import PopPair
from .activation import REST
from .space import SPACE_WIDTH, identity

# Intention: what an action pair reads — the master's answer, and the
# actions already taken in this cascade, side by side.
ACTION_INPUT = 2 * SPACE_WIDTH


@dataclass
class ActionPair:
    """One action: its pair over its choices, and what carries a choice out."""

    name: str
    choices: list
    pair: PopPair
    effect: object = None
    # Intention (BUILD_LOG 2279; Andrew 2026-11-26 15:08: "the action side should also have hidden and synthetic
    # networks like this"): what the network is - "action" (made by need), "hidden" (made by the Eye at a gap in the
    # master's order) or "synthetic" (named, not yet defined). Only an "action" can have an effect outside the Eye.
    kind: str = "action"
    # Intention: its own place in the shared space, for the master's order to point at - a hidden one's is where
    # the gap was; None means the place its name gives.
    place: object = None

    def where(self) -> torch.Tensor:
        """Intention: its place in the shared space."""
        return self.place if self.place is not None else identity(self.name)

    def choose(self, inputs: torch.Tensor) -> tuple:
        """The pair's choice and how strongly, for one state.

        Intention: the strength is how far the choice leads the rest of the
        choices, -1..1, so "rest" winning means the action does nothing.
        """
        read = self.pair.read(inputs.float().reshape(1, -1))[0]
        choice = max(read, key=read.get)
        others = [v for k, v in read.items() if k != choice]
        return choice, float(read[choice] - (max(others) if others else 0.0))

    def learn(self, inputs: torch.Tensor, chosen: list) -> dict:
        """Intention: teach both networks which choice each state should lead to (one taught the inverse)."""
        return self.pair.learn(inputs.float(), [str(c) for c in chosen])

    def learn_again(self, inputs: torch.Tensor, chosen: list, times: int) -> int:
        """Intention (BUILD_LOG 2384): the same state taught its choice `times` more steps, none of them held back
        (the first teaching already gave the check its share), so a choice the WARP seldom makes is taught as much
        as rest is. Returns the steps taken."""
        labels = [str(c) for c in chosen]
        keep = [False] * len(labels)
        for _ in range(max(0, int(times))):
            self.pair.learn(inputs.float(), labels, holdable=keep)
        return max(0, int(times))


class ActionBook:
    """Every action pair, by name."""

    def __init__(self, device: str = "") -> None:
        """Intention: none at first; an action is made when there is a need for it."""
        self.device = str(device)
        self.pairs: dict = {}
        self.hidden_made = 0

    def need(self, name: str, choices: list, effect=None) -> tuple:
        """The action for a need — made the first time it is needed.

        Intention: returns (the action, whether it was made now). Asked
        again with new choices, the action gains them and keeps what it
        learned; a new effect replaces the old one.
        """
        name = str(name)
        wanted = [str(c) for c in choices if str(c) != REST]
        if not wanted:
            raise ValueError("an action needs at least one choice besides rest")
        if name in self.pairs:
            action = self.pairs[name]
            action.pair.widen(wanted)
            action.choices = [c for c in action.pair.classes if c != REST]
            # Intention: a hidden or synthetic network met by a need is an action from then on (it keeps its place).
            action.kind = "action"
            if effect is not None:
                action.effect = effect
            return action, False
        pair = PopPair(f"action:{name}", [REST] + wanted, VECTOR, self.device, width=ACTION_INPUT)
        action = ActionPair(name, wanted, pair, effect)
        self.pairs[name] = action
        return action, True

    def _inside(self, name: str, kind: str, place=None) -> ActionPair:
        """Intention: a network of the action side that only works inside the Eye - one choice ("is") besides rest,
        and no effect."""
        pair = PopPair(f"action:{name}", [REST, "is"], VECTOR, self.device, width=ACTION_INPUT)
        action = ActionPair(name, ["is"], pair, None, kind, place)
        self.pairs[name] = action
        return action

    def hidden(self, place: torch.Tensor) -> ActionPair:
        """Intention: a hidden network made at a gap in the master's order - its place is where the gap was."""
        self.hidden_made += 1
        while f"hidden action {self.hidden_made}" in self.pairs:
            self.hidden_made += 1
        return self._inside(f"hidden action {self.hidden_made}", "hidden", place.detach().float().cpu().clone())

    def synthetic(self, name: str) -> tuple:
        """Intention: a named step with no network of its own yet - (the network, whether it was made now)."""
        name = str(name)
        if name in self.pairs:
            return self.pairs[name], False
        return self._inside(name, "synthetic"), True

    def rename(self, old: str, new: str) -> ActionPair:
        """Intention: a network's new name; it keeps what it learned and (a hidden one) its place."""
        old, new = str(old), str(new)
        if new in self.pairs:
            raise ValueError(f"there is already an action-side network named {new!r}")
        action = self.pairs.pop(old)
        if action.place is None:
            action.place = identity(old).cpu()      # its place stays where the master's order learned it
        action.name = new
        self.pairs[new] = action
        return action
