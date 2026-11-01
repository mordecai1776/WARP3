# WARP2/projects/behemoth_eye/eye/actions.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/actions.py
#  Used by   : eye/action_cycle.py, eye/eye.py.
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
from .space import SPACE_WIDTH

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


class ActionBook:
    """Every action pair, by name."""

    def __init__(self, device: str = "") -> None:
        """Intention: none at first; an action is made when there is a need for it."""
        self.device = str(device)
        self.pairs: dict = {}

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
            if effect is not None:
                action.effect = effect
            return action, False
        pair = PopPair(f"action:{name}", [REST] + wanted, VECTOR, self.device, width=ACTION_INPUT)
        action = ActionPair(name, wanted, pair, effect)
        self.pairs[name] = action
        return action, True
