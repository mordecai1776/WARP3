# WARP3/projects/behemoth_eye/pairs/task_guard.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/task_guard.py
#  Used by   : pairs/pop_net.py (set as the growth controller's validation
#              policy for every pop network).
#  Uses      : adaptive_layers automation.QuickValidationGuard and
#              group_graph.ValidationDecision (through pop_source's sys.path);
#              pairs/node_birth.py (silence_output), pairs/ability_probe.py
#              (through the net); pairs/one_node_at_a_time.py; torch;
#              (stdlib) copy, weakref.
#  Description:
#    The pop network's edits checked against the task. Before the controller
#    applies an edit, the edit is tried on the network as it is, the loss on
#    the network's probe batches (pairs/ability_probe.py: the most recent and
#    an even sample of all it was taught) is measured with and without it — the
#    same examples both times, so the comparison is paired — and the network
#    is put back exactly as it was. An edit that makes the task measurably
#    worse is refused; one that does not is let through to be applied for
#    real. The tested growth check (QuickValidationGuard) still runs first.
#  User intention (Andrew, 2026-10-01): "make the internal change mechanisms
#    of the pop network be able to deal with that situation. If need be we
#    need to add new parts in."
# ============================================================================
"""Every edit to a pop network is tried first, and refused if it makes the task worse."""
from __future__ import annotations

import copy
import weakref

import torch

from .one_node_at_a_time import OneNodeAtATime

from .node_birth import GROWN, silence_output

# Intention: WHY THIS PART EXISTS (measured 2026-10-01). The tested project's
# only validation policy, QuickValidationGuard, checks GROWTH against the
# train/validation gap and passes every other edit with a score of 1.0 —
# prunes, splits, merges and dead-node swaps are never checked against the
# task at all. In the tested project's own long runs the networks collapsed
# to 2-4 nodes (cifar100+fashionmnist+svhn: 112 dropped, 10 grown, 4 nodes,
# 0.457), and in the WARP the painter went from 77 nodes to 6 and its loss
# doubled. A node a task needs can only be removed by an edit nobody checked.

# Intention: MEASURED 2026-10-01 — WHY NOT "SIGNIFICANTLY WORSE". Judged one
# at a time by whether each edit was surely worse, small harms passed one by
# one (a merge at +0.5%, the next at +0.3%, ...) and the painter's loss on the
# same batches crept from 0.0445 to 0.0559 while it shrank from 77 nodes to 7:
# death by a thousand cuts. So harm is not judged by how sure it is but by
# whether it is any harm at all — tried 2026-10-01 with a budget refilled by
# how fast the network learns, it still went from 77 nodes to 4 (early
# learning is fast, so the budget was large). Ability is the measure.

# Intention: "no worse" up to float rounding only — a relative change in loss
# smaller than single-precision arithmetic can tell from nothing.
SAME = 1e-6


def _losses(model, recent: list) -> list:
    """The loss on each recent batch, read without learning and without counting toward the controller's statistics.

    Intention (2026-10-03, measured): the batches are read in ONE pass of the
    network — their inputs stacked, the answer cut back into each batch's
    rows — instead of one pass each. A row's answer does not depend on the
    rows read beside it, so each batch's loss is the same (to float
    rounding); a painter lesson spent most of its time here. Batches that
    cannot be stacked (another shape) are read one at a time, as before.
    """
    was = model.training
    model.train(False)
    out = [None] * len(recent)
    with torch.inference_mode():
        shapes: dict = {}
        for at, (inputs, *_rest) in enumerate(recent):
            shapes.setdefault(tuple(inputs.shape[1:]), []).append(at)
        for places in shapes.values():
            try:
                stacked = torch.cat([recent[at][0] for at in places])
                answers = torch.split(model(stacked), [int(recent[at][0].shape[0]) for at in places])
            except (RuntimeError, ValueError):
                answers = None
            for k, at in enumerate(places):
                loss_of = recent[at][1]
                try:
                    out[at] = float(loss_of(answers[k] if answers is not None else model(recent[at][0])))
                except (RuntimeError, ValueError):
                    out[at] = None
    model.train(was)
    return out


def harm(before: list, after: list) -> float | None:
    """Intention: the edit's mean relative change in loss on the same batches — positive is worse, negative is better;
    None when no batch could be read on both sides (2026-11-07: it used to say 0.0, and 0.0 passed the edit)."""
    changes = [(a - b) / max(abs(b), 1e-12) for b, a in zip(before, after)
               if a is not None and b is not None]
    return sum(changes) / len(changes) if changes else None


