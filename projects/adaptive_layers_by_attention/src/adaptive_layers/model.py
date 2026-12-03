# WARP3/projects/adaptive_layers_by_attention/src/adaptive_layers/model.py
#
# ============================================================================
#  Pathway   : WARP3/projects/adaptive_layers_by_attention/src/adaptive_layers/model.py
#  Used by   : projects/adaptive_layers_by_attention/front_rig/fronts.py
#              projects/adaptive_layers_by_attention/src/adaptive_layers/trainer.py
#  Uses      : math
#              dataclasses
#              torch
#              adaptive_layers.config
#              adaptive_layers.group_graph
#  Description:
#    bring a file up to a rule it was made before
#  User intention:
#    bring a file up to a rule it was made before (from: practice)
# ============================================================================
from __future__ import annotations

import math
from dataclasses import dataclass

import torch
from torch import nn

from adaptive_layers.config import GraphConfig, GroupingConfig, ModelConfig
from adaptive_layers.group_graph import (
    EditProposal,
    GraphState,
    GroupState,
    LevelState,
    NodeState,
    ProjectionState,
    average,
    compute_cohesion,
)

# ---------------------------------------------------------------------------
# Module-level constants
# ---------------------------------------------------------------------------

# Denominator clamp in attention weight normalisation — prevents division by zero.
# Also used as the floor when computing batch-relative activity so that a
# zero-mean batch does not cause a division-by-zero in the co-activation measure.
_ATTENTION_NORM_EPS: float = 1e-6
# Backwards-compatibility alias used by old config files and checkpoints.
# PopUpGraphModel is the canonical name.
_LEGACY_MODEL_NAME = "cofire_group_graph"


def _node_id(level: int, node_index: int) -> str:
    return f"L{level}_N{node_index}"


def _parse_node_id(node_id: str) -> tuple[int, int]:
    level_part, node_part = node_id.split("_", maxsplit=1)
    return int(level_part[1:]), int(node_part[1:])


def _group_id(level: int, anchor_index: int) -> str:
    return f"L{level}_A{anchor_index}"


@dataclass(slots=True)
class _EpochMetrics:
    usage_sums: list[torch.Tensor]
    saturation_sums: list[torch.Tensor]
    cofire_sums: list[torch.Tensor]
    attention_sums: list[torch.Tensor]
    batch_counts: list[int]


class ResidualBlock(nn.Module):
    def __init__(self, in_channels: int, out_channels: int, stride: int, dropout: float) -> None:
        super().__init__()
        self.conv1 = nn.Conv2d(
            in_channels,
            out_channels,
            kernel_size=3,
            stride=stride,
            padding=1,
            bias=False,
        )
        self.bn1 = nn.BatchNorm2d(out_channels)
        self.conv2 = nn.Conv2d(
            out_channels,
            out_channels,
            kernel_size=3,
            stride=1,
            padding=1,
            bias=False,
        )
        self.bn2 = nn.BatchNorm2d(out_channels)
        self.relu = nn.ReLU(inplace=True)
        self.dropout = nn.Dropout2d(dropout)

        if stride != 1 or in_channels != out_channels:
            self.shortcut = nn.Sequential(
                nn.Conv2d(in_channels, out_channels, kernel_size=1, stride=stride, bias=False),
                nn.BatchNorm2d(out_channels),
            )
        else:
            self.shortcut = nn.Identity()

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        identity = self.shortcut(inputs)
        outputs = self.relu(self.bn1(self.conv1(inputs)))
        outputs = self.dropout(outputs)
        outputs = self.bn2(self.conv2(outputs))
        outputs = outputs + identity
        return self.relu(outputs)


class ResidualFeatureExtractor(nn.Module):
    def __init__(self, stage_widths: list[int], stage_blocks: list[int], dropout: float) -> None:
        super().__init__()
        self.output_dim = stage_widths[-1]
        self.stem = nn.Sequential(
            nn.Conv2d(3, stage_widths[0], kernel_size=3, stride=1, padding=1, bias=False),
            nn.BatchNorm2d(stage_widths[0]),
            nn.ReLU(inplace=True),
        )

        stages: list[nn.Module] = []
        in_channels = stage_widths[0]
        for stage_index, (width, blocks) in enumerate(zip(stage_widths, stage_blocks, strict=True)):
            stride = 1 if stage_index == 0 else 2
            stages.append(self._make_stage(in_channels, width, blocks, stride, dropout))
            in_channels = width

        self.stages = nn.Sequential(*stages)
        self.pool = nn.AdaptiveAvgPool2d(1)

    def _make_stage(
        self, in_channels: int, out_channels: int, blocks: int, stride: int, dropout: float
    ) -> nn.Sequential:
        layers: list[nn.Module] = [ResidualBlock(in_channels, out_channels, stride, dropout)]
        for _ in range(1, blocks):
            layers.append(ResidualBlock(out_channels, out_channels, 1, dropout))
        return nn.Sequential(*layers)

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        outputs = self.stem(inputs)
        outputs = self.stages(outputs)
        outputs = self.pool(outputs)
        return torch.flatten(outputs, 1)


class SmallResNet(nn.Module):
    supports_compile = True

    def __init__(
        self, stage_widths: list[int], stage_blocks: list[int], num_classes: int, dropout: float
    ) -> None:
        super().__init__()
        self.features = ResidualFeatureExtractor(stage_widths, stage_blocks, dropout)
        self.classifier = nn.Linear(self.features.output_dim, num_classes)

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        return self.classifier(self.features(inputs))


class FullCoreBlockModel(nn.Module):
    """Dense fixed-architecture baseline model.

    All nodes at every level are permanently active — there is no adaptive
    masking, no grouping, and no ghost nodes.  ``active_group_count`` and
    ``active_level_count`` return ``max_levels`` as a structural constant so
    the analysis and trainer code can treat this and ``PopUpGraphModel``
    uniformly.  The model always reports ``supports_compile = True`` because
    it has no dynamic control flow that would break ``torch.compile``.
    """

    supports_compile = True

    def __init__(
        self,
        stage_widths: list[int],
        stage_blocks: list[int],
        num_classes: int,
        dropout: float,
        graph_config: GraphConfig,
    ) -> None:
        super().__init__()
        self.features = ResidualFeatureExtractor(stage_widths, stage_blocks, dropout)
        self.feature_dim = self.features.output_dim
        self.node_bank_size = graph_config.node_bank_size
        self.max_levels = graph_config.max_levels

        self.level_zero = nn.Linear(self.feature_dim, self.node_bank_size)
        self.level_layers = nn.ModuleList(
            [
                nn.Linear(self.node_bank_size, self.node_bank_size)
                for _ in range(self.max_levels - 1)
            ]
        )
        self.classifier = nn.Linear(self.node_bank_size * self.max_levels, num_classes)
        self.register_buffer("active_mask", torch.ones(self.max_levels, self.node_bank_size))

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        features = self.features(inputs)
        activations: list[torch.Tensor] = [torch.relu(self.level_zero(features))]
        current = activations[0]
        for layer in self.level_layers:
            current = torch.relu(layer(current))
            activations.append(current)
        stacked = torch.cat(activations, dim=1)
        return self.classifier(stacked)

    def active_parameter_count(self) -> int:
        return sum(parameter.numel() for parameter in self.parameters())

    def active_group_count(self) -> int:
        """Return the number of active groups (equal to max_levels for a dense model)."""
        return self.max_levels

    def active_level_count(self) -> int:
        """Return the number of active levels (all levels are always active)."""
        return self.max_levels


