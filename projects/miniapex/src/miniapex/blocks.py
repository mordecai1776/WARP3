# Path: APEX/MiniAPEX/src/miniapex/blocks.py
#
# Used by: model.py
# Uses:    adaptive_layers.model (PopUpGraphModel), adaptive_layers.config
#
# Description:
#   The network used for EVERYTHING in APEX is the PopUp network. `popup_block`
#   wraps a PopUpGraphModel as a plain vector->vector module (swap its CNN stem
#   for Identity and rebuild level_zero for the input width), mirroring the
#   scalar-popup helper in uhe.encoder.tori_encoding. `make_block(kind, ...)`
#   now accepts only "popup"; old main-network fallbacks must not enter APEX.
#
# User intention: "the network used for everything will be the pop up network and
#   we will refine it as needed." PopUpGraph is the canonical network family;
#   node_bank/levels are the PopUp capacity knobs (refined per part).

from __future__ import annotations

from torch import nn


def popup_block(in_dim: int, out_dim: int, node_bank: int = 32, levels: int = 2) -> nn.Module:
    """A PopUpGraphModel configured as a vector(in_dim) -> vector(out_dim) net."""
    from adaptive_layers.config import GraphConfig, GroupingConfig
    from adaptive_layers.model import PopUpGraphModel

    gcfg = GraphConfig(
        node_bank_size=node_bank,
        initial_active_nodes=min(node_bank, max(4, node_bank // 2)),
        max_nodes=node_bank,
        max_levels=levels,
        push_node_strategy="first_member",
        connectivity_mode="previous_groups_only",
        test_level_limits=[levels],
    )
    m = PopUpGraphModel(
        stage_widths=[max(8, node_bank)], stage_blocks=[1], num_classes=out_dim,
        dropout=0.0, graph_config=gcfg, grouping_config=GroupingConfig(),
    )
    m.features = nn.Identity()
    m.feature_dim = in_dim
    m.level_zero = nn.Linear(in_dim, node_bank)
    nn.init.kaiming_uniform_(m.level_zero.weight, a=5 ** 0.5)
    nn.init.zeros_(m.level_zero.bias)
    return m


def make_block(kind: str, in_dim: int, out_dim: int, *, node_bank: int = 32,
               levels: int = 2, hidden: int = 256) -> nn.Module:
    if kind != "popup":
        raise ValueError(
            "MiniAPEX uses PopUpGraphModel everywhere; "
            f"unsupported block kind: {kind!r}"
        )
    return popup_block(in_dim, out_dim, node_bank=node_bank, levels=levels)
