# WARP3/projects/miniapex/tests/test_popup_canonical.py
# Pathway   : WARP3/projects/miniapex/tests/test_popup_canonical.py
# Used by   :
# Uses      :
# Description: Canonical tests ensuring the popup block behaves as expected within the ApexSystem.
# User intention: Validate that the 'popup' block type strictly enforces its structure and integrates seamlessly.

from __future__ import annotations

import pytest
import torch
from torch import nn

from adaptive_layers.model import PopUpGraphModel
from miniapex.blocks import make_block, popup_block
from miniapex.model import ApexSystem, pair_signal


class SliceEncoder(nn.Module):
    output_dim = 8

    def forward(self, raw: torch.Tensor) -> torch.Tensor:
        return raw[:, : self.output_dim]


def test_make_block_accepts_only_popup() -> None:
    block = make_block("popup", 8, 4, node_bank=4, levels=1)

    assert isinstance(block, PopUpGraphModel)
    assert isinstance(block.features, nn.Identity)
    assert block.level_zero.in_features == 8

    with pytest.raises(ValueError, match="PopUpGraphModel everywhere"):
        make_block("mlp", 8, 4)


def test_popup_block_forward_shape() -> None:
    block = popup_block(8, 4, node_bank=4, levels=1)
    out = block(torch.rand(2, 8))

    assert out.shape == (2, 4)


def test_pair_signal_subtracts_negative_branch() -> None:
    pos = torch.tensor([[2.0, 0.5], [-1.0, 4.0]])
    neg = torch.tensor([[0.5, 1.5], [2.0, -3.0]])

    assert torch.equal(pair_signal(pos, neg), torch.tensor([[1.5, -1.0], [-3.0, 7.0]]))


def test_miniapex_uses_popup_blocks_end_to_end() -> None:
    model = ApexSystem(
        SliceEncoder(),
        dim=8,
        out_dim=4,
        num_concepts=2,
        num_slots=2,
        slot_dim=4,
        master_dim=8,
        families=2,
        max_depth=1,
        block_kind="popup",
        node_bank=4,
        levels=1,
    )

    out, aux = model(torch.rand(2, 16))

    assert out.shape == (2, 4)
    assert isinstance(model.concept_loop.cpos, PopUpGraphModel)
    assert isinstance(model.action_loop.mpos, PopUpGraphModel)
    assert "concept_depth" in aux
    assert "action_depth" in aux
