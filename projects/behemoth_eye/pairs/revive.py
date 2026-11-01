# WARP2/projects/behemoth_eye/pairs/revive.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/revive.py
#  Used by   : pairs/pop_net.py (on restore, before every step, at every
#              epoch turn, and after every step for dormant nodes).
#  Uses      : pairs/node_birth.py (silence_output), pairs/importance.py
#              (each node's reading, for refresh_dormant); the pop network's own
#              `_configure_connections_for_node` and adaptive_layers trainer's
#              `_reset_node_optimizer_state`; torch.
#  Description:
#    Finds active nodes whose incoming weights are all zero — nodes that can
#    never learn, because no gradient reaches them — and starts them again the
#    way the pop network starts a node: an entry node from a fresh draw, a
#    deeper node wired to the nodes it reads. Their output column is zeroed so
#    the answer does not jump; they earn their effect by training.
#    A network left with NO active node at all answers nought for everything
#    and cannot learn (no gradient reaches anything); `keep_one` starts one
#    entry node in it again. And a node gone dormant — its effect on the
#    loss under one node's share of the average — is started again, one a
#    step (`refresh_dormant`, 2026-10-09).
#  User intention (Andrew, 2026-10-01): networks that died must come back, and
#    the system must keep them from dying again without anyone noticing.
# ============================================================================
"""Bring back nodes that were left with nothing coming in."""
from __future__ import annotations

import hashlib

import torch

from .node_birth import silence_output


# Intention: a node is dead-born when every weight into it, its bias AND every
# weight out of it to the answer are exactly zero — then no gradient can ever
# reach it. (A node grown by pairs/useful_growth.py starts with nothing coming
# in but with weights going out, so gradient reaches it: it is not dead.)
# Before 2026-10-01 the outgoing side was not checked. Training never makes that happen by itself (weight decay only
# shrinks), so exact zeros mean an edit left it so. Looking for exact zeros
# keeps a quiet-but-alive node from being disturbed.
def dead_nodes(model) -> list:
    """Every (level, index) that is active but has nothing coming in."""
    found = []
    with torch.no_grad():
        return _dead_in(model, found)


# Intention: the scan itself, outside of autograd, over every level.
# 2026-10-08: the check is done for a whole level at once. It used to ask the
# graphics card about one node at a time, and a picture round's save spent
# over two minutes here (state/diagnostics/late_make_asked_image_*.txt). The
# answer is the same; only the number of round trips changed.
def _dead_in(model, found: list) -> list:
    """Every active node with all-zero incoming weights, bias and outgoing weights, appended to `found`."""
    mask = model.active_mask > 0.5
    bank = int(model.node_bank_size)
    out = model.classifier.weight
    for level in range(int(mask.shape[0])):
        weight = model.level_zero.weight if level == 0 else model.level_weights[level - 1]
        bias = model.level_zero.bias if level == 0 else model.level_biases[level - 1]
        found.extend(_dead_on_level(mask[level], weight, bias, out, level, bank))
    return found


# Intention: one level's dead nodes from three whole-level checks, so the
# graphics card is asked once per level, not once per node.
def _dead_on_level(active, weight, bias, out, level: int, bank: int) -> list:
    """(level, index) for every active node on this level with nothing in and nothing out."""
    rows = int(min(active.shape[0], weight.shape[0], bias.shape[0]))
    if rows == 0:
        return []
    dead = active[:rows] & (weight[:rows] == 0).reshape(rows, -1).all(dim=1) & (bias[:rows] == 0)
    columns = torch.arange(rows, device=out.device) + level * bank
    inside = columns < out.shape[1]
    silent = torch.ones(rows, dtype=torch.bool, device=out.device)
    if bool(inside.any()):
        silent[inside] = (out[:, columns[inside]] == 0).all(dim=0)
    dead = dead & silent.to(dead.device)
    return [(level, int(index)) for index in torch.where(dead)[0].tolist()]


