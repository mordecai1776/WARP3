# WARP3/projects/behemoth_eye/eye/tensegrity/trainable.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tensegrity/trainable.py
#  Used by   : tensegrity/trainer.py, eye/eye.py, eye/warp_eye.py.
#  Uses      : pairs/pop_pair.py, pairs/pop_net.py (each network's
#              _keep_one, at the checkpoint), pairs/inverse_share.py (combine),
#              pairs/targets.py; torch; (stdlib) copy, math.
#  Description:
#    What tensegrity training needs from a model, for a pair of pop networks
#    and a small set of examples: a checkpoint and a way back to it,
#    training some examples each as many times as its weight (real steps,
#    a part-weight as a part of a step; a network with no node gets one
#    before the checkpoint), and the loss on every example of the set
#    and on every watched example (measured, never trained on).
#    The loss is of the pair's own output — the normal network plus the
#    inverse reversed at its earned share — since that is what it answers.
#  User intention (Andrew, 2026-09-19): "make a checkpoint for a model and
#    then it takes the limited trainset and trains on one example then see
#    the the loss then it will test how it then does on all the examples".
# ============================================================================
"""A pair and a small set, as tensegrity training sees them."""
from __future__ import annotations

import copy
import math
import time

import torch

from ...pairs.inverse_share import combine


def _copied(value):
    """Intention: a copy to put back — a deque of kept examples copied as a deque (the examples in it are never changed in place), anything else copied whole."""
    if type(value).__name__ == "deque":
        return copy.copy(value)
    return copy.deepcopy(value, _kept_tensors([value]))


def _kept_tensors(values) -> dict:
    """Intention: every tensor held in lists and deques among these values, mapped to itself — kept examples are never changed in place, so copies can share them."""
    memo = {}
    for value in values:
        if isinstance(value, (list, tuple)) or type(value).__name__ == "deque":
            for item in value:
                if isinstance(item, torch.Tensor):
                    memo[id(item)] = item
                elif isinstance(item, (list, tuple)):
                    memo.update({id(t): t for t in item if isinstance(t, torch.Tensor)})
    return memo


def _quick(net) -> dict:
    """Intention: one network's quick copy — its weights and optimizer state as tensors, and the rest of it copied without the network."""
    keep = {id(net.model): net.model, id(net.optimizer): net.optimizer, **_kept_tensors(vars(net).values())}
    return {"model": net.model, "optimizer": net.optimizer,
            "shapes": {k: tuple(v.shape) for k, v in net.model.state_dict().items()},
            "weights": {k: v.detach().clone() for k, v in net.model.state_dict().items()},
            "optimizer_state": copy.deepcopy(net.optimizer.state_dict()),
            "rest": {k: (copy.copy(v) if type(v).__name__ == "deque" else copy.deepcopy(v, dict(keep)))
                     for k, v in vars(net).items() if k not in ("model", "optimizer")}}


def _same(net, quick: dict) -> bool:
    """Intention: whether a network is still the one checkpointed, with the same shapes."""
    return (net.model is quick["model"] and net.optimizer is quick["optimizer"]
            and {k: tuple(v.shape) for k, v in net.model.state_dict().items()} == quick["shapes"])


def _back(net, quick: dict) -> None:
    """Intention: a network put back to its quick copy — weights and optimizer copied in, the rest replaced."""
    with torch.no_grad():
        for k, v in net.model.state_dict().items():
            v.copy_(quick["weights"][k])
    net.optimizer.load_state_dict(copy.deepcopy(quick["optimizer_state"]))
    keep = {id(net.model): net.model, id(net.optimizer): net.optimizer,
            **_kept_tensors(quick["rest"].values())}
    for k, v in quick["rest"].items():
        setattr(net, k, copy.copy(v) if type(v).__name__ == "deque" else copy.deepcopy(v, dict(keep)))
    # BUILD_LOG 654: the quick copy's guard was copied from the network at
    # the checkpoint; after a whole put-back that network is a let-go copy,
    # so the guard is pointed at the network it is put back on.
    _guard_follows(net)


