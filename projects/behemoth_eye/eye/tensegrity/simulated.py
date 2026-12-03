# WARP3/projects/behemoth_eye/eye/tensegrity/simulated.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tensegrity/simulated.py
#  Used by   : tensegrity/influence.py (measure).
#  Uses      : torch (torch.func.functional_call), pairs/targets.py,
#              pairs/inverse_share.py (combine).
#  Description:
#    What training each unit would do, worked out instead of trained out.
#    The map measures, for every unit, the change in loss on every example
#    after training that unit `count` times from the checkpoint. Each of
#    those trainings is the optimizer's own Adam(W) steps, so they can be
#    done on a copy of the weights: the same steps, the same moments, the
#    same share moves, and nothing restored, because nothing was changed.
#    One unit is always also trained for real and compared; if the two
#    differ (a growth turn or an edit the copy cannot follow), the real way
#    is used for the whole table.
#  User intention (Andrew, 2026-11-08 14:55 / 15:03): tensegrity shows what
#    makes improvements so training goes to what helps - "use the best of
#    everything", "as deep as possible for all the knowledge before us".
#    Measured (BUILD_LOG, 2026-11-08): the simulated step reproduced the
#    measured map at correlation 1.0 for 1, 3, 10 and 20 trains.
# ============================================================================
"""The map's trainings, done on copies of the weights."""
from __future__ import annotations

import copy

import torch

from ...pairs import targets
from ...pairs.inverse_share import combine


class NetCopy:
    """One network's weights and Adam(W) moments, copied, stepped like the real optimizer.

    Intention: the smallest thing that takes the real step without touching the real network.
    """

    def __init__(self, net) -> None:
        self.model = net.model
        named = dict(net.model.named_parameters())
        self.names = [k for k, v in named.items() if v.requires_grad]
        self.fixed = {k: v.detach() for k, v in named.items() if not v.requires_grad}
        self.params = {k: named[k].detach().clone() for k in self.names}
        group = net.optimizer.param_groups[0]
        self.lr = float(group["lr"])
        self.eps = float(group.get("eps", 1e-8))
        self.wd = float(group.get("weight_decay", 0.0))
        self.b1, self.b2 = (float(b) for b in group.get("betas", (0.9, 0.999)))
        self.decoupled = isinstance(net.optimizer, torch.optim.AdamW)
        self.state = {}
        for k in self.names:
            st = net.optimizer.state.get(named[k], {})
            m, v = st.get("exp_avg"), st.get("exp_avg_sq")
            self.state[k] = (None if m is None else m.detach().clone(),
                             None if v is None else v.detach().clone(),
                             float(st.get("step", 0) or 0))

    def logits(self, inputs: torch.Tensor, grad: bool = False) -> torch.Tensor:
        """Intention: the copy's answer, as the real network would give it with these weights."""
        weights = {**self.fixed, **self.params}
        if grad:
            return torch.func.functional_call(self.model, weights, (inputs,)).float()
        with torch.no_grad():
            return torch.func.functional_call(self.model, weights, (inputs,)).float()

    def step(self, inputs: torch.Tensor, wanted: torch.Tensor, weights: torch.Tensor, rate: float) -> None:
        """One step on a weighted batch, the optimizer's own update with its rate times `rate`.

        Intention: as PopNet._step does it - the loss with each row's weight, the step's size
        multiplied for this step only. A weight with no gradient is left alone, as Adam leaves it.
        """
        for k in self.names:
            self.params[k].requires_grad_(True)
        loss = targets.soft_loss(self.logits(inputs, grad=True), wanted, weights)
        grads = torch.autograd.grad(loss, [self.params[k] for k in self.names], allow_unused=True)
        lr = self.lr * float(rate)
        with torch.no_grad():
            for k, g in zip(self.names, grads):
                p = self.params[k].detach()
                if g is None:
                    self.params[k] = p
                    continue
                m, v, s = self.state[k]
                m = torch.zeros_like(p) if m is None else m
                v = torch.zeros_like(p) if v is None else v
                if self.wd and not self.decoupled:
                    g = g + self.wd * p
                s += 1.0
                m = self.b1 * m + (1.0 - self.b1) * g
                v = self.b2 * v + (1.0 - self.b2) * g * g
                base = p * (1.0 - lr * self.wd) if (self.wd and self.decoupled) else p
                denom = (v / (1.0 - self.b2 ** s)).sqrt() + self.eps
                self.params[k] = base - (lr / (1.0 - self.b1 ** s)) * m / denom
                self.state[k] = (m, v, s)