# Intention: the same draw every time for the same network and node, so a
# revived network is the same network on every machine and every restart.
def _seed(name: str, level: int, index: int) -> int:
    """A seed from the network's name and the node's place."""
    digest = hashlib.blake2b(f"{name}:revive:{level}:{index}".encode(), digest_size=8).digest()
    return int.from_bytes(digest, "little") % (2**31)


# Intention: an entry node reads the front's features, so it starts the way
# the pop network starts every weight (kaiming, as `_create_node` does when it
# has no anchor); a deeper node reads the nodes before it, so the network's own
# wiring step connects it to its source group (or, failing that, the level
# before), exactly as a push does.
def _restart(model, level: int, index: int, name: str) -> None:
    """Start one node again, in place."""
    with torch.no_grad(), torch.random.fork_rng(devices=[]):
        torch.manual_seed(_seed(name, level, index))
        if level == 0:
            torch.nn.init.kaiming_uniform_(model.level_zero.weight.data[index:index + 1], a=5**0.5)
            model.level_zero.bias.data[index].zero_()
            return
    sources = list(model.node_source_groups.get((level, index), []))
    model._configure_connections_for_node(level, index, sources)


# Intention: one pass over the network: restart every dead-born node, clear its
# optimizer memory, silence its output. Returns the node ids it brought back
# so the caller can record them as events.
def active_count(model) -> int:
    """Intention: how many nodes the network has active, over all levels."""
    return int((model.active_mask > 0.5).sum().item())


def keep_one(model, optimizer=None, name: str = "") -> str:
    """Start one entry node in a network that has none; the node's id, or "" when it had some.

    Intention (measured 2026-10-03): the live master's inverse network had
    been pruned to 0 active nodes; its answer was then a constant nought with
    nothing behind it, and every master practice failed with "element 0 of
    tensors does not require grad". The entry node starts from a fresh draw
    seeded by the network's name (as `revive` starts one), nearly silent
    (the model's own start), its output column zeroed so the answer does not
    jump; it earns its effect by training.
    """
    if active_count(model) > 0:
        return ""
    index = 0
    _restart(model, 0, index, name)
    model._activate_node(0, index)
    node_id = f"L0_N{index}"
    silence_output(model, node_id)
    if optimizer is not None:
        from adaptive_layers.trainer import _reset_node_optimizer_state
        _reset_node_optimizer_state(model, optimizer, node_id)
    return node_id


def revive(model, optimizer=None, name: str = "") -> list:
    """Restart every active node that has nothing coming in."""
    found = dead_nodes(model)
    if not found:
        return []
    from adaptive_layers.trainer import _reset_node_optimizer_state
    revived = []
    for level, index in found:
        _restart(model, level, index, name)
        node_id = f"L{level}_N{index}"
        silence_output(model, node_id)
        if optimizer is not None:
            _reset_node_optimizer_state(model, optimizer, node_id)
        revived.append(node_id)
    return revived


# Intention (2026-10-09, fix 4.5): a node that has gone quiet is started
# again a little at a time, not only when its weights are exactly nought.
# Dormant: its first-order effect on the loss (pairs/importance.py) is under
# one node's share of the average — under mean / active nodes — a bar the
# network's own size sets, not a constant. One node per step at most (the
# quietest); its reading is set back to the average, so it is measured again
# before it could be refreshed again. ReDo (Sokar et al. 2023, arXiv
# 2302.12902); continual backprop (Dohare et al. 2024, Nature).
def refresh_dormant(model, optimizer, importance, name: str = "") -> str:
    """Start the quietest dormant node again, silent; its id, or "" when none is dormant."""
    least = importance.least(model)
    if len(least) < 2:
        return ""
    mean = sum(value for value, _, _ in least) / len(least)
    value, level, index = least[0]
    if mean <= 0.0 or value >= mean / len(least):
        return ""
    _restart(model, level, index, f"{name}:refresh:{int(importance.refreshed)}")
    node_id = f"L{level}_N{index}"
    silence_output(model, node_id)
    if optimizer is not None:
        from adaptive_layers.trainer import _reset_node_optimizer_state
        _reset_node_optimizer_state(model, optimizer, node_id)
    importance.levels[level][index] = mean
    importance.refreshed += 1
    return node_id
