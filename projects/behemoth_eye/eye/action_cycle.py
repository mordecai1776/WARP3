# WARP2/projects/behemoth_eye/eye/action_cycle.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/action_cycle.py
#  Used by   : eye/eye.py.
#  Uses      : eye/actions.py, eye/activation.py, eye/prime_space.py,
#              eye/dependencies.py, eye/space.py; torch.
#  Description:
#    One cascade on the action side, mirroring the concept side. Each cycle
#    the action side's activation layer reads everything there is — the
#    master's answer, the actions already taken, the action side's prime
#    space — and activates action pairs. Each activated pair chooses; a
#    choice other than rest is carried out (by its effect, when it has one),
#    written into the action prime space, and kept as an action taken, with
#    what it was taken on top of recorded as a dependency. A pair acts once
#    per cascade pass. A pass ends when the layer no longer activates
#    anything, or nothing it activated acted; then it is looked at again
#    while the pass changed enough, guarded by temperature, and the actions
#    the layer gives together go in the order learned to settle soonest
#    (eye/loops.py, BUILD_LOG 891).
#  User intention (2026-09-08, 2026-09-19):
#    "all the things that were maped to the data with the vector space is
#    then sent to the master pair and that leads out into the action system
#    that works the same way with actions". "then that will be mirrored by
#    the action system that will do things."
# ============================================================================
"""One action-side cascade from the master's answer."""
from __future__ import annotations

import torch

from .activation import REST
from .loops import OrderBook, Rerun
from .space import identity, names_vector


class ActionCycle:
    """The action side's loop, over the Eye's parts."""

    def __init__(self, actions, activation, prime, dependencies, settings: dict = None) -> None:
        """Intention: the loop owns nothing; it runs the Eye's own action parts, by the Eye's own settings."""
        self.actions, self.activation = actions, activation
        self.prime, self.dependencies = prime, dependencies
        self.settings = settings if settings is not None else {}
        # Intention (Andrew, 2026-10-28: "running in the proper order ... or rerunning if needed"; BUILD_LOG 891): which
        # action goes first, learned; kept with the Eye (keeping.py).
        self.order = OrderBook()

    @staticmethod
    def taken_vector(steps: list) -> torch.Tensor:
        """Intention: the actions already taken in this cascade, as a place in the shared space."""
        return names_vector({f"{s['action']}={s['choice']}": s["strength"] for s in steps})

    def state(self, master: torch.Tensor, steps: list, contributions: list) -> torch.Tensor:
        """Intention: everything there is on the action side at this point."""
        return torch.cat([master, self.taken_vector(steps).to(master.device),
                          self.prime.view(contributions).reshape(-1).to(master.device)])

    def run(self, master: torch.Tensor) -> dict:
        """Intention: one cascade of actions, until the action side's layer no longer activates."""
        steps, cycles, contributions, fired, cycle = [], [], [], set(), 0
        # Intention: how every active action answered (taken: its strength;
        # resting: less its strength) and the step each was first taken at —
        # what the action side's relations and load order are read from.
        answered: dict = {}
        first: dict = {}
        activation: list = []
        # Intention: THE OUTSIDE STACK, AS ON THE CONCEPT SIDE — an action that
        # rests says so, at the `outside` share, for the actions after it.
        rested: list = []
        outside = float(self.settings.get("outside", 0.0))
        stop_reason = "activation settled"
        # Intention (BUILD_LOG 891): when the cascade settles, it is looked at again — every action free to act once
        # more — while the pass changed the action side enough (loops.py: the soft cut, cooling, fading, most passes).
        rerun_steps: list = []
        rerun, pass_start, first_active = Rerun(self.settings), self.state(master, steps + rerun_steps + rested, contributions), None
        while True:
            given = self.activation.shares(self.state(master, steps + rerun_steps + rested, contributions))
            active = self.order.sort(self.activation.pick(given, fired), given)
            # Intention: the layer's answer for every action, kept for the relations.
            activation.append(self.activation.signed(given))
            if not active:
                now = self.state(master, steps + rerun_steps + rested, contributions)
                if fired and rerun.again(pass_start, now):
                    fired, pass_start = set(), now
                    continue
                stop_reason = "activation settled"
                break
            if first_active is None:
                first_active = active[0]
            acted = []
            inputs = torch.cat([master, self.taken_vector(steps + rerun_steps + rested).to(master.device)])
            for name in active:
                action = self.actions.pairs[name]
                choice, strength = action.choose(inputs)
                if choice == REST or strength <= 0.0:
                    answered.setdefault(name, -abs(float(strength)))
                    if outside > 0.0:
                        rested.append({"action": name, "choice": REST, "strength": -outside * abs(float(strength))})
                    continue
                answered[name] = float(strength)
                first.setdefault(name, cycle)
                result = action.effect(choice, strength) if callable(action.effect) else None
                on_top = {s["action"]: s["strength"] for s in steps + rerun_steps}
                self.dependencies.saw(name, on_top)
                step = {"action": name, "choice": choice, "strength": strength,
                        "cycle": cycle, "result": result}
                # Intention (BUILD_LOG 891): a pass after the first is a cascade of its own (each action still acts once a
                # cascade); its steps are kept apart, and still read by the passes after it.
                (steps if rerun.passes == 1 else rerun_steps).append(step)
                contributions.append((name, strength * identity(f"{name}={choice}"), strength))
                fired.add(name)
                acted.append(name)
            cycles.append({"cycle": cycle, "activated": list(active), "acted": acted})
            if not acted:
                now = self.state(master, steps + rerun_steps + rested, contributions)
                if fired and rerun.again(pass_start, now):
                    fired, pass_start = set(), now
                    cycle += 1
                    continue
                stop_reason = "actions settled"
                break
            cycle += 1
        if first_active is not None:
            self.order.record(first_active, cycle + 1)
        concentration = self.prime.settle(contributions)
        return {"steps": steps, "cycles": cycles, "concentration": concentration,
                "answered": answered, "first": first, "activation": activation,
                "stop_reason": stop_reason, "passes": rerun.said(), "rerun_steps": rerun_steps}
