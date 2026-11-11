# WARP2/projects/behemoth_eye/pairs/compensate.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/compensate.py
#  Used by   : pairs/pop_net.py (wraps the model's apply_edit, so every edit —
#              tried by the guard or applied for real — is compensated).
#  Uses      : pairs/node_reading.py; torch; (stdlib) weakref.
#  Description:
#    When a node is removed, its work is folded into the remaining node that
#    best stands in for it. Over recent inputs the removed node's output is
#    fitted as (scale x another node's output + a constant); the other node
#    takes over its outgoing weights times the scale, and the constant goes
#    into the biases it fed. So removing a node changes the answer only by
#    what that fit could not explain — and the guard sees that, not the whole
#    loss of the node.
#  User intention (Andrew, 2026-10-01): "The point of the pop networks are to
#    have the smallest networks for the job." Research basis: Neuron Merging
#    (Kim et al., NeurIPS 2020) and Optimal Brain Surgeon (Hassibi & Stork,
#    1992) — compensate the remaining weights for what was removed.
# ============================================================================
"""Removing a node hands its work to the node that best stands in for it."""
from __future__ import annotations

import weakref

import torch

from .node_reading import active, node_outputs


def stand_in(outputs: torch.Tensor, gone: int, candidates: list) -> tuple:
    """The node that best explains the removed one, and how: (node, scale, constant, share explained).

    Intention: a least-squares line from each candidate's output to the
    removed node's output; the one that explains the most of its variation
    wins. With nothing to explain it by (no candidate varies), the removed
    node's mean is kept as a constant alone (node None, scale 0).
    (2026-10-09, fix 4.9, check C10): every candidate is fitted at once and
    read back once — it asked the card once per candidate.
    """
    target = outputs[:, gone]
    mean_t = target.mean()
    spread_t = ((target - mean_t) ** 2).mean()
    if not candidates or float(spread_t) <= 0.0:
        return (None, 0.0, float(mean_t), 0.0)
    others = outputs[:, list(candidates)]
    mean_o = others.mean(dim=0)
    centred = others - mean_o
    var_o = (centred ** 2).mean(dim=0)
    scale = (centred * (target - mean_t).unsqueeze(1)).mean(dim=0) / var_o.clamp(min=1e-12)
    constant = mean_t - scale * mean_o
    left = ((target.unsqueeze(1) - (scale * others + constant)) ** 2).mean(dim=0)
    explained = torch.where(var_o > 1e-12, 1.0 - left / spread_t, torch.full_like(left, -1.0))
    explained, scale, constant, mean_t = (v.tolist() for v in (explained, scale, constant, mean_t))
    best = (None, 0.0, float(mean_t), 0.0)
    for k, e, a, c in zip(candidates, explained, scale, constant):
        if e > best[3]:
            best = (k, float(a), float(c), float(e))
    return best


def _fold_out(model, level: int, gone: int, keep, scale: float, constant: float) -> None:
    """Intention: the answer's weights from the removed node go to its stand-in (times scale), and its constant part into the answer's bias."""
    bank = int(model.node_bank_size)
    weight, bias = model.classifier.weight, model.classifier.bias
    column = weight[:, level * bank + gone].clone()
    if keep is not None:
        weight[:, level * bank + keep] += scale * column
    bias += constant * column


def _fold_on(model, level: int, gone: int, keep, scale: float, constant: float) -> None:
    """Intention: the same for the next level's nodes the removed one fed — through the connection gates, opening a connection to the stand-in where there was none."""
    if level >= int(model.max_levels) - 1:
        return
    weight = model.level_weights[level]
    gates = model.connection_gates[level]
    feeds = weight[:, gone] * torch.sigmoid(gates[:, gone])
    targets = torch.where(feeds.abs() > 0)[0].tolist()
    # Intention (2026-10-09, fix 4.9, check C10): how open each fed node's gate
    # to the stand-in is, read back once for them all — not once per node.
    opens = torch.sigmoid(gates[:, keep]).tolist() if keep is not None else []
    for t in targets:
        model.level_biases[level][t] += constant * feeds[t]
        if keep is None or scale == 0.0:
            continue
        open_now = opens[t]
        if open_now > 0.01:
            weight[t, keep] += scale * feeds[t] / open_now
        else:
            gates[t, keep] = gates[t, gone]
            weight[t, keep] = scale * weight[t, gone]
            model.connection_mask[level, t, keep] = 1.0


