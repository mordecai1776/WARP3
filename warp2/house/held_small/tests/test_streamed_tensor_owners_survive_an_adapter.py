# Pathway: warp2/house/held_small/tests/test_streamed_tensor_owners_survive_an_adapter.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: FloatingLayerBuffer, torch, PEFT, accelerate.
# Intention: disk-streamed base tensors still reach their original layer after
# PEFT inserts base_layer into its path; idle base weights remain on meta.
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")
peft = pytest.importorskip("peft")


class _Base(torch.nn.Module):
    """Intention: one block whose projection can be wrapped by a real LoRA layer."""

    def __init__(self):
        """Intention: a small ordinary linear base, with a stable enclosing block."""
        super().__init__()
        self.block = torch.nn.Sequential()
        self.block.add_module("q_proj", torch.nn.Linear(3, 3, bias=False))

    def tie_weights(self):
        """Intention: this tiny model has no tied weights."""

    def forward(self, x):
        """Intention: run the projection and its optional adapter."""
        return self.block(x)


class _Door:
    """Intention: exact tiny tensors supplied in place of the persistent book."""

    def tensor(self, kept):
        """Intention: each read returns a fresh copy of the stored operand."""
        return kept.clone()


@pytest.mark.parametrize("disk_module", ["block", "block.q_proj"])
def test_streamed_base_keeps_its_owner_after_peft_wraps_it(disk_module):
    """Intention: wrapping a streamed layer preserves values and releases it after every forward."""
    from accelerate.utils import set_module_tensor_to_device
    from warp2.house.held_small.floating_buffer import FloatingLayerBuffer

    base = _Base()
    kept = {name: value.clone() for name, value in base.state_dict().items()}
    config = peft.LoraConfig(target_modules=["q_proj"], r=2, lora_alpha=4, init_lora_weights=False)
    ordinary_base = _Base()
    ordinary_base.load_state_dict(kept)
    ordinary = peft.get_peft_model(ordinary_base, config)
    adapter = {name: value.detach().clone() for name, value in ordinary.named_parameters() if "lora_" in name}

    base.block.q_proj.to("meta")
    owner = base.block.q_proj
    buffer = FloatingLayerBuffer(_Door(), kept, torch.float32, {disk_module: "disk"})
    buffer.fill_and_attach(base)
    streamed = peft.get_peft_model(base, config)
    for name, value in adapter.items():
        set_module_tensor_to_device(streamed, name, "cpu", value=value)
    assert base.block.q_proj.base_layer is owner
    x = torch.tensor([[1.0, -2.0, 3.0]])
    with torch.no_grad():
        expected = ordinary(x)
        for _ in range(2):
            assert torch.allclose(streamed(x), expected, atol=1e-6)
            assert owner.weight.is_meta
    assert buffer.loads == buffer.releases == 2
    assert all(not value.is_meta for name, value in streamed.named_parameters() if "lora_" in name)
