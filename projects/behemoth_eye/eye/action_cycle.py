# WARP3/projects/behemoth_eye/eye/action_cycle.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/action_cycle.py
#  Used by   : eye/eye.py.
#  Uses      : eye/actions.py, eye/activation.py, eye/prime_space.py,
#              eye/dependencies.py, eye/space.py, eye/master_order.py; torch.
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
#    (BUILD_LOG 2279; Andrew 2026-11-26 15:05-15:09): THE MASTER BUILDS THE
#    ORDER of this side (eye/master_order.py). Each cycle it gives a place
#    for "what comes next". The actions, hidden and synthetic networks each
#    have their own activation node: the node says WHETHER, the master's
#    order says WHEN (nearest its place first). The concepts have no node on
#    this side: one goes when the master's place is nearer to it than to
#    every waiting member and to rest; it reads the looks seen before the
#    master and, where it fires, writes itself into this side's space. A far
#    place that comes back is a gap: a hidden network is made there. Before
#    the master's order has had a lesson, the side runs as it did.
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

    def __init__(self, actions, activation, prime, dependencies, settings: dict = None, concepts=None,
                 master_order=None, on_gap=None) -> None:
        """Intention: the loop owns nothing; it runs the Eye's own action parts, by the Eye's own settings - and
        (BUILD_LOG 2279) the Eye's concepts, placed here by the master's order; `on_gap` makes a hidden network
        where the order keeps pointing at nothing."""
        self.actions, self.activation = actions, activation
        self.concepts = concepts
        self.master_order, self.on_gap = master_order, on_gap
        self._concept_places = (None, None, None)
        self.prime, self.dependencies = prime, dependencies
        self.settings = settings if settings is not None else {}
        # Intention (Andrew, 2026-10-28: "running in the proper order ... or rerunning if needed"; BUILD_LOG 891): which
        # action goes first, learned; kept with the Eye (keeping.py).
        self.order = OrderBook()

    def _waiting_concepts(self, fired: set) -> tuple:
        """Intention: the concepts that have not gone in this pass, and their places (kept until the book changes -
        a place is worked out from a name once)."""
        if self.concepts is None:
            return [], None
        names = tuple(self.concepts.pairs)
        if self._concept_places[0] != hash(names):
            rows = torch.stack([identity(n).cpu() for n in names]) if names else None
            self._concept_places = (hash(names), list(names), rows)
        _, kept, rows = self._concept_places
        if rows is None:
            return [], None
        keep = [i for i, n in enumerate(kept) if n not in fired]
        return [kept[i] for i in keep], rows[keep]

    def _next(self, master, placed: list, active: list, fired: set, inputs, state) -> tuple:
        """Intention (BUILD_LOG 2279): the master's order asked what comes next - (the concept to place now or None,
        the waiting members in the order to go). Before its first lesson: (None, the order learned to settle
        soonest). A far place is told to the gaps; one that comes back is handed to `on_gap`."""
        order = self.master_order
        place = order.place(master, placed) if order is not None else None
        if place is None or float(place.norm()) <= 0.0:
            return None, None
        names = list(active)
        rows = [(self.actions.pairs[n].where() if hasattr(self.actions.pairs[n], "where") else identity(n)).cpu()
                for n in names]
        waiting, concept_rows = self._waiting_concepts(fired)
        names += [REST]
        rows += [identity(REST).cpu()]
        places = torch.stack(rows)
        if waiting:
            names, places = names + waiting, torch.cat([places, concept_rows])
        best, near = order.nearest(place, names, places)
        if order.nearness.far(near[best]):
            gap = order.gaps.landed(place, near[best])
            if gap is not None and self.on_gap is not None:
                self.on_gap(gap, inputs, state)
        order.nearness.saw(near[best])
        concept = best if best != REST and best not in self.actions.pairs else None
        return concept, sorted(active, key=lambda n: -near[n])

    def _concept(self, name: str, looked, cycle: int):
        """Intention (BUILD_LOG 2253): one concept read on the action side - its strongest answer over the looks the
        concepts fired on; {"concept", "strength", "cycle"} where it fires (past the Eye's fire point), else None."""
        if self.concepts is None or looked is None or name not in self.concepts.pairs:
            return None
        strength = self.concepts.pairs[name].strength(looked)
        best = float(torch.as_tensor(strength).float().max())
        if best <= float(self.settings.get("fire_point", 0.0)):
            return None
        return {"concept": name, "strength": best, "cycle": cycle}

    @staticmethod
    def taken_vector(steps: list) -> torch.Tensor:
        """Intention: the actions already taken in this cascade, as a place in the shared space."""
        return names_vector({f"{s['action']}={s['choice']}": s["strength"] for s in steps})

    def state(self, master: torch.Tensor, steps: list, contributions: list) -> torch.Tensor:
        """Intention: everything there is on the action side at this point."""
        return torch.cat([master, self.taken_vector(steps).to(master.device),
                          self.prime.view(contributions).reshape(-1).to(master.device)])

    def run(self, master: torch.Tensor, rows: list = ()) -> dict:
        """Intention: one cascade of actions, until the action side's activation no longer wakes anything. `rows` are
        the inputs of the looks the concepts fired on, before the master (BUILD_LOG 2253): a concept woken on this
        side reads them, and what it finds goes into this side's space for the actions after it."""
        steps, cycles, contributions, fired, cycle = [], [], [], set(), 0
        concepts_used: list = []
        # Intention (BUILD_LOG 2279): every member in the order it went in this pass - what the master's order reads.
        placed: list = []
        went: list = []
        looked = torch.stack([r.to(master.device) for r in rows]) if len(rows) else None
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
            state_now = self.state(master, steps + rerun_steps + rested, contributions)
            given = self.activation.shares(state_now)
            active = self.activation.pick(given, fired)
            # Intention: the layer's answer for every action, kept for the relations.
            activation.append(self.activation.signed(given))
            inputs = torch.cat([master, self.taken_vector(steps + rerun_steps + rested).to(master.device)])
            concept, by_master = self._next(master, placed, active, fired, inputs, state_now)
            if concept is not None:
                # Intention (BUILD_LOG 2279; Andrew 2026-11-26 15:05): a concept has no activation node on this side -
                # the master's order placed it. It reads the looks seen and, where it fires, puts itself into this
                # side's space for the members after it. It goes once a pass.
                fired.add(concept)
                placed.append(concept)
                went.append(concept)
                used = self._concept(concept, looked, cycle)
                if used is not None:
                    concepts_used.append(used)
                    contributions.append((concept, used["strength"] * identity(concept), used["strength"]))
                cycles.append({"cycle": cycle, "activated": [concept], "acted": [concept] if used is not None else [],
                               "by": "the master's order"})
                cycle += 1
                continue
            active = by_master if by_master is not None else self.order.sort(active, given)
            if not active:
                now = self.state(master, steps + rerun_steps + rested, contributions)
                if fired and rerun.again(pass_start, now):
                    fired, pass_start, placed = set(), now, []
                    continue
                stop_reason = "activation settled"
                break
            if first_active is None:
                first_active = active[0]
            acted = []
            for name in active:
                if name not in self.actions.pairs:
                    continue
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
                # Intention (BUILD_LOG 2279): a hidden or synthetic network writes at its own place (it has one choice).
                inside = getattr(action, "kind", "action") != "action"
                written = action.where().to(master.device) if inside else identity(f"{name}={choice}")
                contributions.append((name, strength * written, strength))
                fired.add(name)
                acted.append(name)
                placed.append(name)
                went.append(name)
            cycles.append({"cycle": cycle, "activated": list(active), "acted": acted})
            if not acted:
                now = self.state(master, steps + rerun_steps + rested, contributions)
                if fired and rerun.again(pass_start, now):
                    fired, pass_start, placed = set(), now, []
                    cycle += 1
                    continue
                stop_reason = "actions settled"
                break
            cycle += 1
        if first_active is not None:
            self.order.record(first_active, cycle + 1)
        concentration = self.prime.settle(contributions)
        return {"steps": steps, "cycles": cycles, "concentration": concentration, "concepts_used": concepts_used,
                "order": went,
                "answered": answered, "first": first, "activation": activation,
                "stop_reason": stop_reason, "passes": rerun.said(), "rerun_steps": rerun_steps}