def fold(model, level: int, gone: int, outputs: torch.Tensor) -> dict:
    """Hand the removed node's work to its stand-in, from its outputs measured before it was removed.

    Intention: `outputs` are the level's node outputs from BEFORE the edit
    (the edit silences the node, so they cannot be read after). Returns what
    was done, for the events.
    """
    candidates = [k for k in active(model, level) if k != gone]
    keep, scale, constant, explained = stand_in(outputs, gone, candidates)
    with torch.no_grad():
        _fold_out(model, level, gone, keep, scale, constant)
        _fold_on(model, level, gone, keep, scale, constant)
    return {"node": f"L{level}_N{gone}", "into": None if keep is None else f"L{level}_N{keep}",
            "explained": round(explained, 4)}


def compensating(apply_edit, model, inputs_of):
    """The model's apply_edit, wrapped: node outputs read before the edit, and any removed node folded after.

    Intention: `inputs_of()` gives the inputs to read the nodes on (the
    network's recent batches). Both the guard's trial and the controller's
    real edit call `model.apply_edit`, so both are compensated the same way —
    the guard judges the edit as it will really be applied.
    """
    return Compensating(apply_edit, model, inputs_of)


class Compensating:
    """A model's apply_edit with compensation, holding the model and the network weakly.

    Intention (2026-10-18, build log 326): HELD WEAKLY. This is set on the
    model itself, so holding the model, its bound apply_edit or the network's
    bound inputs_of strongly made a reference cycle through every pop
    network's weights: a concept pair let go was freed only when the garbage
    collector ran (child 13216: 408 runs, 317 s of a 31 min sitting). It was
    a plain function before, which a copy of the model shares as it is — so a
    copied model (eye/growth/fork.py) edited the original. A copy now rebinds
    to the copied model and network (see __deepcopy__).
    """

    compensating = True

    def __init__(self, apply_edit, model, inputs_of) -> None:
            """Intention: the three are kept as weak holds; a plain function is kept as it is (it holds no network)."""
            self._model = weakref.ref(model)
            self._edit = _weakly(apply_edit)
            self._inputs = _weakly(inputs_of)
            self._edit_func = getattr(apply_edit, "__func__", None)
            self._inputs_func = getattr(inputs_of, "__func__", None)

    def __call__(self, proposal):
            """Intention: the edit, with a removed node's work folded into its stand-in; an edit for a network that is gone is an error, never a silent no-op."""
            model, apply_edit, inputs_of = self._model(), self._edit(), self._inputs()
            if model is None or apply_edit is None or inputs_of is None:
                raise ReferenceError("the network this edit was for is gone")
            inputs = inputs_of()
            levels = node_outputs(model, inputs)[1] if inputs is not None else None
            result = apply_edit(proposal)
            gone = str((result or {}).get("retired_node_id", ""))
            if result is not None and gone and levels is not None:
                from adaptive_layers.model import _parse_node_id
                level, index = _parse_node_id(gone)
                if level < len(levels):
                    result = dict(result)
                    result["folded"] = fold(model, level, index, levels[level])
            return result

    def serves(self, model, owner) -> bool:
            """Whether this wrap edits `model` and reads its nodes on `owner`'s inputs, both still here.

            Intention (2026-11-02, BUILD_LOG 1088; live train_eye 11:10 UTC,
            "the network this edit was for is gone"): a pop network kept a wrap
            made for a network that was let go — it skipped re-wrapping because
            the model already said "compensating" — and the next edit lost the
            whole train_eye step. A network asks this before its turns and wraps
            again when the answer is no.
            """
            inputs = self._inputs()
            return (self._model() is model and self._edit() is not None
                    and inputs is not None and getattr(inputs, "__self__", owner) is owner)

    def __deepcopy__(self, memo):
            """A copy bound to the copied model and network when they are copied in the same copy, else to the same ones.

            Intention (2026-10-18, build log 326): copy.deepcopy puts each object
            it has started copying into `memo` before copying what it holds, so
            a model copied with its network finds both copies there.
            """
            def again(held, func):
                owner = getattr(held(), "__self__", None) if func is not None else None
                if owner is None:
                    return held()
                return func.__get__(memo.get(id(owner), owner))
            model = self._model()
            model = memo.get(id(model), model)
            copied = Compensating(again(self._edit, self._edit_func), model,
                                  again(self._inputs, self._inputs_func))
            memo[id(self)] = copied
            return copied


def _weakly(call):
    """A no-argument getter for `call` that does not keep its owner alive.

    Intention (2026-10-18, build log 326): a bound method is held by
    weakref.WeakMethod (it holds its object weakly); a plain function is held
    as it is — it holds no network.
    """
    if hasattr(call, "__self__") and hasattr(call, "__func__"):
        return weakref.WeakMethod(call)
    return lambda: call
