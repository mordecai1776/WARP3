# WARP3/projects/behemoth_eye/pairs/signed_model.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/signed_model.py
#  Used by   : pairs/pop_net.py.
#  Uses      : pairs/pop_source.py (PopUpGraphModel); torch.
#  Description:
#    The pop network with nodes that run from -1 to 1. Everything else — the
#    graph, the gates, the growing, pruning, merging and splitting — is the
#    tested PopUpGraphModel, inherited unchanged. Only a node's activation
#    differs: tanh instead of ReLU. The growth statistics are read from how
#    STRONGLY a node fires (its size), so a node firing at -0.9 counts as busy,
#    as it should.
#  User intention (Andrew, 2026-09-19):
#    "the pop network should be made out of -1 to 1 nodes have the negative
#    output the inverse of those nodes" and "the pop networks in the warp need
#    this". The adaptive layers project itself is not changed.
# ============================================================================
"""PopUpGraphModel with -1..1 nodes."""
from __future__ import annotations

import torch

from .pop_source import PopUpGraphModel


class SignedPopUpGraphModel(PopUpGraphModel):
    """The tested pop network, with every node's output between -1 and 1.

    Intention: the forward pass is the parent's, line for line, with the one
    change marked. Kept whole here so the parent file stays exactly as tested.
    """

    def __init__(self, *args, features=None, **kwargs) -> None:
        """Intention: when a front is already given (ThroughFront), do not build and throw away the picture ResidualFeatureExtractor."""
        if features is None:
            super().__init__(*args, **kwargs)
            return
        scope = PopUpGraphModel.__init__.__globals__
        saved = scope["ResidualFeatureExtractor"]
        scope["ResidualFeatureExtractor"] = lambda *_a, **_k: features
        try:
            super().__init__(*args, **kwargs)
        finally:
            scope["ResidualFeatureExtractor"] = saved

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        """Intention: as PopUpGraphModel.forward, with tanh nodes and size-based statistics."""
        features = self.features(inputs)
        preactivations, activations, level_active_indices = [], [], []
        gate_0 = torch.sigmoid(self.node_gates[0])
        pre = torch.nn.functional.linear(features, self.level_zero.weight, self.level_zero.bias) * gate_0
        # CHANGED: tanh, so a node runs from -1 to 1 (was relu).
        activation = torch.tanh(pre)
        preactivations.append(pre)
        activations.append(activation)
        level_active_indices.append(torch.where(self.active_mask[0] > 0.5)[0])
        previous = activation
        for level in range(1, self.max_levels):
            gate_l = torch.sigmoid(self.node_gates[level])
            conn_gate = torch.sigmoid(self.connection_gates[level - 1])
            effective_weight = self.level_weights[level - 1] * conn_gate
            pre = torch.nn.functional.linear(previous, effective_weight,
                                             self.level_biases[level - 1]) * gate_l
            activation = torch.tanh(pre)
            preactivations.append(pre)
            activations.append(activation)
            level_active_indices.append(torch.where(self.active_mask[level] > 0.5)[0])
            previous = activation
        if self.training and torch.is_grad_enabled():
            # ADDED (2026-10-01): the node outputs are kept, with their
            # gradients, so pairs/importance.py can read each node's
            # first-order effect on the loss (activation x gradient).
            for activation in activations:
                if activation.requires_grad:
                    activation.retain_grad()
            self.last_activations = activations
        if self.training:
            # CHANGED: the controller's statistics read how strongly each node
            # fires. Its co-firing measure was written for nodes that are 0 or
            # above; a -1..1 node's size is the same reading for it.
            self._accumulate_epoch_metrics(preactivations, [a.abs() for a in activations],
                                           level_active_indices)
        return self._classify(features, activations, level_active_indices)

    def _classify(self, features, activations, level_active_indices) -> torch.Tensor:
        """Intention: the parent's classifier step, unchanged — only the active node columns are read."""
        if isinstance(self.classifier, torch.nn.Linear):
            parts, columns, offset = [], [], 0
            for level, indices in enumerate(level_active_indices):
                if indices.numel() > 0:
                    parts.append(activations[level].index_select(1, indices))
                    columns.append(indices + offset)
                offset += self.node_bank_size
            if parts:
                stacked = torch.cat(parts, dim=1)
                chosen = torch.cat(columns).to(self.classifier.weight.device)
                weight = self.classifier.weight.index_select(1, chosen)
                return torch.nn.functional.linear(stacked, weight, self.classifier.bias)
            return torch.zeros(features.size(0), self.num_classes,
                               device=features.device, dtype=features.dtype)
        return self.classifier(torch.cat(activations, dim=1))