def _guard_follows(net) -> None:
    """Intention: a network put back from the whole copy has its edit guard checking for IT.

    BUILD_LOG 654: the guard holds its network weakly; in the whole copy it
    can be copied before its network and keep pointing at the checkpoint's
    copy, which is let go when the round ends — then the guard reads None
    ("'NoneType' object has no attribute 'probe'"). Networks now grow
    during training, so this restore happens; the guard is pointed back at
    the network it guards.
    """
    import weakref
    controller = getattr(net, "controller", None)
    guard = getattr(getattr(controller, "bundle", None), "validation", None)
    if guard is not None and hasattr(guard, "_net"):
        guard._net = weakref.ref(net)


class TrainingBudgetExpired(TimeoutError):
    """Intention: defer unfinished training without treating it as learned."""


class PairTrainable:
    """A pop-network pair with a fixed small set: inputs and their target spreads."""

    def __init__(self, pair, inputs: torch.Tensor, spreads: torch.Tensor,
                 watched_inputs: torch.Tensor = None, watched_spreads: torch.Tensor = None) -> None:
        """Intention: the set is fixed for the whole round, so every measure is of the same examples.

        The watched examples are measured every time and never trained on
        (a concept's held-back pieces), so the map shows what each training
        does beyond what it was taught.
        """
        self.pair = pair
        self.deadline = None
        self.trials = 0
        self.inputs, self.spreads = inputs.float(), spreads.float()
        classes = self.spreads.size(1)
        self.watched_inputs = (watched_inputs.float() if watched_inputs is not None
                               else torch.empty(0, self.inputs.size(1)))
        self.watched_spreads = (watched_spreads.float() if watched_spreads is not None
                                else torch.empty(0, classes))

    def __len__(self) -> int:
        """Intention: how many examples in the set."""
        return int(self.inputs.size(0))

    def checkpoint(self) -> dict:
        """Everything the pair is, copied, so any training can be undone exactly.

        Intention: a whole copy, and beside it a quick one — each network's
        weights and optimizer state as tensors, and everything else it holds
        copied without the network — because a round goes back to its
        checkpoint hundreds of times. Measured 2026-09-20: going back by the
        whole copy was 37 of 88 seconds of a WARP turn.
        """
        # Intention (2026-10-04): a network pruned to no node is given its one
        # node BEFORE it is copied. The live train_eye step failed 11 of 17
        # runs on 2026-10-02 ("element 0 of tensors does not require grad")
        # because such a network answers a constant nought with nothing
        # behind it. Each step now adds a node back (PopNet._keep_one), but
        # every trial starts from this copy, so a copy with no node took the
        # node away again after every trial, and a round that kept nothing
        # left the network dead. Copied with its node, every trial and every
        # going back starts from a network that can learn.
        for side in ("normal", "inverse"):
            net = getattr(self.pair, side, None)
            if net is not None and hasattr(net, "_keep_one"):
                net._keep_one()
        return {"whole": copy.deepcopy(self.pair.__dict__),
                "quick": {side: _quick(getattr(self.pair, side)) for side in ("normal", "inverse")},
                "pair": {k: _copied(v) for k, v in self.pair.__dict__.items()
                         if k not in ("normal", "inverse")}}

    def restore(self, saved: dict) -> None:
        """The pair back exactly as it was checkpointed (the checkpoint itself is kept for next time).

        Intention: the quick way when each network is still the same
        network, of the same shape, as at the checkpoint; the whole copy
        when training grew or rebuilt one.
        """
        nets = [getattr(self.pair, side, None) for side in ("normal", "inverse")]
        if all(net is not None and _same(net, saved["quick"][side])
               for net, side in zip(nets, ("normal", "inverse"))):
            for net, side in zip(nets, ("normal", "inverse")):
                _back(net, saved["quick"][side])
            self.pair.__dict__.update({k: _copied(v) for k, v in saved["pair"].items()})
            return
        self.pair.__dict__.update(copy.deepcopy(saved["whole"]))
        # Intention: the networks just put back are exactly the checkpoint's,
        # so the quick copy is taken again from them, and the next restore is
        # quick again. (Measured 2026-09-20: once a network grew in one
        # training, every later restore of the round took the whole way.)
        # BUILD_LOG 927: the WHOLE quick copy is taken again, not only its
        # model and optimizer. Its "rest" still held the controller copied
        # from the network that was let go, whose `model` was that old
        # network's model; the next quick put-back then gave the live
        # network a controller editing a copy of the old model, whose edit
        # wrapper read a network that was gone (live 2026-10-29 seq 11770:
        # "the network this edit was for is gone", train_eye lost 767 s).
        for side in ("normal", "inverse"):
            net = getattr(self.pair, side)
            _guard_follows(net)
            saved["quick"][side] = _quick(net)

    def train(self, which: list, weights: list) -> None:
        """Each example trained as many times as its weight says — real steps.

        Intention: a weight is the number of trains (Andrew, 2026-09-19).
        Step s trains every example whose weight is above s; an example
        with a part left (a weight of 2.5 on its third step) counts only
        that part in the step, and a step made only of parts is that much
        of a step. So a weight of 20 is twenty steps, each seeing where the
        last one left the pair — not one step twenty times as big, which
        was measured to flatten a pair (#110). Nothing is held back from
        these steps (the set is the measure).
        """
        self.check_budget()
        which = torch.tensor([int(i) for i in which], dtype=torch.long)
        weights = torch.tensor([float(w) for w in weights])
        if which.numel() == 0 or float(weights.max()) <= 0.0:
            return
        steps = int(math.ceil(float(weights.max()) - 1e-9))
        for s in range(steps):
            share = (weights - s).clamp(0.0, 1.0)
            keep = share > 0.0
            if not bool(keep.any()):
                continue
            here = which[keep]
            self.pair.learn_soft(self.inputs[here], self.spreads[here], weights=share[keep],
                                 holdable=[False] * int(keep.sum()), rate=float(share[keep].mean()))

    def classes(self) -> int:
        """Intention: how many classes the pair answers."""
        return int(self.spreads.size(1))

    def watched_kinds(self) -> torch.Tensor:
        """Intention: which class each watched example mostly is."""
        return self.watched_spreads.argmax(dim=1)

    def check_budget(self) -> None:
        """Yield between model operations, never inside an optimizer step.

        Intention (2026-10-03, measured: a 20 s share ran 1014 s): the map
        that comes before the first trial is held to the time too — it was
        exempt, and on a live set mapping every example was most of the
        time. A part whose time runs out before any trial is taught as a
        weighted block instead (WarpEye.train_pending), so a turn still
        teaches something.
        """
        if self.deadline is not None and time.monotonic() >= self.deadline:
            raise TrainingBudgetExpired("eye training budget exhausted; examples retained")

    def _loss(self, inputs: torch.Tensor, spreads: torch.Tensor) -> torch.Tensor:
        """Intention: the pair's loss on each example, as it answers now."""
        if inputs.size(0) == 0:
            return torch.empty(0)
        normal = self.pair.normal.logits(inputs)
        inverse = self.pair.inverse.logits(inputs)
        both = combine(normal, inverse, self.pair.share.share)
        return -(spreads * torch.log_softmax(both, dim=1)).sum(dim=1).detach()

    def watched_losses(self) -> torch.Tensor:
        """Intention: the loss on every watched example — measured, never trained on."""
        return self._loss(self.watched_inputs, self.watched_spreads)

    def watched_right(self) -> float | None:
        """The share of the watched examples the pair answers with their own class now, or None with none watched.

        Intention (Andrew, 2026-11-01: "If there is no improvement from training there is a problem"; the area
        held_out_delta: "measure what a proposed pair actually changed against data it was not trained on"): the
        watched examples are never trained on, so how many of them are right is what the concept has really learned —
        the set's own right share only says how well it fits what it was shown.
        """
        if self.watched_inputs.size(0) == 0:
            return None
        normal = self.pair.normal.logits(self.watched_inputs)
        inverse = self.pair.inverse.logits(self.watched_inputs)
        both = combine(normal, inverse, self.pair.share.share)
        return float((both.argmax(dim=1) == self.watched_kinds()).float().mean())

    def kinds(self) -> torch.Tensor:
        """Intention: which class each example mostly is — so every class is brought down together."""
        return self.spreads.argmax(dim=1)

    def all_right(self) -> bool:
        """Intention: whether the pair now answers every example of the set with its own class — the desired goal."""
        normal = self.pair.normal.logits(self.inputs)
        inverse = self.pair.inverse.logits(self.inputs)
        both = combine(normal, inverse, self.pair.share.share)
        return bool((both.argmax(dim=1) == self.kinds()).all())

    def losses(self) -> torch.Tensor:
        """Intention: the pair's loss on every example of the set, as it answers now."""
        return self._loss(self.inputs, self.spreads)
