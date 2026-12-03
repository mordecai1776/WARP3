# WARP3/projects/pop_growth_lab/lab/shaped_reading.py
#
# ============================================================================
#  Pathway   : WARP3/projects/pop_growth_lab/lab/shaped_reading.py
#  Used by   : lab/moves.py (attach_squash), tests.
#  Uses      : behemoth_eye/pairs/node_reading.py (node_outputs - read, and stood in for inside the lab's own
#              process only); torch; stdlib sys.
#  Description:
#    THE READINGS FOLLOW THE SHAPE. The Eye reads what each node gives out with node_outputs, which is tanh in its
#    code. A lab copy given another squashing shape was therefore read wrongly by everything that aims growth and
#    removal (the pulls, the shares, the stand-in for a removed node). Here a reader is put in node_outputs' place,
#    in this process only: for a network carrying a lab shape it reads the nodes with that shape; for every other
#    network it calls the Eye's own reader, unchanged. No file of the Eye is touched.
#  User intention (Andrew, 2026-11-27 15:57): "make a plan to get it all in then start to do so" - number 7.
# ============================================================================
"""Inside the lab's process, node readings use the shape the network's copy was given."""
from __future__ import annotations

import sys

import torch

from behemoth_eye.pairs import node_reading

EYES_OWN = node_reading.node_outputs


def shaped_outputs(model, inputs, keep_grad: bool = False) -> tuple:
    """Intention: node_outputs for any network - the Eye's own reader unless this copy carries a lab shape, then
    the same steps with that shape where tanh stood."""
    squash = getattr(model, "_lab_squash_fn", None)
    if squash is None:
        return EYES_OWN(model, inputs, keep_grad)
    with (torch.enable_grad() if keep_grad else torch.no_grad()):
        features = model.features(inputs)
        pre = torch.nn.functional.linear(features, model.level_zero.weight, model.level_zero.bias)
        levels = [squash(pre * torch.sigmoid(model.node_gates[0]))]
        for level in range(1, model.max_levels):
            weight = model.level_weights[level - 1] * torch.sigmoid(model.connection_gates[level - 1])
            pre = torch.nn.functional.linear(levels[-1], weight, model.level_biases[level - 1])
            levels.append(squash(pre * torch.sigmoid(model.node_gates[level])))
        logits = model._classify(features, levels, [torch.where(model.active_mask[at] > 0.5)[0]
                                                    for at in range(model.max_levels)])
    return features, levels, logits


def read_with_shapes() -> int:
    """Intention: every loaded part that holds the Eye's reader by name now holds the lab's; how many were changed
    (0 when it was done already). Called when a copy is first given a shape."""
    changed = 0
    for module in list(sys.modules.values()):
        if module is not None and getattr(module, "node_outputs", None) is EYES_OWN:
            module.node_outputs = shaped_outputs
            changed += 1
    return changed
