# WARP3/projects/behemoth_eye/pairs/importance.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/importance.py
#  Used by   : pairs/pop_net.py (read after every step; at every epoch turn the
#              least important nodes are offered for removal, through the guard).
#  Uses      : pairs/signed_model.py (keeps each step's node outputs with their
#              gradients); adaptive_layers group_graph.EditProposal; torch.
#  Description:
#    How much each node matters to the task, measured while it trains: the
#    size of (node output x the loss's gradient at that output), averaged over
#    the batch and smoothed over steps — the first-order estimate of how much
#    the loss would change if the node were taken out. The controller decides
#    from how nodes fire together; this is the reading of the task, so the
#    network can offer for removal exactly the nodes the task does not need.
#  User intention (Andrew, 2026-10-01): "the ability should be the measure ...
#    it should prefer when smaller models do better." Research basis:
#    Molchanov et al., "Importance Estimation for Neural Network Pruning",
#    CVPR 2019 (first-order Taylor; >93% correlation with real removal cost).
# ============================================================================
"""Each node's first-order effect on the loss, and removal offered where it is least."""
from __future__ import annotations

import torch

# Intention: how much of each new step's reading goes into the running one —
# the same smoothing the controller uses for its own signals (0.9 of the old),
# so importance and the controller's pressure move at the same pace.
KEEP = 0.9


class Importance:
    """Per level, a running importance for every bank slot."""

    def __init__(self) -> None:
        """Intention: nothing known until the first step."""
        self.levels: list = []
        # Intention (2026-10-09, fix 4.5): how many dormant nodes were started
        # again (pairs/revive.py refresh_dormant) — each restart draws afresh.
        self.refreshed = 0

    def read(self, model) -> None:
        """Intention: after a step's backward pass, |output x gradient| per node, averaged over the batch, folded into the running reading."""
        kept = getattr(model, "last_activations", None)
        if not kept:
            return
        for level, activation in enumerate(kept):
            if activation.grad is None:
                continue
            now = (activation.detach() * activation.grad.detach()).abs().mean(dim=0).cpu()
            if level >= len(self.levels) or self.levels[level].shape != now.shape:
                while len(self.levels) <= level:
                    self.levels.append(None)
                self.levels[level] = now
            else:
                self.levels[level] = KEEP * self.levels[level] + (1.0 - KEEP) * now
        model.last_activations = None

    def least(self, model) -> list:
        """Intention: active nodes, least important first — (importance, level, index); nodes with no reading yet are left out."""
        out = []
        for level, reading in enumerate(self.levels):
            if reading is None or level >= int(model.max_levels):
                continue
            for index in torch.where(model.active_mask[level] > 0.5)[0].tolist():
                if index < reading.shape[0]:
                    out.append((float(reading[index]), level, int(index)))
        return sorted(out)


def removal(model, level: int, index: int):
    """Intention: the controller's own prune proposal aimed at this node, or None if it is an anchor or in no group (the controller protects anchors)."""
    from adaptive_layers.group_graph import EditProposal
    node_id = f"L{level}_N{index}"
    for group in model.last_graph_state.groups.values():
        if node_id in group.node_ids and node_id != group.anchor_node_id:
            return EditProposal(action="prune_node", group_id=group.group_id, level=level, score=1.0,
                                reason="least_important_to_the_task", payload={"target_node_id": node_id})
    return None
