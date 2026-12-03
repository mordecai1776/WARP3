# WARP3/warp2/house/held_small/tests/test_a_streamed_base_loads_real_adapter_values.py
# Pathway   : warp2/house/held_small/tests/test_a_streamed_base_loads_real_adapter_values.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : TextRunner.load, AdapterOn, FloatingLayerBuffer, torch, PEFT.
# Description: both adapter loading routes retain real LoRA values beside an idle meta base.
# User intention: models run correctly from their kept small forms without keeping the expanded base.
import pytest
import torch
import peft
from safetensors.torch import load_file, save_file

from warp2.house.text_runner import TextRunner
from warp2.house.held_small.floating_buffer import FloatingLayerBuffer


class _Base(torch.nn.Module):
    """Intention: a tiny real LoRA target with a base tensor that can stream from disk."""
    def __init__(self):
        """Intention: a deterministic base for output comparison."""
        super().__init__()
        self.block = torch.nn.Sequential()
        self.block.add_module("q_proj", torch.nn.Linear(3, 3, bias=False))

    def tie_weights(self):
        """Intention: this model has no tied weights."""

    def forward(self, x):
        """Intention: exercise the actual PEFT/base forward hooks."""
        return self.block(x)


class _Door:
    """Intention: a tiny adapter book; base references are tensors too."""
    def __init__(self, weights):
        """Intention: retain exact saved adapter values."""
        self.weights = weights

    def tensor(self, kept):
        """Intention: a new real tensor on every book read."""
        return kept.detach().clone()

    def whole(self, adapter, files):
        """Intention: the saved adapter's complete small form."""
        return dict(self.weights)

    def still(self, adapter, files):
        """Intention: this fixture never rewrites the adapter during loading."""
        return True


@pytest.mark.parametrize("route", ["book", "file", "book-miss"])
@pytest.mark.parametrize("complete", [True, False])
@pytest.mark.parametrize("device", ["cpu", pytest.param("cuda", marks=pytest.mark.skipif(
    not torch.cuda.is_available(), reason="CUDA is unavailable"))])
def test_text_runner_loads_real_adapter_values_on_a_streamed_base(tmp_path, monkeypatch, route, complete, device):
    """Intention: no manual adapter materialization in the test; both production loading paths must do it."""
    from transformers import AutoTokenizer
    from warp2.room import split_load
    from warp2.house.held_small import adapter_on, door, model_files, text_base

    torch.manual_seed(11)
    original = _Base()
    kept = {name: value.clone() for name, value in original.state_dict().items()}
    config = peft.LoraConfig(target_modules=["q_proj"], r=2, lora_alpha=4, init_lora_weights=False)
    ordinary = peft.get_peft_model(original, config)
    adapter = tmp_path / "adapter"
    ordinary.save_pretrained(adapter)
    weights = load_file(str(adapter / "adapter_model.safetensors"))
    if not complete:
        del weights[next(iter(weights))]
        save_file(weights, str(adapter / "adapter_model.safetensors"))
    book_weights = dict(weights)
    if route == "book-miss" and complete:
        del book_weights[next(iter(book_weights))]
    book = _Door(book_weights)
    base = _Base()
    base.block.q_proj.to("meta")
    buffer = FloatingLayerBuffer(book, kept, torch.float32, {"block": "disk"})
    buffer.fill_and_attach(base)
    monkeypatch.setattr(split_load, "placement", lambda *a: {"where": "part on disk", "kwargs": {}})
    monkeypatch.setattr(AutoTokenizer, "from_pretrained", lambda *a, **k: object())
    monkeypatch.setattr(text_base, "base_from_book", lambda *a: base)
    monkeypatch.setattr(door, "door_of", lambda *a: book)
    monkeypatch.setattr(model_files, "model_files", lambda *a, **k: ["adapter_model.safetensors"])
    if route == "file":
        monkeypatch.setattr(adapter_on, "adapter_from_book", lambda *a, **k: None)
    runner = TextRunner(tmp_path / "base", adapter, small_home=tmp_path / "book")
    if not complete:
        with pytest.raises(RuntimeError, match="adapter checkpoint is missing"):
            runner.load()
        return
    runner.load()
    assert all(not p.is_meta for name, p in runner.model.named_parameters() if "lora_" in name)
    ordinary.to(device)
    x = torch.tensor([[1.0, -2.0, 3.0]], device=device)
    with torch.no_grad():
        expected = ordinary(x)
        for _ in range(2):
            assert torch.allclose(runner.model(x), expected, atol=1e-6)
            assert base.block.q_proj.base_layer.weight.is_meta
    assert buffer.loads == buffer.releases == 2
