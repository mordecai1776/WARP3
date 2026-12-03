# WARP3/warp2/house/held_small/tests/test_an_adapter_put_on_reads_each_base_weight_once.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_an_adapter_put_on_reads_each_base_weight_once.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/held_small/{adapter_on,book_linear,model_files}.py;
#              torch, peft, safetensors.
#  Description:
#    Putting a tag adapter on a base run from its book rows reads each base
#    layer's weight off the book ONCE, and the model with its adapter gives
#    the same answers as an ordinary model with the same adapter. Measured
#    2026-11-26 (commands/out/claude-hourly-1400-adapterprof.txt): peft read
#    each of the coder's 196 weights about 21 times - 384 of a 392 s load.
#    Afterwards nothing stays held. BUILD_LOG 2271.
#  User intention (Andrew, 2026-11-10 20:09): "This should dramaticly shorten
#    everything that uses them in the time they take."
# ============================================================================
"""An adapter put on from the book reads each base weight once, and answers as the ordinary model does."""
from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")
peft = pytest.importorskip("peft")


class _Tiny(torch.nn.Module):
    """Intention: two linear layers peft can put a LoRA on; their biases are the parameters peft looks for."""

    def __init__(self) -> None:
        """Intention: the same weights for the same seed."""
        super().__init__()
        torch.manual_seed(7)
        self.q_proj = torch.nn.Linear(6, 6)
        self.v_proj = torch.nn.Linear(6, 6)

    def forward(self, x):
        """Intention: one after the other."""
        return self.v_proj(self.q_proj(x))


class _Door:
    """Intention: a stand-in book - a kept reference is the tensor itself; each read is counted."""

    def __init__(self, adapter_weights: dict) -> None:
        """Intention: the adapter's tensors as the book would hand them; no reads yet."""
        self.adapter_weights, self.reads = adapter_weights, []

    def whole(self, adapter, files):
        """Intention: every adapter tensor's kept reference."""
        return dict(self.adapter_weights)

    def tensor(self, kept):
        """Intention: a fresh copy of the kept tensor, counted."""
        self.reads.append(id(kept))
        return kept.detach().clone()

    def still(self, adapter, files) -> bool:
        """Intention: the adapter file was not written again meanwhile."""
        return True


def _adapter(folder):
    """Intention: a saved LoRA adapter with non-zero weights, on the tiny model."""
    config = peft.LoraConfig(target_modules=["q_proj", "v_proj"], r=2, lora_alpha=4, init_lora_weights=False)
    peft.get_peft_model(_Tiny(), config).save_pretrained(str(folder))
    return folder


def test_each_base_weight_is_read_once_and_the_answers_match(tmp_path, monkeypatch):
    """Intention: two layers, two base reads - not one per peft question - and the same output as ordinary."""
    from safetensors.torch import load_file
    from warp2.house.held_small import model_files
    from warp2.house.held_small.adapter_on import AdapterOn
    from warp2.house.held_small.book_linear import BookLinear
    folder = _adapter(tmp_path / "adapter")
    door = _Door(load_file(str(folder / "adapter_model.safetensors")))
    monkeypatch.setattr(model_files, "model_files", lambda *a, **k: ["adapter_model.safetensors"])
    base = _Tiny()
    for name in ("q_proj", "v_proj"):
        ordinary = getattr(base, name)
        setattr(base, name, BookLinear(door, ordinary.weight.detach().clone(), ordinary, torch.float32, "cpu"))
    door.reads.clear()
    put_on = AdapterOn(door).load(base, folder)
    base_reads = len(door.reads) - len(door.adapter_weights)
    assert base_reads <= 2, f"base weights read {base_reads} times for 2 layers"
    layers = [m for m in put_on.modules() if isinstance(m, BookLinear)]
    assert len(layers) == 2 and all(layer.held is None and layer.hold is None for layer in layers)
    ordinary = peft.PeftModel.from_pretrained(_Tiny(), str(folder))
    x = torch.randn(3, 6)
    with torch.no_grad():
        assert torch.allclose(put_on(x), ordinary(x), atol=1e-6)
    print("\n  [OK] the adapter went on with %d base reads for 2 layers; answers match" % base_reads)


def test_one_held_lets_the_last_go_when_the_next_is_read():
    """Intention: only one weight is held at a time, and none after the `with`."""
    from warp2.house.held_small.book_linear import BookLinear, held_one_at_a_time
    door = _Door({})
    base = _Tiny()
    for name in ("q_proj", "v_proj"):
        ordinary = getattr(base, name)
        setattr(base, name, BookLinear(door, ordinary.weight.detach().clone(), ordinary, torch.float32, "cpu"))
    with held_one_at_a_time(base):
        base.q_proj.weight, base.q_proj.weight
        assert base.q_proj.held is not None and len(door.reads) == 1
        base.v_proj.weight
        assert base.q_proj.held is None and base.v_proj.held is not None and len(door.reads) == 2
    assert base.v_proj.held is None and base.v_proj.hold is None
