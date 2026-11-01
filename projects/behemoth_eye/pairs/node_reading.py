# WARP2/projects/behemoth_eye/pairs/node_reading.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/pairs/node_reading.py
#  Used by   : pairs/compensate.py, pairs/importance.py, pairs/useful_growth.py.
#  Uses      : pairs/signed_model.py's forward (its steps, read out); torch.
#  Description:
#    What every node of a pop network does on some inputs: the front's
#    features and each level's node outputs, the same way the network's own
#    forward computes them (tanh nodes, soft gates, gated connections). The
#    parts that compensate, measure importance and grow read this.
#  User intention (Andrew, 2026-10-01): the pop network's change mechanisms
#    must deal with what the task needs — "add new parts in" if need be.
# ============================================================================
"""Each node's output on some inputs, read the way the network computes it."""
from __future__ import annotations

import torch


# Intention: the signed pop network's forward, step by step, keeping every
# level's node outputs (all bank slots; inactive ones are near zero by their
# gates). `keep_grad` keeps the graph so a caller can ask for gradients at the
# nodes (importance, growth); otherwise it is read without learning.
def node_outputs(model, inputs: torch.Tensor, keep_grad: bool = False) -> tuple:
    """(features, [level 0 outputs, level 1 outputs, ...], logits) for these inputs."""
    context = torch.enable_grad() if keep_grad else torch.no_grad()
    with context:
        features = model.features(inputs)
        pre = torch.nn.functional.linear(features, model.level_zero.weight, model.level_zero.bias)
        levels = [torch.tanh(pre * torch.sigmoid(model.node_gates[0]))]
        for level in range(1, model.max_levels):
            weight = model.level_weights[level - 1] * torch.sigmoid(model.connection_gates[level - 1])
            pre = torch.nn.functional.linear(levels[-1], weight, model.level_biases[level - 1])
            levels.append(torch.tanh(pre * torch.sigmoid(model.node_gates[level])))
        logits = model._classify(features, levels, [torch.where(model.active_mask[l] > 0.5)[0]
                                                    for l in range(model.max_levels)])
    return features, levels, logits


def active(model, level: int) -> list:
    """Intention: the active node indices on a level."""
    return torch.where(model.active_mask[level] > 0.5)[0].tolist()