def probe_loss(losses: list) -> float | None:
    """Intention (Muse-1073, BUILD_LOG 1098): the probe's own loss before the edit — the mean of the batches that were read — so a filed harm can be read beside the loss it moved; None when nothing was read."""
    known = [float(x) for x in losses if x is not None]
    return sum(known) / len(known) if known else None


def _key(proposal) -> str:
    """Intention: what makes two proposals the same edit — the action, the group and the node it aims at."""
    payload = getattr(proposal, "payload", {}) or {}
    return f"{proposal.action}|{proposal.group_id}|{payload.get('target_node_id', '')}"


# Intention: AN EDIT REFUSED IS NOT TRIED AGAIN AT ONCE. The controller
# proposes the same edits batch after batch; measured 2026-10-01, re-trying
# each refused one every batch made a painter epoch take minutes. A refused
# edit waits 1, 2, 4, 8 ... batches before it is tried again (it doubles each
# time it is refused, and the wait is forgotten once it passes) — so an edit
# that keeps costing ability is asked about less and less, and one whose
# moment comes is still tried.
class TaskEffectGuard:
    """The controller's validation policy: the tested growth check, then the edit tried against the task."""

    name = "task_effect_guard"

    def __init__(self, net, tested) -> None:
        """Intention: `net` is the PopNet whose model and recent batches are read live; `tested` is the guard it replaces, still asked first.

        Intention (2026-10-18, build log 326): the net is held WEAKLY. The net
        holds this guard (controller -> bundle -> validation), so a strong
        hold back made every pop network a reference cycle: a concept pair
        let go by keeping.make_room was freed only when the garbage collector
        ran (child 13216: 408 collector runs, 317 s of a 31 min sitting).
        """
        self._net = weakref.ref(net)
        self.tested = tested
        self.refused = 0
        self.passed = 0
        self.untried = 0
        self.held_back: dict = {}
        self.one = OneNodeAtATime()

    @property
    def net(self):
        """Intention: the network this guard checks for, read through the weak hold (None once it is gone)."""
        return self._net()

    def __deepcopy__(self, memo):
        """A copy that checks for the copy of its network when that is being copied too, and for the same network when not.

        Intention (2026-10-18, build log 326): a weak hold copies as itself,
        so a copied pair (eye/growth/fork.py) would check for the original. A
        network copied in the same copy is found in `memo`; a copy of only the
        network's other parts (eye/tensegrity/trainable.py _quick) keeps
        checking for the one network — before, that copy made a whole second
        network (its held examples and probe too) that the guard then read
        stale.
        """
        copied = self.__class__.__new__(self.__class__)
        memo[id(self)] = copied
        for key, value in vars(self).items():
            if key == "_net":
                net = value()
                net = memo.get(id(net), net)
                copied._net = weakref.ref(net) if net is not None else value
            else:
                setattr(copied, key, copy.deepcopy(value, memo))
        return copied

    def _held(self):
        """Intention (2026-11-07): the network's held-back rows as a batch, when it has any - the rows it never learned."""
        held_batch = getattr(self.net, "held_batch", None)
        return held_batch() if callable(held_batch) else None

    def _rows(self) -> list:
        """Intention: what an edit is judged on - the held-back rows when there are any, else the probe batches.
        Measured before this (design/plans/POPNET_REVIEW_2026-11-07.md 2): part class pairs held nothing, the probe
        was the rows just trained on, and a node that fitted noise could never be removed."""
        held = self._held()
        return [held] if held is not None else self.net.probe.batches()

    def _measure(self) -> list:
        """Intention: the loss on each judged batch, read without learning."""
        return _losses(self.net.model, self._rows())

    def tolerance(self) -> float:
        """Intention: how much worse is still "as able" - the measured spread of the held loss when judged on held rows
        (pop_net.held_noise); float rounding (SAME) when judged on the probe."""
        if self._held() is None:
            return SAME
        return max(float(self.net.held_noise()), SAME)

    def _tried(self, proposal):
        """Intention: the edit applied in place, the loss measured, and everything put back — returns (before, after) or None if it cannot be tried in place."""
        model = self.net.model
        before = self._measure()
        kept = model.snapshot_growth_state()
        # Intention: THE GRAPH STATE IS KEPT BY REFERENCE, NOT COPIED. An edit
        # never changes it in place (apply_edit only reads it; the controller
        # builds a new one each batch), and a deep copy of it on every trial
        # was measured 2026-10-02 to make teaching one picture take minutes.
        kept["last_graph_state"] = model.last_graph_state
        spare = list(getattr(model, "_spare_capacity", []))
        result = None
        try:
            result = model.apply_edit(proposal)
            if result is not None and proposal.action in GROWN and result.get("node_id"):
                silence_output(model, str(result["node_id"]))
            after = self._measure() if result is not None else None
        finally:
            model.load_growth_state(kept)
            if spare:
                model._spare_capacity = spare
        return None if result is None else (before, after)

    def validate(self, proposal, context):
        """One grow, one promote and one merge per step, then the edit judged against the task.

        Intention (Andrew, 2026-10-25, BUILD_LOG 654): "It should be able to
        promote a node merge nodes and grow one node each step" — every
        change the PopUp network makes asks here first, so a second of the
        same kind in one step is refused here (pairs/one_node_at_a_time.py).
        """
        from adaptive_layers.group_graph import ValidationDecision
        # Intention (Andrew, 2026-11-05: "freezing while it's running its previous concept pairs"): a network
        # held while its parts are taught refuses every grown node.
        if getattr(self.net, "growth_held", False) and getattr(proposal, "action", None) in ("add_node", "push_node"):
            return ValidationDecision(validation_score=-1.0, reason="growth_held_for_parts")
        if not hasattr(self, "one"):
            self.one = OneNodeAtATime()
        step = int(self.net.batches) if self.net is not None else -1
        if self.one.refuses(proposal, step):
            return ValidationDecision(validation_score=-1.0, reason="one_node_at_a_time")
        decision = self._judged(proposal, context)
        if decision.accepted:
            self.one.took(proposal, step)
        return decision

    def _judged(self, proposal, context):
        """The tested check first; then the edit tried against the task — ability decides, size never buys it.

        Intention (Andrew, 2026-10-01): "the ability should be the measure —
        the amount of nodes should be insignificant to how well it does — and
        it should prefer when smaller models do better." So an edit is let
        through only if the network does at least as well with it as without
        it on the same recent batches. A smaller network that does as well or
        better is preferred (the shrink goes through); a smaller one that does
        worse is refused, however small the loss. "As well" allows only the
        rounding of float arithmetic (`SAME`), not a chosen margin. An edit
        that cannot be tried in place (it needs a rebuild) is judged by the
        tested check alone; a rebuild copies everything learned and a grown
        node starts silent.
        """
        from adaptive_layers.group_graph import ValidationDecision
        decision = self.tested.validate(proposal, context)
        if not decision.accepted or (self._held() is None and len(self.net.probe) < 2):
            return decision
        key = _key(proposal)
        until, times = self.held_back.get(key, (0, 0))
        if self.net.batches < until:
            return ValidationDecision(validation_score=-1.0, reason="task_effect_guard_refused_recently")
        tried = self._tried(proposal)
        if tried is None:
            self.untried += 1
            return decision
        done = harm(*tried)
        tolerance = self.tolerance()
        if done is None:
            # Intention (2026-11-07): nothing measured is not "no harm" - the edit is refused and tried again later.
            self.refused += 1
            self.held_back[key] = (self.net.batches + 2 ** times, times + 1)
            return ValidationDecision(validation_score=-1.0, reason="task_effect_guard_could_not_measure",
                                      metrics={"harm": None, "probe_loss": probe_loss(tried[0])})
        if done <= tolerance:
            self.held_back.pop(key, None)
            self.passed += 1
            return ValidationDecision(validation_score=decision.validation_score,
                                      reason="task_effect_guard_as_able_or_better",
                                      metrics={"harm": done, "probe_loss": probe_loss(tried[0])})
        self.refused += 1
        self.held_back[key] = (self.net.batches + 2 ** times, times + 1)
        # Intention (Muse-1073, BUILD_LOG 1098): "harm" is already a share (each
        # batch's loss change over its loss before, averaged); the probe loss
        # it was measured against is filed beside it so both can be read off
        # one row.
        return ValidationDecision(validation_score=-done, reason="task_effect_guard_made_the_task_worse",
                                  metrics={"harm": done, "probe_loss": probe_loss(tried[0])})