class PairCopy:
    """Both networks and the share of a pair, copied.

    Intention: a unit's trainings, exactly as PairTrainable.train takes them, on the copy.
    """

    def __init__(self, pair) -> None:
        self.normal = NetCopy(pair.normal)
        self.inverse = NetCopy(pair.inverse)
        self.share = copy.deepcopy(pair.share)

    def train(self, inputs: torch.Tensor, spreads: torch.Tensor, which: list, weights: list) -> None:
        """Intention: step s trains every example whose weight is above s, a part counting as a part (trainable.py)."""
        import math
        which = torch.tensor([int(i) for i in which], dtype=torch.long)
        weights = torch.tensor([float(w) for w in weights])
        if which.numel() == 0 or float(weights.max()) <= 0.0:
            return
        for s in range(int(math.ceil(float(weights.max()) - 1e-9))):
            share = (weights - s).clamp(0.0, 1.0)
            keep = share > 0.0
            if not bool(keep.any()):
                continue
            here = which[keep]
            x, spread = inputs[here], spreads[here]
            self.share.test(self.normal.logits(x), self.inverse.logits(x), spread)
            rate = float(share[keep].mean())
            self.normal.step(x, spread, share[keep], rate)
            self.inverse.step(x, targets.inverse_of(spread), share[keep], rate)

    def losses(self, inputs: torch.Tensor, spreads: torch.Tensor) -> torch.Tensor:
        """Intention: the loss on each example as the copied pair would answer it (PairTrainable._loss)."""
        if inputs.size(0) == 0:
            return torch.empty(0)
        both = combine(self.normal.logits(inputs), self.inverse.logits(inputs), self.share.share)
        return -(spreads * torch.log_softmax(both, dim=1)).sum(dim=1).detach()


class ManyCopies:
    """One network copied once for every unit, all stepped together (torch.func.vmap).

    Intention: the units of a table are the same size and trained the same number of times,
    so their copies can take each step at once - the same numbers as one at a time (NetCopy),
    for the price of about one.
    """

    def __init__(self, net, units: int, probe: torch.Tensor, wanted: torch.Tensor) -> None:
        one = NetCopy(net)
        self.model, self.fixed, self.units = one.model, one.fixed, int(units)
        self.lr, self.eps, self.wd, self.b1, self.b2, self.decoupled = (
            one.lr, one.eps, one.wd, one.b1, one.b2, one.decoupled)
        # Intention: a weight the loss never reaches gets no gradient, and Adam leaves it alone
        # (no moment, no step); found once, as the real step would find it.
        for k in one.names:
            one.params[k].requires_grad_(True)
        loss = targets.soft_loss(one.logits(probe, grad=True), wanted)
        reached = torch.autograd.grad(loss, [one.params[k] for k in one.names], allow_unused=True)
        self.names = [k for k, g in zip(one.names, reached) if g is not None]
        self.fixed = {**self.fixed, **{k: one.params[k].detach() for k, g in zip(one.names, reached) if g is None}}
        self.params = {k: one.params[k].detach().unsqueeze(0).repeat(units, *[1] * one.params[k].dim())
                       for k in self.names}
        self.state = {}
        for k in self.names:
            m, v, s = one.state[k]
            p = self.params[k]
            self.state[k] = (torch.zeros_like(p) if m is None else m.unsqueeze(0).expand_as(p).clone(),
                             torch.zeros_like(p) if v is None else v.unsqueeze(0).expand_as(p).clone(), s)

    def _answer(self, weights: dict, x: torch.Tensor) -> torch.Tensor:
        return torch.func.functional_call(self.model, {**self.fixed, **weights}, (x,)).float()

    def logits(self, inputs: torch.Tensor, shared: bool = False) -> torch.Tensor:
        """Intention: every copy's answer - to its own rows [U, n, d], or to the same rows [n, d] when shared."""
        with torch.no_grad():
            return torch.func.vmap(self._answer, in_dims=(0, None if shared else 0))(self.params, inputs)

    def step(self, inputs: torch.Tensor, wanted: torch.Tensor, rate: float) -> None:
        """Every copy's own step on its own rows, the optimizer's update as in NetCopy.step.

        Intention: every row of a unit has the same weight here, and soft_loss scales weights to
        average one, so the plain mean is the same loss.
        """
        def loss(weights_of, x, t):
            return targets.soft_loss(self._answer(weights_of, x), t)
        grads = torch.func.vmap(torch.func.grad(loss))(self.params, inputs, wanted)
        lr = self.lr * float(rate)
        with torch.no_grad():
            for k in self.names:
                p, g = self.params[k], grads[k]
                m, v, s = self.state[k]
                if self.wd and not self.decoupled:
                    g = g + self.wd * p
                s += 1.0
                m = self.b1 * m + (1.0 - self.b1) * g
                v = self.b2 * v + (1.0 - self.b2) * g * g
                base = p * (1.0 - lr * self.wd) if (self.wd and self.decoupled) else p
                denom = (v / (1.0 - self.b2 ** s)).sqrt() + self.eps
                self.params[k] = base - (lr / (1.0 - self.b1 ** s)) * m / denom
                self.state[k] = (m, v, s)


