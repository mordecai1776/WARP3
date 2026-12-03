# WARP3/warp2/house/held_small/tests/test_an_adapter_put_on_reads_no_base_weight.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/house/held_small/tests/test_an_adapter_put_on_reads_no_base_weight.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/house/held_small/{adapter_on,book_linear,model_files}.py;
#              torch, peft, safetensors.
#  Description:
#    Putting a plain LoRA tag adapter on a base run from its book rows reads
#    NO base weight off the book - peft asks only shapes, devices and kinds -
#    and the model with its adapter still answers as an ordinary model with
#    the same adapter. An adapter whose config needs the base values (DoRA)
#    still reads each weight, once. Live 2026-11-26 after 2271: the one read
#    per layer was still ~20 of a ~22 s coder load. BUILD_LOG 2273.
#  User intention (Andrew, 2026-11-10 20:09): "This should dramaticly shorten
#    everything that uses them in the time they take."
# ============================================================================
"""A plain LoRA goes on from the book with no base reads, and answers as the ordinary model does."""
from __future__ import annotations

import json

import pytest

torch = pytest.importorskip("torch")
peft = pytest.importorskip("peft")


class _Tiny(torch.nn.Module):
    """Intention: two linear layers of different shapes peft can put a LoRA on."""

    def __init__(self) -> None:
        """Intention: the same weights for the same seed."""
        super().__init__()
        torch.manual_seed(11)
        self.q_proj = torch.nn.Linear(6, 4)
        self.v_proj = torch.nn.Linear(4, 6)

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


def _on_book(door):
    """Intention: the tiny model with both layers answered from the stand-in book."""
    from warp2.house.held_small.book_linear import BookLinear
    base = _Tiny()
    for name in ("q_proj", "v_proj"):
        ordinary = getattr(base, name)
        setattr(base, name, BookLinear(door, ordinary.weight.detach().clone(), ordinary, torch.float32, "cpu"))
    return base


def _put_on(tmp_path, monkeypatch, **lora):
    """Intention: a saved non-zero LoRA put on the book-backed model; the base reads it took, and both models."""
    from safetensors.torch import load_file
    from warp2.house.held_small import model_files
    from warp2.house.held_small.adapter_on import AdapterOn
    folder = tmp_path / "adapter"
    config = peft.LoraConfig(target_modules=["q_proj", "v_proj"], r=2, lora_alpha=4, init_lora_weights=False, **lora)
    peft.get_peft_model(_Tiny(), config).save_pretrained(str(folder))
    door = _Door(load_file(str(folder / "adapter_model.safetensors")))
    monkeypatch.setattr(model_files, "model_files", lambda *a, **k: ["adapter_model.safetensors"])
    base = _on_book(door)
    put_on = AdapterOn(door).load(base, folder)
    base_reads = len(door.reads) - len(door.adapter_weights)
    return base_reads, put_on, peft.PeftModel.from_pretrained(_Tiny(), str(folder)), folder


def test_a_plain_lora_goes_on_with_no_base_read_and_the_answers_match(tmp_path, monkeypatch):
    """Intention: zero base reads (2271's code read each once), nothing left held, the same output as ordinary."""
    from warp2.house.held_small.book_linear import BookLinear
    base_reads, put_on, ordinary, _ = _put_on(tmp_path, monkeypatch)
    assert base_reads == 0, f"base weights read {base_reads} times while a plain LoRA went on"
    layers = [m for m in put_on.modules() if isinstance(m, BookLinear)]
    assert len(layers) == 2 and all(layer.held is None and layer.hold is None for layer in layers)
    x = torch.randn(3, 6)
    with torch.no_grad():
        assert torch.allclose(put_on(x), ordinary(x), atol=1e-6)
    print("\n  [OK] a plain LoRA went on with 0 base reads; answers match")


def test_a_dora_adapter_still_reads_each_base_weight_once(tmp_path, monkeypatch):
    """Intention: DoRA needs the base values - each weight is read, once, and the answers still match."""
    base_reads, put_on, ordinary, folder = _put_on(tmp_path, monkeypatch, use_dora=True)
    assert json.loads((folder / "adapter_config.json").read_text())["use_dora"] is True
    assert 1 <= base_reads <= 2, f"DoRA: base weights read {base_reads} times for 2 layers"
    x = torch.randn(3, 6)
    with torch.no_grad():
        assert torch.allclose(put_on(x), ordinary(x), atol=1e-5)


def test_shapes_only_reads_nothing_and_says_shape_device_kind():
    """Intention: inside shapes_only a weight has its true shape, device and kind and the book is not read; after,
    the true values come back."""
    from warp2.house.held_small.book_linear import shapes_only
    door = _Door({})
    base = _on_book(door)
    with shapes_only(base):
        w = base.q_proj.weight
        assert tuple(w.shape) == (4, 6) and w.dtype == torch.float32 and w.device.type == "cpu"
        assert tuple(base.v_proj.weight.shape) == (6, 4) and door.reads == []
    assert base.q_proj.hold is None and base.q_proj.held is None
    assert torch.equal(base.q_proj.weight, base.q_proj.reference) and len(door.reads) == 1


def test_values_unused_reads_the_adapter_config(tmp_path):
    """Intention: plain LoRA -> True; DoRA, a value-using start, another kind, or no config -> False."""
    from warp2.house.held_small.adapter_on import values_unused
    cases = [({"peft_type": "LORA", "init_lora_weights": True}, True),
             ({"peft_type": "LORA", "init_lora_weights": "gaussian"}, True),
             ({"peft_type": "LORA", "use_dora": True}, False),
             ({"peft_type": "LORA", "init_lora_weights": "pissa"}, False),
             ({"peft_type": "IA3"}, False)]
    for i, (config, expected) in enumerate(cases):
        folder = tmp_path / str(i)
        folder.mkdir()
        (folder / "adapter_config.json").write_text(json.dumps(config))
        assert values_unused(folder) is expected, config
    assert values_unused(tmp_path / "missing") is False
