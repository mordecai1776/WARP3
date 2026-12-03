# WARP3/projects/behemoth_eye/pairs/useful_growth.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/useful_growth.py
#  Used by   : pairs/pop_net.py (every grown node is started this way; when the
#              network stops improving, it grows where this says growth helps
#              most).
#  Uses      : pairs/node_reading.py; adaptive_layers group_graph.EditProposal;
#              torch.
#  Description:
#    Growth that is useful from its first step, and growth where it helps.
#    A new node starts with nothing coming in — so the answer does not change
#    at all — and with its outgoing weights pointed along the direction in
#    which the loss's gradient would pull hardest on what comes in: the top
#    singular direction of (the loss's gradient at the answer) x (what the node
#    would read). Its gate starts open. So it changes nothing at birth and
#    learns fastest from its first step. Where to grow is read the same way:
#    each level the network could grow on is scored by the largest such
#    singular value — how fast a new node there could cut the loss — and it
#    grows on the level that scores highest.
#  User intention (Andrew, 2026-10-01): "Growth that starts useful" and "Grow
#    where it helps" — and "throw in anything that works with the current
#    system". Research basis: GradMax (Evci et al., ICLR 2022), Firefly
#    neural architecture descent (Wu et al., NeurIPS 2020), Cascade-
#    Correlation (Fahlman & Lebiere, 1990).
# ============================================================================
"""New nodes that change nothing at birth and learn fastest, grown where they help most."""
from __future__ import annotations

import torch

from .node_reading import active, node_outputs


def gradient_map(model, entries: list, level: int):
    """Intention: Σ over recent batches of (dLoss/dAnswer)ᵀ x (what a node on `level` would read) — outputs x inputs; None without batches."""
    pieces = []
    was = model.training
    model.train(False)
    try:
        for inputs, loss_of, *_ in entries:
            features, levels, logits = node_outputs(model, inputs)
            logits = logits.detach().requires_grad_(True)
            try:
                with torch.enable_grad():
                    error = torch.autograd.grad(loss_of(logits), logits)[0]
            except (RuntimeError, ValueError):
                continue
            reads = features if level == 0 else levels[level - 1]
            pieces.append(error.detach().T @ reads.detach())
    finally:
        model.train(was)
    total, left_out = summed(pieces)
    if left_out:
        import logging
        logging.getLogger(__name__).warning("gradient_map: " + str(left_out) + " of " + str(len(pieces)) + " probe batches were of another shape and left out")
    return total


def summed(pieces: list) -> tuple:
    """Intention (2026-11-07): the sum of the pieces of the first piece's shape, and how many of another shape were
    left out - a piece of another shape used to be put IN PLACE of the sum so far."""
    total, left_out = None, 0
    for piece in pieces:
        if total is None:
            total = piece.clone()
        elif piece.shape == total.shape:
            total = total + piece
        else:
            left_out += 1
    return total, left_out


def pull(matrix) -> tuple:
    """Intention: the top singular value and its output-side direction — how hard, and along what, the loss pulls on a new node's incoming weights."""
    if matrix is None or matrix.numel() == 0:
        return 0.0, None
    left, values, _ = torch.linalg.svd(matrix.float(), full_matrices=False)
    return float(values[0]), left[:, 0]


def start_useful(model, level: int, index: int, matrix) -> bool:
    """Start a grown node: nothing coming in, gate open, outgoing along the loss's strongest pull (GradMax).

    Intention: the outgoing weights are scaled to the size of the answer's
    other columns, so the new node is neither louder nor quieter than its
    neighbours once it learns to fire.
    """
    _, direction = pull(matrix)
    if direction is None:
        return False
    bank = int(model.node_bank_size)
    column = level * bank + index
    weight = model.classifier.weight
    if column >= weight.shape[1]:
        return False
    with torch.no_grad():
        if level == 0:
            model.level_zero.weight[index].zero_()
            model.level_zero.bias[index].zero_()
        else:
            model.level_weights[level - 1][index].zero_()
            model.level_biases[level - 1][index].zero_()
        model.node_gates[level][index] = 0.0
        others = [level_ * bank + i for level_ in range(int(model.max_levels)) for i in active(model, level_)
                  if level_ * bank + i != column]
        size = float(weight[:, others].norm(dim=0).mean()) if others else 1.0
        weight[:, column] = direction.to(weight.device) * max(size, 1e-6)
    return True


def best_level(model, entries: list) -> tuple:
    """Intention: (level, score) — the level a new node would cut the loss fastest on, among levels in use and the one above the top."""
    in_use = [level for level in range(int(model.max_levels)) if active(model, level)]
    if not in_use:
        return 0, 0.0
    choices = sorted(set(in_use + [min(max(in_use) + 1, int(model.max_levels) - 1)]))
    scored = [(pull(gradient_map(model, entries, level))[0], level) for level in choices]
    score, level = max(scored)
    return level, score


def growth_at(model, level: int):
    """Intention: the controller's own growth proposal for that level — a node beside the busiest group there, or that group's anchor pushed up when the level above is empty."""
    from adaptive_layers.group_graph import EditProposal
    state = model.last_graph_state
    below = [g for g in state.groups.values() if g.level == level - 1] if level > 0 else []
    here = [g for g in state.groups.values() if g.level == level]
    use = lambda g: max((state.nodes[n].usage_ema for n in g.node_ids if n in state.nodes), default=0.0)
    if here:
        group = max(here, key=use)
        return EditProposal(action="add_node", group_id=group.group_id, level=level, score=1.0,
                            reason="grow_where_it_helps", payload={"source_group_ids": [group.group_id]})
    candidates = [g for g in below if g.anchor_node_id and g.pushed_node_id is None]
    if candidates:
        group = max(candidates, key=use)
        return EditProposal(action="push_node", group_id=group.group_id, level=group.level, score=1.0,
                            reason="grow_where_it_helps",
                            payload={"anchor_node_id": group.anchor_node_id, "source_group_ids": [group.group_id],
                                     "connectivity_mode": "previous_groups_only", "level_fanout": 1})
    return None