def all_at_once(trainable, units: list, count: int, start: torch.Tensor, watched_start: torch.Tensor):
    """The two tables with every unit's copy stepped together; None when the units differ in size.

    Intention: the common case - every example on its own, or groups of one size - at the price
    of about one unit; each copy's share is moved by its own copy of the share, as the real pair's is.
    """
    import math
    sizes = {len(u) for u in units}
    if len(sizes) != 1 or not units or float(count) <= 0.0:
        return None
    pair = trainable.pair
    device = next(pair.normal.model.parameters()).device
    inputs, spreads = trainable.inputs.to(device), trainable.spreads.to(device)
    index = torch.tensor([[int(i) for i in u] for u in units], dtype=torch.long, device=device)
    x, spread = inputs[index], spreads[index]
    flipped = targets.inverse_of(spread.reshape(-1, spread.size(-1))).reshape(spread.shape)
    normal = ManyCopies(pair.normal, len(units), x[0], spread[0])
    inverse = ManyCopies(pair.inverse, len(units), x[0], flipped[0])
    shares = [copy.deepcopy(pair.share) for _ in units]
    for s in range(int(math.ceil(float(count) - 1e-9))):
        trainable.check_budget()
        part = min(1.0, float(count) - s)
        said_n, said_i = normal.logits(x), inverse.logits(x)
        for u, share in enumerate(shares):
            share.test(said_n[u], said_i[u], spread[u])
        normal.step(x, spread, part)
        inverse.step(x, flipped, part)
    amounts = torch.tensor([float(share.share) for share in shares], device=device)[:, None, None]

    def table(rows_in: torch.Tensor, rows_spread: torch.Tensor, before: torch.Tensor) -> torch.Tensor:
        if rows_in.size(0) == 0:
            return torch.zeros(len(units), 0)
        both = normal.logits(rows_in, shared=True) - amounts * inverse.logits(rows_in, shared=True)
        return (-(rows_spread[None] * torch.log_softmax(both, dim=2)).sum(dim=2)).cpu() - before[None]
    return (table(inputs, spreads, start),
            table(trainable.watched_inputs.to(device), trainable.watched_spreads.to(device), watched_start))


def simulated(trainable, units: list, count: int, start: torch.Tensor, watched_start: torch.Tensor) -> tuple:
    """The two tables of influence.measure, each unit trained on a copy.

    Intention: the same rows measure() would give, without restoring the pair once per unit -
    all units at once when they are alike, otherwise one copy at a time.
    """
    try:
        together = all_at_once(trainable, units, count, start, watched_start)
    except Exception as exc:  # fault: ok - a model vmap cannot carry is stepped one copy at a time
        if type(exc).__name__ == "TrainingBudgetExpired":
            raise
        together = None
    if together is not None:
        return together
    rows, watched = [], []
    device = next(trainable.pair.normal.model.parameters()).device
    inputs, spreads = trainable.inputs.to(device), trainable.spreads.to(device)
    w_inputs, w_spreads = trainable.watched_inputs.to(device), trainable.watched_spreads.to(device)
    for unit in units:
        trainable.check_budget()
        twin = PairCopy(trainable.pair)
        twin.train(inputs, spreads, unit, [float(count)] * len(unit))
        rows.append(twin.losses(inputs, spreads).cpu() - start)
        watched.append(twin.losses(w_inputs, w_spreads).cpu() - watched_start)
    return torch.stack(rows), torch.stack(watched)


def agree(worked: torch.Tensor, real: torch.Tensor) -> bool:
    """Whether a worked-out row is the real one.

    Intention: the difference must be small beside the change itself - a copy that missed a
    growth turn or an edit is off by about as much as the change.
    """
    # fault: ok - one part in a hundred of the change, and float noise below that
    return float((worked - real).norm()) <= 0.01 * float(real.norm()) + 1e-6