class PopUpGraphModel(nn.Module):
    """Adaptive sparse graph neural network whose structure evolves during training.

    Nodes are organised into *groups* that co-activate on similar inputs.  The
    network starts with a flat set of active nodes at level 0 and grows depth
    by *pushing* high-pressure groups to new levels via ``push_node``.

    **Forward pass — soft learnable gates:**
    Each node slot has a learnable scalar gate (``node_gates``, one per level)
    and each connection pair has a learnable scalar (``connection_gates``, one
    per level transition).  Both are passed through sigmoid and multiplied into
    the pre-activation so the full weight bank is always computed but ghost slots
    contribute essentially nothing (gate ≈ −8.0 → sigmoid ≈ 0.0003).  New nodes
    start at −4.0 (sigmoid ≈ 0.018) and earn signal through gradient.  This
    replaces the old hard index-select on ``active_mask`` with a smooth,
    differentiable gating that co-trains with the weights from the first step.

    ``active_mask`` and ``connection_mask`` are kept as non-learned structural
    buffers — the controller uses them for topology decisions (spare capacity,
    group membership, rebuild planning) but they do not enter the forward pass.

    Structural edits are applied through ``apply_edit(proposal)`` which
    dispatches to the appropriate internal mutation (``_create_node``,
    ``_pull_node``, ``_push_node``, ``_merge_groups``, ``_split_group``).
    Statistics for the controller are accumulated in EMA buffers and surfaced
    via ``_build_graph_state()`` (non-destructive peek) or
    ``consume_graph_state()`` (peek + reset accumulators).
    """

    supports_compile = True

    FULL_GRAPH_MODES = {"full_block", "full_core"}
    POPUP_GRAPH_MODES = {"group_graph", "pop_up_graph"}

    def __init__(
        self,
        stage_widths: list[int],
        stage_blocks: list[int],
        num_classes: int,
        dropout: float,
        graph_config: GraphConfig,
        grouping_config: GroupingConfig,
    ) -> None:
        super().__init__()
        self.graph_config = graph_config
        self.grouping_config = grouping_config
        self.features = ResidualFeatureExtractor(stage_widths, stage_blocks, dropout)
        self.feature_dim = self.features.output_dim
        self.num_classes = num_classes
        self.node_bank_size = graph_config.node_bank_size
        self.max_levels = graph_config.max_levels

        self.level_zero = nn.Linear(self.feature_dim, self.node_bank_size)
        self.level_weights = nn.ParameterList(
            [
                nn.Parameter(torch.empty(self.node_bank_size, self.node_bank_size))
                for _ in range(self.max_levels - 1)
            ]
        )
        self.level_biases = nn.ParameterList(
            [nn.Parameter(torch.zeros(self.node_bank_size)) for _ in range(self.max_levels - 1)]
        )
        for weight in self.level_weights:
            nn.init.kaiming_uniform_(weight, a=5**0.5)
        self.classifier = nn.Linear(self.node_bank_size * self.max_levels, num_classes)

        self.register_buffer("active_mask", torch.zeros(self.max_levels, self.node_bank_size))
        self.register_buffer(
            "connection_mask",
            torch.zeros(max(self.max_levels - 1, 1), self.node_bank_size, self.node_bank_size),
        )
        self.active_mask[0, : graph_config.initial_active_nodes] = 1.0

        # Soft learnable gates — one scalar per node slot per level, passed through
        # sigmoid in the forward pass.  Ghost slots start at -4.0 (sigmoid ≈ 0.018,
        # nearly silent).  Newly activated nodes also start here so the gate must
        # earn its way open via gradient.  Deactivated nodes are pushed to -8.0
        # (sigmoid ≈ 0.0003) so they contribute essentially nothing without a hard
        # mask flip.  This replaces the index-select on active_mask in the forward
        # pass with a soft, differentiable gate that co-trains with the weights.
        self.node_gates = nn.ParameterList(
            [nn.Parameter(torch.full((self.node_bank_size,), -4.0)) for _ in range(self.max_levels)]
        )
        # Warm-start the initially active node slots so they are not silent on step 1.
        with torch.no_grad():
            self.node_gates[0][: graph_config.initial_active_nodes] = 0.0

        # Connection gates — one scalar per (target, source) pair per level transition.
        # Inactive connections start at -8.0 (sigmoid ≈ 0.0003).  Active connections
        # set by _configure_connections_for_node start at 0.0 (sigmoid = 0.5).
        # Together with connection_mask (kept as the structural topology record for the
        # controller) these replace the hard weight * mask multiply in the forward pass.
        self.connection_gates = nn.ParameterList(
            [
                nn.Parameter(
                    torch.full((self.node_bank_size, self.node_bank_size), -8.0)
                )
                for _ in range(max(self.max_levels - 1, 1))
            ]
        )

        self.group_to_next_node: dict[str, int] = {}
        self.node_source_groups: dict[tuple[int, int], list[str]] = {}
        self.manual_dead_assignments: dict[str, set[int]] = {}
        self.last_graph_state = GraphState()
        # Per-level dead-slot counts, maintained incrementally so that
        # requires_external_rebuild is an O(1) flag check instead of a
        # torch.where scan on every proposal every batch.
        self._spare_capacity: list[int] = self._compute_spare_capacity()
        self._reset_epoch_metrics()
        if self._is_full_mode:
            self._initialize_full_block()

    def _compute_spare_capacity(self) -> list[int]:
        """Count inactive (dead) slots per level from the current active_mask."""
        return [
            int((self.active_mask[level] <= 0.5).sum().item())
            for level in range(self.max_levels)
        ]

    @property
    def _is_full_mode(self) -> bool:
        return str(self.graph_config.mode).lower() in self.FULL_GRAPH_MODES

    @property
    def _is_popup_mode(self) -> bool:
        return str(self.graph_config.mode).lower() in self.POPUP_GRAPH_MODES

    def _initialize_full_block(self) -> None:
        with torch.no_grad():
            self.active_mask.fill_(1.0)
            for level in range(self.max_levels - 1):
                self.connection_mask[level].fill_(1.0)
            # Push all gates to a warm value so they do not suppress signal.
            # 4.0 → sigmoid ≈ 0.982, effectively open without saturation.
            for gate in self.node_gates:
                gate.fill_(4.0)
            for gate in self.connection_gates:
                gate.fill_(4.0)

    def supports_edit(self, proposal: EditProposal) -> bool:
        if self._is_full_mode:
            return False
        return proposal.action in {
            "add_node",
            "push_node",
            "prune_node",
            "pull_node",
            "swap_dead_node",
            "merge_groups",
            "split_group",
        }

    def requires_external_rebuild(self, proposal: EditProposal) -> bool:
        if self._is_full_mode:
            return False
        if proposal.action == "add_node":
            level = proposal.level
            # New level entirely → matrices must grow.
            if level >= self.max_levels:
                return True
            # No dead slot at this level → bank is full, need a bigger one.
            return self._spare_capacity[level] <= 0
        if proposal.action == "push_node":
            target_level = proposal.level + 1
            if target_level >= self.max_levels:
                return True
            # Group already has a reserved pushed node — just re-activate in-place.
            if proposal.group_id in self.group_to_next_node:
                return False
            return self._spare_capacity[target_level] <= 0
        return False

    def _buffered_node_bank_target(self, required_size: int) -> int:
        # Rebuilds are expensive, so add inactive reserve capacity in chunks.
        buffer_step = max(32, self.node_bank_size // 2)
        target = max(required_size, self.node_bank_size + buffer_step)
        return min(self.graph_config.max_nodes, target)

    def plan_external_rebuild(self, proposal: EditProposal) -> dict[str, int | str]:
        if self._is_full_mode:
            return {
                "action": proposal.action,
                "target_node_bank_size": int(self.node_bank_size),
                "target_max_levels": int(self.max_levels),
            }

        target_node_bank_size = self.node_bank_size
        target_max_levels = self.max_levels

        if proposal.action == "add_node":
            target_level = proposal.level
            if target_level >= target_max_levels:
                target_max_levels = target_level + 1
            available_index = (
                None
                if target_level >= self.max_levels
                else self._first_available_dead_index(target_level)
            )
            if available_index is None:
                target_node_bank_size = self._buffered_node_bank_target(self.node_bank_size + 1)

        elif proposal.action == "push_node":
            target_level = proposal.level + 1
            if target_level >= target_max_levels:
                target_max_levels = target_level + 1
            if proposal.group_id not in self.group_to_next_node:
                available_index = (
                    0
                    if target_level >= self.max_levels
                    else self._first_available_dead_index(target_level)
                )
                if available_index is None:
                    target_node_bank_size = self._buffered_node_bank_target(
                        self.node_bank_size + 1
                    )

        return {
            "action": proposal.action,
            "target_node_bank_size": int(target_node_bank_size),
            "target_max_levels": int(target_max_levels),
        }

    def snapshot_growth_state(self) -> dict[str, object]:
        return {
            "node_bank_size": int(self.node_bank_size),
            "max_levels": int(self.max_levels),
            "state_dict": {
                name: tensor.detach().cpu().clone() for name, tensor in self.state_dict().items()
            },
            "group_to_next_node": dict(self.group_to_next_node),
            "node_source_groups": {
                f"{level}:{node_index}": list(group_ids)
                for (level, node_index), group_ids in self.node_source_groups.items()
            },
            "manual_dead_assignments": {
                group_id: sorted(dead_indices)
                for group_id, dead_indices in self.manual_dead_assignments.items()
            },
            "last_graph_state": self.last_graph_state,
        }

    def load_growth_state(self, snapshot: dict[str, object]) -> None:
        old_node_bank_size = int(snapshot.get("node_bank_size", self.node_bank_size))
        old_max_levels = int(snapshot.get("max_levels", self.max_levels))
        state_dict = {
            str(name): tensor
            for name, tensor in dict(snapshot.get("state_dict", {})).items()
            if isinstance(tensor, torch.Tensor)
        }

        feature_state = {
            name.split("features.", maxsplit=1)[1]: tensor
            for name, tensor in state_dict.items()
            if name.startswith("features.")
        }
        if feature_state:
            self.features.load_state_dict(feature_state, strict=False)

        with torch.no_grad():
            if "level_zero.weight" in state_dict:
                rows = min(self.level_zero.weight.size(0), state_dict["level_zero.weight"].size(0))
                columns = min(
                    self.level_zero.weight.size(1), state_dict["level_zero.weight"].size(1)
                )
                self.level_zero.weight[:rows, :columns].copy_(
                    state_dict["level_zero.weight"][:rows, :columns].to(
                        self.level_zero.weight.device
                    )
                )
            if "level_zero.bias" in state_dict:
                rows = min(self.level_zero.bias.size(0), state_dict["level_zero.bias"].size(0))
                self.level_zero.bias[:rows].copy_(
                    state_dict["level_zero.bias"][:rows].to(self.level_zero.bias.device)
                )

            for level in range(min(old_max_levels - 1, self.max_levels - 1)):
                weight_key = f"level_weights.{level}"
                bias_key = f"level_biases.{level}"
                if weight_key in state_dict:
                    rows = min(self.level_weights[level].size(0), state_dict[weight_key].size(0))
                    columns = min(self.level_weights[level].size(1), state_dict[weight_key].size(1))
                    self.level_weights[level][:rows, :columns].copy_(
                        state_dict[weight_key][:rows, :columns].to(self.level_weights[level].device)
                    )
                if bias_key in state_dict:
                    rows = min(self.level_biases[level].size(0), state_dict[bias_key].size(0))
                    self.level_biases[level][:rows].copy_(
                        state_dict[bias_key][:rows].to(self.level_biases[level].device)
                    )

            if "classifier.weight" in state_dict:
                old_classifier_weight = state_dict["classifier.weight"]
                for level in range(min(old_max_levels, self.max_levels)):
                    old_start = level * old_node_bank_size
                    new_start = level * self.node_bank_size
                    new_end = new_start + min(old_node_bank_size, self.node_bank_size)
                    self.classifier.weight[:, new_start:new_end].copy_(
                        old_classifier_weight[:, old_start : old_start + (new_end - new_start)].to(
                            self.classifier.weight.device
                        )
                    )
            if "classifier.bias" in state_dict:
                rows = min(self.classifier.bias.size(0), state_dict["classifier.bias"].size(0))
                self.classifier.bias[:rows].copy_(
                    state_dict["classifier.bias"][:rows].to(self.classifier.bias.device)
                )

            self.active_mask.zero_()
            if "active_mask" in state_dict:
                level_rows = min(self.active_mask.size(0), state_dict["active_mask"].size(0))
                node_columns = min(self.active_mask.size(1), state_dict["active_mask"].size(1))
                self.active_mask[:level_rows, :node_columns].copy_(
                    state_dict["active_mask"][:level_rows, :node_columns].to(
                        self.active_mask.device
                    )
                )

            self.connection_mask.zero_()
            if "connection_mask" in state_dict:
                level_rows = min(
                    self.connection_mask.size(0), state_dict["connection_mask"].size(0)
                )
                target_rows = min(
                    self.connection_mask.size(1), state_dict["connection_mask"].size(1)
                )
                source_columns = min(
                    self.connection_mask.size(2), state_dict["connection_mask"].size(2)
                )
                self.connection_mask[:level_rows, :target_rows, :source_columns].copy_(
                    state_dict["connection_mask"][:level_rows, :target_rows, :source_columns].to(
                        self.connection_mask.device
                    )
                )

            # Restore node_gates — one vector per level, shape (node_bank_size,).
            # New slots (beyond old bank size) stay at -4.0 (nearly silent).
            for level in range(self.max_levels):
                gate_key = f"node_gates.{level}"
                if gate_key in state_dict:
                    old_cols = min(self.node_gates[level].size(0), state_dict[gate_key].size(0))
                    self.node_gates[level][:old_cols].copy_(
                        state_dict[gate_key][:old_cols].to(self.node_gates[level].device)
                    )
                    # Slots beyond the old bank start silent.
                    if old_cols < self.node_gates[level].size(0):
                        self.node_gates[level][old_cols:].fill_(-4.0)

            # Restore connection_gates — one matrix per level transition,
            # shape (node_bank_size, node_bank_size).
            # New slots stay at -8.0 (no connection).
            for level_idx in range(len(self.connection_gates)):
                gate_key = f"connection_gates.{level_idx}"
                if gate_key in state_dict:
                    old_rows = min(
                        self.connection_gates[level_idx].size(0),
                        state_dict[gate_key].size(0),
                    )
                    old_cols = min(
                        self.connection_gates[level_idx].size(1),
                        state_dict[gate_key].size(1),
                    )
                    self.connection_gates[level_idx][:old_rows, :old_cols].copy_(
                        state_dict[gate_key][:old_rows, :old_cols].to(
                            self.connection_gates[level_idx].device
                        )
                    )

        self.group_to_next_node = {
            str(group_id): int(node_index)
            for group_id, node_index in dict(snapshot.get("group_to_next_node", {})).items()
            if int(node_index) < self.node_bank_size
        }
        restored_source_groups: dict[tuple[int, int], list[str]] = {}
        for packed_key, group_ids in dict(snapshot.get("node_source_groups", {})).items():
            level_text, node_text = str(packed_key).split(":", maxsplit=1)
            level = int(level_text)
            node_index = int(node_text)
            if level < self.max_levels and node_index < self.node_bank_size:
                restored_source_groups[(level, node_index)] = list(group_ids)
        self.node_source_groups = restored_source_groups
        self.manual_dead_assignments = {
            str(group_id): {int(index) for index in indices if int(index) < self.node_bank_size}
            for group_id, indices in dict(snapshot.get("manual_dead_assignments", {})).items()
        }
        restored_graph_state = snapshot.get("last_graph_state")
        if isinstance(restored_graph_state, GraphState):
            self.last_graph_state = restored_graph_state
        else:
            self.last_graph_state = GraphState()
        if self._is_full_mode:
            # Full-core/full-block mode stays dense across all levels and nodes.
            self._initialize_full_block()
        # Recompute spare-capacity counts from the restored mask so that
        # requires_external_rebuild reflects the new bank size immediately.
        self._spare_capacity = self._compute_spare_capacity()
        self._reset_epoch_metrics()

    def _reset_epoch_metrics(self) -> None:
        self._epoch_metrics = _EpochMetrics(
            usage_sums=[
                torch.zeros(self.node_bank_size, dtype=torch.float32)
                for _ in range(self.max_levels)
            ],
            saturation_sums=[
                torch.zeros(self.node_bank_size, dtype=torch.float32)
                for _ in range(self.max_levels)
            ],
            cofire_sums=[
                torch.zeros(self.node_bank_size, self.node_bank_size, dtype=torch.float32)
                for _ in range(self.max_levels)
            ],
            attention_sums=[
                torch.zeros(self.node_bank_size, self.node_bank_size, dtype=torch.float32)
                for _ in range(self.max_levels)
            ],
            batch_counts=[0 for _ in range(self.max_levels)],
        )

    def _ensure_epoch_metrics_device(self, device: torch.device) -> None:
        if self._epoch_metrics.usage_sums[0].device == device:
            return
        self._epoch_metrics = _EpochMetrics(
            usage_sums=[tensor.to(device) for tensor in self._epoch_metrics.usage_sums],
            saturation_sums=[tensor.to(device) for tensor in self._epoch_metrics.saturation_sums],
            cofire_sums=[tensor.to(device) for tensor in self._epoch_metrics.cofire_sums],
            attention_sums=[tensor.to(device) for tensor in self._epoch_metrics.attention_sums],
            batch_counts=list(self._epoch_metrics.batch_counts),
        )

    def _active_indices(self, level: int) -> list[int]:
        return torch.where(self.active_mask[level] > 0.5)[0].tolist()

    def _inactive_indices(self, level: int) -> list[int]:
        return torch.where(self.active_mask[level] <= 0.5)[0].tolist()

    def _deactivate_node(self, level: int, node_index: int) -> None:
        """Mask out one node slot and keep bookkeeping consistent.

        Sets ``active_mask[level, node_index]`` to 0, increments
        ``_spare_capacity``, and — for non-root levels — zeros the incoming
        connection row and removes the node from ``node_source_groups``.
        Also pushes the node's soft gate to -8.0 (sigmoid ≈ 0.0003) and its
        connection gate row to -8.0 so the forward pass treats it as silent
        without a hard index-select.
        This is the single authoritative place for node deactivation; every
        edit helper (pull_node, prune_node, split_group, merge_groups, …)
        delegates here so the invariants can never drift.
        """
        self.active_mask[level, node_index] = 0.0
        self._spare_capacity[level] += 1
        with torch.no_grad():
            self.node_gates[level][node_index] = -8.0
        if level > 0:
            self.connection_mask[level - 1, node_index].zero_()
            with torch.no_grad():
                self.connection_gates[level - 1][node_index].fill_(-8.0)
            self.node_source_groups.pop((level, node_index), None)

    def _activate_node(self, level: int, node_index: int) -> None:
        """Mark a ghost slot as active and keep ``_spare_capacity`` consistent.

        The counterpart of ``_deactivate_node``.  Does **not** zero or
        initialise weights — callers are responsible for weight setup before
        or after calling this.  Resets the node's soft gate to -4.0
        (sigmoid ≈ 0.018) so the node starts nearly silent and earns signal
        strength via gradient, regardless of whether it is new or reactivated.
        """
        self.active_mask[level, node_index] = 1.0
        self._spare_capacity[level] = max(0, self._spare_capacity[level] - 1)
        with torch.no_grad():
            self.node_gates[level][node_index] = -4.0

    def _accumulate_epoch_metrics(
        self,
        preactivations: list[torch.Tensor],
        activations: list[torch.Tensor],
        active_indices_list: list[torch.Tensor],
    ) -> None:
        self._ensure_epoch_metrics_device(activations[0].device)
        for level, (preactivation, activation, active_indices) in enumerate(
            zip(preactivations, activations, active_indices_list, strict=True)
        ):
            self._epoch_metrics.batch_counts[level] += 1
            if active_indices.numel() == 0:
                continue

            # active_indices comes from forward() via torch.where on active_mask (structural).
            # .detach() stops gradient flow into the metric accumulators.
            active_preactivation = preactivation.detach().index_select(1, active_indices)
            active_activation = activation.detach().index_select(1, active_indices)

            usage = active_activation.abs().mean(dim=0)
            saturation = torch.sigmoid(active_preactivation.abs() - 1.0).mean(dim=0)
            # Smooth co-activation measure: relative activity (activation / batch-mean).
            # Replaces the hard > threshold binary with a continuous [0, 2]-bounded
            # value — silent nodes (ReLU=0) score 0, nodes at the batch mean score 1,
            # strongly active nodes approach 2.  Co-activation between two nodes is
            # then proportional to how much both fired above their shared baseline.
            _batch_mean = active_activation.mean(dim=0).clamp_min(_ATTENTION_NORM_EPS)
            firing = (active_activation / _batch_mean).clamp(0.0, 2.0)
            cofire = (firing.transpose(0, 1) @ firing) / max(firing.shape[0], 1)
            attention_weights = active_activation.abs()
            attention_weights = attention_weights / attention_weights.sum(
                dim=1, keepdim=True
            ).clamp_min(_ATTENTION_NORM_EPS)
            attention = (attention_weights.transpose(0, 1) @ attention_weights) / max(
                attention_weights.shape[0], 1
            )
            self._epoch_metrics.usage_sums[level].index_add_(
                0, active_indices, usage.to(torch.float32)
            )
            self._epoch_metrics.saturation_sums[level].index_add_(
                0, active_indices, saturation.to(torch.float32)
            )
            self._epoch_metrics.cofire_sums[level][
                active_indices[:, None], active_indices[None, :]
            ] += cofire.to(torch.float32)
            self._epoch_metrics.attention_sums[level][
                active_indices[:, None], active_indices[None, :]
            ] += attention.to(torch.float32)

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        features = self.features(inputs)
        preactivations: list[torch.Tensor] = []
        activations: list[torch.Tensor] = []
        # active_mask indices are used only for metric accumulation and the
        # classifier index-select optimisation — they play no role in the
        # gradient computation of the node activations themselves.
        level_active_indices: list[torch.Tensor] = []

        # Level 0 — full bank, soft-gated.
        # sigmoid(node_gates[0]) gives a per-node scale in (0, 1).
        # Ghost slots have gate ≈ -8.0 (sigmoid ≈ 0.0003); active nodes open
        # toward 1.0 as they accumulate gradient.  No index-select needed.
        gate_0 = torch.sigmoid(self.node_gates[0])            # (node_bank_size,)
        level_zero_pre_raw = torch.nn.functional.linear(
            features, self.level_zero.weight, self.level_zero.bias
        )                                                       # (batch, node_bank_size)
        level_zero_pre = level_zero_pre_raw * gate_0
        level_zero_act = torch.relu(level_zero_pre)
        preactivations.append(level_zero_pre)
        activations.append(level_zero_act)
        level_active_indices.append(torch.where(self.active_mask[0] > 0.5)[0])

        previous = level_zero_act
        for level in range(1, self.max_levels):
            gate_l = torch.sigmoid(self.node_gates[level])          # (node_bank_size,)
            conn_gate = torch.sigmoid(self.connection_gates[level - 1])  # (bank, bank)
            # Effective weight: W ⊙ conn_gate.  Inactive connections have
            # conn_gate ≈ 0.0003 so they contribute a negligible but
            # differentiable signal rather than a hard zero.
            effective_weight = self.level_weights[level - 1] * conn_gate
            pre_raw = torch.nn.functional.linear(
                previous, effective_weight, self.level_biases[level - 1]
            )
            pre = pre_raw * gate_l
            activation = torch.relu(pre)
            preactivations.append(pre)
            activations.append(activation)
            level_active_indices.append(torch.where(self.active_mask[level] > 0.5)[0])
            previous = activation

        if self.training:
            self._accumulate_epoch_metrics(preactivations, activations, level_active_indices)

        if isinstance(self.classifier, nn.Linear):
            # Index-select on structural-mask indices so the classifier only
            # multiplies the officially-active feature columns.  Inactive nodes
            # already output near-zero (gate ≈ 0.0003) but skipping them keeps
            # the classifier weight matrix from growing stale gradients on
            # ghost columns.
            active_feature_parts: list[torch.Tensor] = []
            active_classifier_columns: list[torch.Tensor] = []
            offset = 0
            for level, indices in enumerate(level_active_indices):
                if indices.numel() > 0:
                    active_feature_parts.append(activations[level].index_select(1, indices))
                    active_classifier_columns.append(indices + offset)
                offset += self.node_bank_size
            if active_feature_parts:
                active_stacked = torch.cat(active_feature_parts, dim=1)
                active_columns = torch.cat(active_classifier_columns).to(
                    self.classifier.weight.device
                )
                active_weight = self.classifier.weight.index_select(1, active_columns)
                return torch.nn.functional.linear(
                    active_stacked, active_weight, self.classifier.bias
                )
            return torch.zeros(
                features.size(0), self.num_classes, device=features.device, dtype=features.dtype
            )

        stacked = torch.cat(activations, dim=1)
        return self.classifier(stacked)

    def _metric_means(
        self,
    ) -> tuple[list[torch.Tensor], list[torch.Tensor], list[torch.Tensor], list[torch.Tensor]]:
        usage_means: list[torch.Tensor] = []
        saturation_means: list[torch.Tensor] = []
        cofire_means: list[torch.Tensor] = []
        attention_means: list[torch.Tensor] = []
        for level in range(self.max_levels):
            batches = max(self._epoch_metrics.batch_counts[level], 1)
            usage_means.append((self._epoch_metrics.usage_sums[level] / batches).cpu())
            saturation_means.append(
                (self._epoch_metrics.saturation_sums[level] / batches).cpu()
            )
            cofire_means.append((self._epoch_metrics.cofire_sums[level] / batches).cpu())
            attention_means.append((self._epoch_metrics.attention_sums[level] / batches).cpu())
        return usage_means, saturation_means, cofire_means, attention_means

    def _build_group_members(
        self,
        anchor: int,
        active_indices: list[int],
        usage: torch.Tensor,
        cofire: torch.Tensor,
        attention: torch.Tensor,
        membership_counts: dict[int, int],
    ) -> list[int]:
        attention_weight = min(max(float(self.grouping_config.attention_weight), 0.0), 1.0)

        def combined_affinity(candidate_index: int) -> float:
            return (1.0 - attention_weight) * float(
                cofire[anchor, candidate_index]
            ) + attention_weight * float(attention[anchor, candidate_index])

        # Score all candidates by affinity (not threshold-gated)
        scored = sorted(
            ((combined_affinity(idx), float(usage[idx]), idx) for idx in active_indices if idx != anchor),
            reverse=True,
        )
        members = [anchor]
        for aff, _, candidate_idx in scored:
            if membership_counts.get(candidate_idx, 0) >= self.grouping_config.max_memberships_per_node:
                continue
            # Effective threshold decays with group size so groups can reach min_group_size
            # naturally but must have stronger signal to keep growing beyond it.
            # At size < min_group_size: threshold = 0 (always add)
            # At size = min_group_size: threshold = cofire_threshold * 0.5
            # At size → max_group_size: threshold = cofire_threshold * 1.5 (harder to add)
            size_ratio = len(members) / max(self.grouping_config.max_group_size, 1)
            effective_threshold = float(self.grouping_config.cofire_threshold) * max(0.0, 2.0 * size_ratio - (float(self.grouping_config.min_group_size) / float(self.grouping_config.max_group_size)))
            if aff < effective_threshold:
                break  # all subsequent candidates have lower affinity — no point continuing
            members.append(candidate_idx)
        return members

    def _build_level_groups(
        self, level: int, usage: torch.Tensor, cofire: torch.Tensor, attention: torch.Tensor
    ) -> list[tuple[str, list[int]]]:
        active_indices = self._active_indices(level)
        if not active_indices:
            return []

        membership_counts = {index: 0 for index in active_indices}
        groups: list[tuple[str, list[int]]] = []
        seen_signatures: set[tuple[int, ...]] = set()
        anchors = sorted(active_indices, key=lambda index: float(usage[index]), reverse=True)
        for anchor in anchors:
            members = self._build_group_members(
                anchor, active_indices, usage, cofire, attention, membership_counts
            )
            if not members:
                continue
            signature = tuple(sorted(members))
            if signature in seen_signatures:
                continue
            seen_signatures.add(signature)
            groups.append((_group_id(level, anchor), members))
            for member in set(members):
                membership_counts[member] = membership_counts.get(member, 0) + 1

        covered = {member for _, members in groups for member in members}
        for index in active_indices:
            if index in covered:
                continue
            groups.append((_group_id(level, index), [index]))
        return groups

    def _group_cofire_strength(self, members: list[int], cofire: torch.Tensor) -> float:
        if len(members) < 2:
            return 0.0
        scores: list[float] = []
        for first_offset, first_member in enumerate(members):
            for second_member in members[first_offset + 1 :]:
                scores.append(float(cofire[first_member, second_member]))
        return average(scores)

    def _group_attention_strength(self, members: list[int], attention: torch.Tensor) -> float:
        if len(members) < 2:
            return 0.0
        scores: list[float] = []
        for first_offset, first_member in enumerate(members):
            for second_member in members[first_offset + 1 :]:
                scores.append(float(attention[first_member, second_member]))
        return average(scores)

    def _previous_group_ids(self, level: int, members: list[int]) -> list[str]:
        if level == 0:
            return []
        previous_group_ids: list[str] = []
        for member in members:
            previous_group_ids.extend(self.node_source_groups.get((level, member), []))
        return list(dict.fromkeys(previous_group_ids))

    def _build_graph_state(self) -> GraphState:
        """Snapshot the current graph topology and per-node statistics.

        This is a **non-destructive peek**: it reads accumulated epoch metrics
        (usage, saturation, co-fire, attention EMAs) and the mask tensors, but
        does *not* reset any accumulators.  Call ``consume_graph_state()``
        instead when you want a snapshot *and* a metric reset (e.g. at the
        start of each epoch's adaptation pass).

        The returned ``GraphState`` is also stored in ``self.last_graph_state``
        so that edit helpers (``_create_node``, ``_push_node``, …) can read
        the pre-edit topology without rebuilding.
        """
        usage_means, saturation_means, cofire_means, attention_means = self._metric_means()
        nodes: dict[str, NodeState] = {}
        groups: dict[str, GroupState] = {}
        levels: dict[int, LevelState] = {}
        projections: list[ProjectionState] = []

        for level in range(self.max_levels):
            level_groups = self._build_level_groups(
                level,
                usage_means[level],
                cofire_means[level],
                attention_means[level],
            )
            group_ids: list[str] = []
            pushed_node_ids: list[str] = []
            membership_lookup: dict[int, list[str]] = {}
            for group_id, members in level_groups:
                for member in members:
                    membership_lookup.setdefault(member, []).append(group_id)

            # Identify the dead sentinel per group.
            # The sentinel is an active node that acts as a directional signal for the group.
            # It bridges the two most divergent poles in the group — the pair of members with
            # the lowest mutual co-fire (most different from each other).  The sentinel is the
            # non-anchor member with the highest combined co-fire to both poles: it is the
            # switch between them, capable of signalling which direction the group is moving.
            # For small groups (only one non-anchor choice), that node is used directly.
            sentinel_per_group: dict[str, int] = {}
            cofire = cofire_means[level]
            for group_id, members in level_groups:
                if len(members) < 2:
                    continue  # single-member group: no spare member for sentinel role
                anchor_index = int(group_id.split("_A")[1])
                non_anchors = [m for m in members if m != anchor_index]
                if not non_anchors:
                    continue
                if len(non_anchors) == 1:
                    sentinel_per_group[group_id] = non_anchors[0]
                    continue
                # Find the two most divergent poles: lowest mutual co-fire among non-anchors.
                pole_a, pole_b = non_anchors[0], non_anchors[1]
                min_cf = float(cofire[pole_a, pole_b].item())
                for i, ma in enumerate(non_anchors):
                    for mb in non_anchors[i + 1 :]:
                        cf = float(cofire[ma, mb].item())
                        if cf < min_cf:
                            min_cf = cf
                            pole_a, pole_b = ma, mb
                # Sentinel = non-anchor node with highest combined co-fire to both poles.
                # If the group is too small to have a third candidate, use the pole that is
                # less strongly connected to the rest of the group (the more extreme one).
                candidates = [m for m in non_anchors if m != pole_a and m != pole_b]
                if candidates:
                    best_index = max(
                        candidates,
                        key=lambda m: float(cofire[m, pole_a].item())
                        + float(cofire[m, pole_b].item()),
                    )
                else:
                    pole_a_avg = average(
                        [float(cofire[pole_a, m].item()) for m in members if m != pole_a]
                    )
                    pole_b_avg = average(
                        [float(cofire[pole_b, m].item()) for m in members if m != pole_b]
                    )
                    best_index = pole_a if pole_a_avg <= pole_b_avg else pole_b
                sentinel_per_group[group_id] = best_index
            sentinel_indices: set[int] = set(sentinel_per_group.values())

            for member_index, member_group_ids in membership_lookup.items():
                node_id = _node_id(level, member_index)
                partner_cofire = cofire_means[level][member_index].clone()
                partner_cofire[member_index] = 0.0
                partner_attention = attention_means[level][member_index].clone()
                partner_attention[member_index] = 0.0
                cofire_redundancy = (
                    float(partner_cofire.max().item()) if partner_cofire.numel() > 0 else 0.0
                )
                attention_redundancy = (
                    float(partner_attention.max().item()) if partner_attention.numel() > 0 else 0.0
                )
                redundancy = max(cofire_redundancy, attention_redundancy)
                attention_mean = (
                    float(partner_attention.mean().item()) if partner_attention.numel() > 0 else 0.0
                )
                cofire_mean = float(partner_cofire.mean().item()) if partner_cofire.numel() > 0 else 0.0
                novelty = max(0.0, 1.0 - redundancy)
                nodes[node_id] = NodeState(
                    node_id=node_id,
                    level=level,
                    member_group_ids=member_group_ids,
                    source_group_ids=self.node_source_groups.get((level, member_index), []),
                    dead_for_group_ids=[],
                    usage_ema=float(usage_means[level][member_index]),
                    push_ema=float(
                        usage_means[level][member_index]
                        + saturation_means[level][member_index]
                        + novelty
                    ),
                    pull_ema=float(max(0, len(member_group_ids) - 1)) / max(1.0, float(getattr(self.grouping_config, "max_memberships_per_node", 3))),
                    novelty_ema=novelty,
                    saturation_ema=float(saturation_means[level][member_index]),
                    redundancy_ema=redundancy,
                    cofire_ema=cofire_mean,
                    attention_ema=attention_mean,
                    active=True,
                    dead=False,
                )

            member_sets = {group_id: set(members) for group_id, members in level_groups}
            for group_id, members in level_groups:
                node_ids = [_node_id(level, member) for member in members]
                previous_group_ids = self._previous_group_ids(level, members)
                member_set = member_sets[group_id]
                overlap_group_ids = [
                    other_group_id
                    for other_group_id, other_members in member_sets.items()
                    if other_group_id != group_id and not member_set.isdisjoint(other_members)
                ]
                pushed_node_id = None
                if group_id in self.group_to_next_node and level + 1 < self.max_levels:
                    pushed_index = self.group_to_next_node[group_id]
                    if float(self.active_mask[level + 1, pushed_index]) > 0.5:
                        pushed_node_id = _node_id(level + 1, pushed_index)
                        pushed_node_ids.append(pushed_node_id)
                        projections.append(
                            ProjectionState(
                                source_group_ids=[group_id],
                                target_node_id=pushed_node_id,
                                target_level=level + 1,
                            )
                        )
                cohesion = compute_cohesion(
                    [float(usage_means[level][member]) for member in members],
                    self.grouping_config.tightness,
                )
                cofire_strength = self._group_cofire_strength(members, cofire_means[level])
                attention_strength = self._group_attention_strength(members, attention_means[level])
                groups[group_id] = GroupState(
                    group_id=group_id,
                    level=level,
                    node_ids=node_ids,
                    dead_node_ids=(
                        [_node_id(level, sentinel_per_group[group_id])]
                        if group_id in sentinel_per_group
                        else []
                    ),
                    shared_dead_node_ids=[],
                    anchor_node_id=node_ids[0] if node_ids else None,
                    pushed_node_id=pushed_node_id,
                    parent_group_id=previous_group_ids[0] if previous_group_ids else None,
                    previous_group_ids=previous_group_ids,
                    overlap_group_ids=overlap_group_ids,
                    cohesion=(cohesion + attention_strength) / 2.0,
                    separation=max(0.0, 1.0 - (len(overlap_group_ids) / max(1, len(level_groups)))),
                    cofire_strength=cofire_strength,
                    attention_strength=attention_strength,
                    capacity_pressure=float(
                        average([float(usage_means[level][member]) for member in members])
                    ),
                )
                group_ids.append(group_id)
            levels[level] = LevelState(
                level=level, group_ids=group_ids, pushed_node_ids=pushed_node_ids
            )

        # Compute class coherence for each group from the classifier weight columns.
        # For each node at (level, node_index), the classifier weight column is
        # classifier.weight[:, level * node_bank_size + node_index], giving class contributions.
        # Summing absolute contributions across group nodes yields a class-score vector;
        # normalising and computing entropy gives coherence (1 = focused, 0 = uniform).
        # Skipped for co-training backbones where classifier has been replaced by nn.Identity.
        if isinstance(self.classifier, nn.Linear):
            clf_weight = self.classifier.weight.detach()  # (num_classes, node_bank_size * max_levels)
            num_classes = clf_weight.shape[0]
            max_entropy = math.log(max(num_classes, 2))
            for grp in groups.values():
                class_scores = torch.zeros(num_classes, device=clf_weight.device)
                for node_id in grp.node_ids:
                    node_lvl, node_idx = _parse_node_id(node_id)
                    col = node_lvl * self.node_bank_size + node_idx
                    if col < clf_weight.shape[1]:
                        class_scores += clf_weight[:, col].abs()
                total_score = float(class_scores.sum().item())
                if total_score > 1e-8:
                    probs = class_scores / total_score
                    entropy = float(-(probs * (probs + 1e-10).log()).sum().item())
                    grp.class_coherence = max(0.0, 1.0 - entropy / max_entropy)
                    grp.preferred_class = int(class_scores.argmax().item())
                else:
                    grp.class_coherence = 0.0
                    grp.preferred_class = -1

        self.last_graph_state = GraphState(
            nodes=nodes,
            groups=groups,
            levels=levels,
            projections=projections,
        )
        return self.last_graph_state

    def consume_graph_state(self) -> GraphState:
        state = self._build_graph_state()
        self._reset_epoch_metrics()
        return state

    def active_parameter_count(self) -> int:
        stem_parameters = sum(parameter.numel() for parameter in self.features.parameters())
        active_total = 0
        classifier_inputs = 0
        for level in range(self.max_levels):
            active_indices = self._active_indices(level)
            classifier_inputs += len(active_indices)
            if level == 0:
                active_total += len(active_indices) * (self.feature_dim + 1)
                continue
            for node_index in active_indices:
                connection_count = int(self.connection_mask[level - 1, node_index].sum().item())
                active_total += connection_count + 1
        classifier_parameters = classifier_inputs * self.num_classes + self.num_classes
        return stem_parameters + active_total + classifier_parameters

    def active_group_count(self) -> int:
        if not self.last_graph_state.groups:
            self._build_graph_state()
        return len(self.last_graph_state.groups)

    def active_level_count(self) -> int:
        return sum(1 for level in range(self.max_levels) if self._active_indices(level))

    def _configure_connections_for_node(
        self, target_level: int, target_node_index: int, source_group_ids: list[str]
    ) -> None:
        if target_level == 0:
            return
        source_mask = torch.zeros(self.node_bank_size, device=self.connection_mask.device)
        for source_group_id in source_group_ids:
            source_group = self.last_graph_state.groups.get(source_group_id)
            if source_group is None:
                continue
            for source_node_id in source_group.node_ids:
                source_level, source_node_index = _parse_node_id(source_node_id)
                if source_level == target_level - 1:
                    source_mask[source_node_index] = 1.0
        if source_mask.sum().item() == 0:
            active_previous = self._active_indices(target_level - 1)
            fallback = active_previous[: max(1, self.grouping_config.min_group_size)]
            if fallback:
                source_mask[fallback] = 1.0
        self.connection_mask[target_level - 1, target_node_index].zero_()
        self.connection_mask[target_level - 1, target_node_index] = source_mask
        with torch.no_grad():
            self.level_weights[target_level - 1][target_node_index].zero_()
            source_count = int(source_mask.sum().item())
            if source_count > 0:
                self.level_weights[target_level - 1][target_node_index][source_mask.bool()] = (
                    1.0 / source_count
                )
            self.level_biases[target_level - 1][target_node_index].zero_()
            # Open gates for active connections (0.0 → sigmoid = 0.5, ready to train).
            # Inactive connections keep their -8.0 floor so they contribute nothing.
            conn_gate_row = self.connection_gates[target_level - 1][target_node_index]
            conn_gate_row.fill_(-8.0)
            if source_count > 0:
                conn_gate_row[source_mask.bool()] = 0.0
        self.node_source_groups[(target_level, target_node_index)] = list(
            dict.fromkeys(source_group_ids)
        )

    def _first_available_dead_index(self, level: int) -> int | None:
        active_indices = set(self._active_indices(level))
        for dead_index in range(self.node_bank_size):
            if dead_index not in active_indices:
                return dead_index
        return None

    def _create_node(self, proposal: EditProposal) -> dict[str, object] | None:
        group = self.last_graph_state.groups.get(proposal.group_id)
        if group is None:
            return None
        level = proposal.level
        new_index = self._first_available_dead_index(level)
        if new_index is None:
            return None
        self._activate_node(level, new_index)
        anchor_node_id = group.anchor_node_id
        if level == 0:
            # Copy anchor weights + small perturbation so the node differentiates via training
            with torch.no_grad():
                if anchor_node_id is not None:
                    anchor_level, anchor_index = _parse_node_id(anchor_node_id)
                    if anchor_level == 0:
                        src_w = self.level_zero.weight.data[anchor_index]
                        noise_scale = src_w.std().item() * 0.1
                        self.level_zero.weight.data[new_index] = (
                            src_w + torch.randn_like(src_w) * noise_scale
                        )
                        self.level_zero.bias.data[new_index] = self.level_zero.bias.data[
                            anchor_index
                        ]
                    else:
                        nn.init.kaiming_uniform_(
                            self.level_zero.weight.data[new_index : new_index + 1], a=5**0.5
                        )
                        self.level_zero.bias.data[new_index].zero_()
                else:
                    nn.init.kaiming_uniform_(
                        self.level_zero.weight.data[new_index : new_index + 1], a=5**0.5
                    )
                    self.level_zero.bias.data[new_index].zero_()
        else:
            # Configure connections from group sources and let training shape the weights
            source_group_ids = group.previous_group_ids or [proposal.group_id]
            self._configure_connections_for_node(level, new_index, source_group_ids)
        return {
            "action": proposal.action,
            "group_id": proposal.group_id,
            "level": level,
            "node_id": _node_id(level, new_index),
            "reason": proposal.reason,
        }

    def _push_node(self, proposal: EditProposal) -> dict[str, object] | None:
        """Push the group's anchor node to the next level (depth growth)."""
        target_level = proposal.level + 1
        if target_level >= self.max_levels:
            return None
        if proposal.group_id in self.group_to_next_node:
            target_node_index = self.group_to_next_node[proposal.group_id]
            # If the reserved slot was inactive (e.g. after a pull), re-activating it
            # consumes a spare slot.
            _was_dead = float(self.active_mask[target_level, target_node_index]) <= 0.5
            if _was_dead:
                self._activate_node(target_level, target_node_index)
            else:
                # Already active (e.g. re-pushed after training warmed it up) — no capacity change.
                self.active_mask[target_level, target_node_index] = 1.0
        else:
            available_index = self._first_available_dead_index(target_level)
            if available_index is None:
                return None
            self.group_to_next_node[proposal.group_id] = available_index
            target_node_index = available_index
            self._activate_node(target_level, target_node_index)
        source_group_ids = list(proposal.payload.get("source_group_ids", [proposal.group_id]))
        if not source_group_ids:
            source_group_ids = [proposal.group_id]
        self._configure_connections_for_node(target_level, target_node_index, source_group_ids)
        return {
            "action": proposal.action,
            "group_id": proposal.group_id,
            "level": target_level,
            "node_id": _node_id(target_level, target_node_index),
            "reason": proposal.reason,
        }

    def _pull_node(self, proposal: EditProposal) -> dict[str, object] | None:
        """Pull the group's pushed node back (depth contraction).

        Removes the node at the next level that was pushed by this group.
        Resets the promotion record so future pressure can push again when warranted.
        """
        group = self.last_graph_state.groups.get(proposal.group_id)
        if group is None or group.pushed_node_id is None:
            return None
        level, node_index = _parse_node_id(group.pushed_node_id)
        if float(self.active_mask[level, node_index]) <= 0.5:
            return None
        self._deactivate_node(level, node_index)
        if level < self.max_levels - 1:
            self.connection_mask[level][:, node_index] = 0.0
        self.group_to_next_node.pop(proposal.group_id, None)
        return {
            "action": proposal.action,
            "group_id": proposal.group_id,
            "level": level,
            "node_id": group.pushed_node_id,
            "reason": proposal.reason,
        }

    def _merge_groups(self, proposal: EditProposal) -> dict[str, object] | None:
        """Dissolve the secondary group by retiring its anchor node.

        The primary group (proposal.group_id) is kept intact.  The secondary
        group (payload["target_group_id"]) loses its anchor, so on the next
        rebuild its remaining members will redistribute into neighbouring groups
        and eventually merge with the primary group naturally through co-fire.
        """
        secondary_id = str(proposal.payload.get("target_group_id", ""))
        secondary = self.last_graph_state.groups.get(secondary_id)
        if secondary is None or not secondary.anchor_node_id:
            return None
        anchor_id = secondary.anchor_node_id
        level, node_index = _parse_node_id(anchor_id)
        # Skip if the anchor is the only node (would eliminate the group entirely,
        # which could cause a size-zero group crash on next rebuild).
        if secondary.size <= 1:
            return None
        if float(self.active_mask[level, node_index]) <= 0.5:
            return None
        self._deactivate_node(level, node_index)
        if level < self.max_levels - 1:
            self.connection_mask[level][:, node_index] = 0.0
        # Remove stale group_to_next_node entry for the secondary group.
        # If secondary had pushed a node to the next level, that pushed node is now orphaned
        # (its source group is gone). Clean up the mapping to prevent dangling references.
        self.group_to_next_node.pop(secondary_id, None)
        return {
            "action": proposal.action,
            "group_id": proposal.group_id,
            "secondary_group_id": secondary_id,
            "level": level,
            "retired_node_id": anchor_id,
            "reason": proposal.reason,
        }

    def _split_group(self, proposal: EditProposal) -> dict[str, object] | None:
        """Retire the node with the lowest co-fire EMA from a low-cohesion group.

        Removing the weakest-linking node breaks the co-fire chain that holds the
        group together.  On the next rebuild the remaining nodes will form tighter,
        more coherent sub-groups.
        """
        group = self.last_graph_state.groups.get(proposal.group_id)
        if group is None or group.size < 2:
            return None
        candidates = []
        for node_id in group.node_ids:
            if node_id == group.anchor_node_id:
                continue  # always protect the anchor
            if node_id in group.dead_node_ids:
                continue  # sentinel transitions via swap_dead_node, not split
            node = self.last_graph_state.nodes.get(node_id)
            if node is None:
                continue
            level, node_index = _parse_node_id(node_id)
            if float(self.active_mask[level, node_index]) <= 0.5:
                continue
            # Select the node with least usage + attention: the weakest link
            # in both activity and co-attention is the split point.
            activity_score = node.usage_ema + node.attention_ema
            candidates.append((activity_score, level, node_index, node_id))
        if not candidates:
            return None
        _, level, node_index, node_id = sorted(candidates, key=lambda item: item[0])[0]
        self._deactivate_node(level, node_index)
        if level < self.max_levels - 1:
            self.connection_mask[level][:, node_index] = 0.0
        return {
            "action": proposal.action,
            "group_id": proposal.group_id,
            "level": level,
            "retired_node_id": node_id,
            "reason": proposal.reason,
        }

    def _retire_lowest_pressure_node(self, proposal: EditProposal) -> dict[str, object] | None:
        target_node_id = str(proposal.payload.get("target_node_id", ""))
        if target_node_id:
            node = self.last_graph_state.nodes.get(target_node_id)
            group = self.last_graph_state.groups.get(proposal.group_id)
            # Only use target if it's not the anchor and is currently active
            if node is not None and (group is None or target_node_id != group.anchor_node_id):
                level, node_index = _parse_node_id(target_node_id)
                if float(self.active_mask[level, node_index]) > 0.5:
                    self._deactivate_node(level, node_index)
                    if level < self.max_levels - 1:
                        self.connection_mask[level][:, node_index] = 0.0
                    # Clean up group_to_next_node if this was a pushed node
                    for _gid, _pidx in list(self.group_to_next_node.items()):
                        if _pidx == node_index:
                            tgt_level = int(_gid.split("_", maxsplit=1)[0][1:]) + 1
                            if tgt_level == level:
                                del self.group_to_next_node[_gid]
                                break
                    return {
                        "action": proposal.action,
                        "group_id": proposal.group_id,
                        "level": level,
                        "node_id": target_node_id,
                        "reason": proposal.reason,
                    }
        # Fall through to automatic selection if target not usable
        group = self.last_graph_state.groups.get(proposal.group_id)
        if group is None:
            return None
        candidates = []
        for node_id in group.node_ids:
            if node_id == group.anchor_node_id:
                continue
            if node_id in group.dead_node_ids:
                continue  # sentinel transitions via swap_dead_node, not retire
            level, node_index = _parse_node_id(node_id)
            if any(
                pushed_index == node_index
                and (int(pushed_group_id.split("_", maxsplit=1)[0][1:]) + 1) == level
                for pushed_group_id, pushed_index in self.group_to_next_node.items()
            ):
                continue
            if float(self.active_mask[level, node_index]) <= 0.5:
                continue
            node = self.last_graph_state.nodes.get(node_id)
            if node is None:
                continue
            # Select by combined usage + attention: the node contributing least
            # on both dimensions is the best candidate to go dormant.
            activity_score = node.usage_ema + node.attention_ema
            candidates.append((activity_score, level, node_index, node_id))
        if not candidates:
            return None
        _, level, node_index, node_id = sorted(candidates, key=lambda item: item[0])[0]
        self._deactivate_node(level, node_index)
        if level < self.max_levels - 1:
            self.connection_mask[level][:, node_index] = 0.0
        return {
            "action": proposal.action,
            "group_id": proposal.group_id,
            "level": level,
            "node_id": node_id,
            "reason": proposal.reason,
        }

    def apply_edit(self, proposal: EditProposal) -> dict[str, object] | None:
        if self._is_full_mode:
            return None
        if not self.last_graph_state.groups:
            self._build_graph_state()
        if proposal.action == "add_node":
            return self._create_node(proposal)
        if proposal.action == "push_node":
            return self._push_node(proposal)
        if proposal.action == "prune_node":
            return self._retire_lowest_pressure_node(proposal)
        if proposal.action == "pull_node":
            return self._pull_node(proposal)
        if proposal.action == "merge_groups":
            return self._merge_groups(proposal)
        if proposal.action == "split_group":
            return self._split_group(proposal)
        if proposal.action == "swap_dead_node":
            old_node_id = str(proposal.payload.get("old_dead_node_id", ""))
            new_node_id = str(proposal.payload.get("new_dead_node_id", ""))
            if not old_node_id or not new_node_id:
                return None
            level, node_index = _parse_node_id(old_node_id)
            if float(self.active_mask[level, node_index]) <= 0.5:
                return None
            self._deactivate_node(level, node_index)
            if level < self.max_levels - 1:
                self.connection_mask[level][:, node_index] = 0.0
            return {
                "action": proposal.action,
                "group_id": proposal.group_id,
                "level": level,
                "retired_node_id": old_node_id,
                "new_dead_node_id": new_node_id,
                "reason": proposal.reason,
            }
        return None


# Backwards-compatibility alias — old config files and checkpoints used the
# name "cofire_group_graph".  New code should use PopUpGraphModel directly.
CofireGroupGraphModel = PopUpGraphModel


def build_model(
    config: ModelConfig,
    num_classes: int,
    graph_config: GraphConfig | None = None,
    grouping_config: GroupingConfig | None = None,
) -> nn.Module:
    if config.name == "small_resnet":
        return SmallResNet(
            stage_widths=config.stage_widths,
            stage_blocks=config.stage_blocks,
            num_classes=num_classes,
            dropout=config.dropout,
        )
    if config.name in {"full_core_block", "full_block_graph"}:
        if graph_config is None:
            raise ValueError("Graph config is required for the full_core_block model.")
        return FullCoreBlockModel(
            stage_widths=config.stage_widths,
            stage_blocks=config.stage_blocks,
            num_classes=num_classes,
            dropout=config.dropout,
            graph_config=graph_config,
        )
    if config.name in {"pop_up_graph", "cofire_group_graph"}:
        if graph_config is None or grouping_config is None:
            raise ValueError("Graph and grouping configs are required for the pop_up_graph model.")
        return PopUpGraphModel(
            stage_widths=config.stage_widths,
            stage_blocks=config.stage_blocks,
            num_classes=num_classes,
            dropout=config.dropout,
            graph_config=graph_config,
            grouping_config=grouping_config,
        )
    raise ValueError(f"Unsupported model '{config.name}'.")


class MultiHeadWrapper(nn.Module):
    """Wraps any single-head model for co-training on multiple datasets.

    The original classification head is replaced with one head per dataset.
    The backbone (everything up to the classifier) is shared and updated by
    the gradient signal from all datasets simultaneously.

    ``forward(x, dataset_index)`` routes each batch to the correct head and
    returns logits sized ``(batch, num_classes_for_that_dataset)``.

    The wrapper is transparent to the adaptive controller — all growth/drop
    logic operates on the backbone exactly as in single-dataset training.
    """

    def __init__(self, backbone: nn.Module, class_counts: list[int]) -> None:
        super().__init__()
        # Detach and store the backbone (everything except its classifier layer).
        # We replace the final linear head with a ModuleList of per-dataset heads.
        if not hasattr(backbone, "classifier"):
            raise ValueError(
                "MultiHeadWrapper requires the backbone to have a 'classifier' attribute "
                "(an nn.Linear). Got: " + type(backbone).__name__
            )
        in_features: int = backbone.classifier.in_features
        # Remove the original head — the backbone's forward() must NOT call it.
        # We monkey-patch forward to stop before the classifier and return features.
        backbone.classifier = nn.Identity()
        self.backbone = backbone
        self.heads = nn.ModuleList([nn.Linear(in_features, n) for n in class_counts])
        self.class_counts = class_counts

    # ------------------------------------------------------------------ #
    # Transparent delegation for the adaptive controller                   #
    # ------------------------------------------------------------------ #
    def __getattr__(self, name: str):
        try:
            return super().__getattr__(name)
        except AttributeError:
            return getattr(self.backbone, name)

    def forward(self, inputs: torch.Tensor, dataset_index: int = 0) -> torch.Tensor:
        features = self.backbone(inputs)
        return self.heads[dataset_index](features)

    def active_parameter_count(self) -> int:
        if hasattr(self.backbone, "active_parameter_count"):
            backbone_active = int(self.backbone.active_parameter_count())
        else:
            backbone_active = sum(p.numel() for p in self.backbone.parameters())
        heads_params = sum(p.numel() for head in self.heads for p in head.parameters())
        return backbone_active + heads_params


def build_multi_head_model(
    config: "ModelConfig",
    class_counts: list[int],
    graph_config: "GraphConfig | None" = None,
    grouping_config: "GroupingConfig | None" = None,
) -> MultiHeadWrapper:
    """Build a MultiHeadWrapper for co-training.

    Uses the maximum class count to build the temporary single-head backbone
    (the head is immediately replaced), then wraps it with one head per dataset.
    """
    # Build the backbone with a placeholder head size (immediately replaced).
    backbone = build_model(
        config,
        num_classes=max(class_counts),
        graph_config=graph_config,
        grouping_config=grouping_config,
    )
    return MultiHeadWrapper(backbone, class_counts)
