# WARP3/projects/behemoth_eye/pairs/rest.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/rest.py
#  Used by   : pairs/pop_net.py (every network enlists when made, says when
#              it has taken a step, and wakes its statistics before one);
#              eye/warp_eye.py (rests the idle ones each time the Eye is saved).
#  Uses      : torch; stdlib weakref.
#  Description:
#    A network's optimizer state is its learning in motion — two more copies
#    of every weight (AdamW's running means). It is kept while the network is
#    learning and losslessly packed when the network has not learned for a
#    whole turn (from one save of the Eye to the next). Its moments and step
#    counts are restored before the next update and included in checkpoints.
#    The list of networks is weak, so it never keeps one alive, and it is one
#    list however many names this package is imported under.
#    A resting network's epoch statistics (how its nodes fired, kept by the
#    tested pop network as full node-by-node tables) are also packed down to
#    the entries that are not nought — exactly, nothing is lost — and opened
#    back out before it next learns.
#  User intention (Andrew, 2026-10-02): "then lets fix it" — the memory. Measured
#    that day: 798 concept pairs held 7.7 GB on an 8 GB card, two thirds of it
#    optimizer state, though only a few of them learn at a time.
# ============================================================================
"""Optimizer state remembered compactly while a network is resting."""
from __future__ import annotations

import weakref

import torch

def _shared() -> "weakref.WeakSet":
    """The one list of networks, shared by both names this package is imported under.

    Intention: the WARP imports these files as `projects.behemoth_eye...` and
    the picture side as `behemoth_eye...` — two modules to Python, so a list
    kept here would be two lists, and a rest asked through one name would
    miss every network made through the other. Kept in sys.modules, as
    eye/warp_eye.py keeps its Eyes.
    """
    import sys
    import types
    holder = sys.modules.get("_pop_rest_registry")
    if holder is None:
        holder = types.ModuleType("_pop_rest_registry")
        holder.nets = weakref.WeakSet()
        sys.modules["_pop_rest_registry"] = holder
    return holder.nets


_NETS: "weakref.WeakSet" = _shared()


class _AtRest:
    """Intention (BUILD_LOG 2302): what the warp's room is told of - every network's learning state that resting
    would let go (kept exactly; opened back out before the network next learns)."""

    def would_free(self) -> int:
        """Intention: the bytes resting would let go now - the optimizer state of networks that did not learn this turn."""
        total = 0
        for net in list(_NETS):
            optimizer = getattr(net, "optimizer", None)
            if optimizer is not None and optimizer.state and not getattr(net, "_learned_since_rest", False):
                total += state_bytes(optimizer)
        return total

    def rest(self) -> None:
        """Intention: every idle network rested."""
        rest_idle()


def _tell_the_room() -> None:
    """Intention (BUILD_LOG 2302; Andrew 2026-11-26 22:26: "make sure it is all written in there"): every pop
    network in the process - concept pairs, adapters, the master, action pairs, the painter, the heads - is known
    here, so one telling covers them all: when the process must give memory back, idle networks' learning state is
    let go. Only between pieces of work (`calm`): a step in the middle of learning is using that state. Told once
    a process, however many names this package is imported under. With no warp beside it, nothing is told."""
    import sys
    registry = sys.modules["_pop_rest_registry"]
    if getattr(registry, "told", None) is not None:
        return
    try:
        from warp2.room.lets_go import HOLDINGS
    except ImportError:
        return
    registry.told = _AtRest()
    HOLDINGS.hold(registry.told, lambda r: r.would_free(), lambda r: r.rest(), "networks at rest", calm=True)


def enlist(net) -> None:
    """Intention: every network made is known here, without being held by it."""
    _NETS.add(net)
    net._learned_since_rest = False


def learned(net) -> None:
    """Intention: a step was taken, so this network is learning this turn."""
    net._learned_since_rest = True


def state_bytes(optimizer) -> int:
    """Intention: how much memory an optimizer's state holds."""
    return sum(int(v.numel()) * int(v.element_size()) for state in optimizer.state.values()
               for v in state.values() if torch.is_tensor(v))


# Intention: the four kinds of epoch statistics the tested pop network keeps.
_METRICS = ("usage_sums", "saturation_sums", "cofire_sums", "attention_sums")


def _bytes(tensor) -> int:
    """Intention: memory a tensor holds — a packed one counts its kept values and their places."""
    if tensor.layout == torch.sparse_coo:
        return int(tensor._values().numel()) * tensor.element_size() + int(tensor._indices().numel()) * 8
    return int(tensor.numel()) * tensor.element_size()


def pack(model) -> int:
    """A resting network's epoch statistics packed to their non-nought entries, on the CPU; bytes freed.

    Intention (2026-10-03, measured on the live runner): 14,162 tables of
    191 x 191 numbers (2 GB) sat in memory for networks that were not
    learning, most of each nought (only active nodes ever fire). Packed, the
    same numbers are kept exactly; `wake` opens them back out.
    """
    metrics = getattr(model, "_epoch_metrics", None)
    if metrics is None or getattr(model, "_metrics_packed", False):
        return 0
    freed = 0
    for name in _METRICS:
        tables = getattr(metrics, name, None)
        if not tables:
            continue
        packed = [t.detach().cpu().to_sparse() for t in tables]
        freed += sum(_bytes(t) for t in tables) - sum(_bytes(t) for t in packed)
        setattr(metrics, name, packed)
    model._metrics_packed = True
    return max(0, freed)


def wake(model) -> None:
    """Intention: a packed network's statistics opened back out, exactly, before it learns (they are moved to its device as it next fires)."""
    if not getattr(model, "_metrics_packed", False):
        return
    metrics = model._epoch_metrics
    for name in _METRICS:
        tables = getattr(metrics, name, None)
        if tables:
            setattr(metrics, name, [t.to_dense() for t in tables])
    model._metrics_packed = False


def rest(net) -> int:
    """Let an idle network's optimizer state go and pack its statistics; bytes freed (0 if it learned this turn).

    Intention: a network that learned this turn keeps its state, and its turn
    starts over; one that did not lets it go.
    """
    if getattr(net, "_learned_since_rest", False):
        net._learned_since_rest = False
        return 0
    freed = 0
    model = getattr(net, "model", None)
    if model is not None:
        freed += pack(model)
    optimizer = getattr(net, "optimizer", None)
    if optimizer is not None and optimizer.state:
        from .optimizer_memory import keep_optimizer
        before = state_bytes(optimizer)
        retained = keep_optimizer(optimizer)
        # Intention (BUILD_LOG 2167): never a negative count - a kept history is never more than it was.
        freed += max(0, before - retained)
    return freed


def rest_idle() -> dict:
    """Rest every idle network; how many there are, how many rested, and the memory freed."""
    nets = list(_NETS)
    freed, rested = 0, 0
    for net in nets:
        bytes_ = rest(net)
        if bytes_:
            freed += bytes_
            rested += 1
    if freed and torch.cuda.is_available():
        torch.cuda.empty_cache()
    return {"nets": len(nets), "rested": rested, "freed_mb": round(freed / 2**20, 1)}


_tell_the_room()
