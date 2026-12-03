# WARP3/warp2/house/tests/test_non_row_forms_stay_in_the_book.py
#
# Pathway   : warp2/house/tests/test_non_row_forms_stay_in_the_book.py
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : torch, SmallFill and the exact tensor book.
# Description: Lane-coded weights do not become permanent dense model weights.
# User intention: Andrew, 2026-11-19: every stored form should be used, keeping the working footprint small.
import torch

from warp2.house.held_small.small_fill import SmallFill


def test_non_row_weight_is_not_read_until_used_and_not_retained_for_backward(tmp_path):
    """Intention: use an actual lane-coded weight, retain its reference, and match dense forward and input gradients."""
    from safetensors.torch import save_file
    from warp2.house.held_small.door import WeightsDoor
    from projects.behemoth_eye.eye.held_small.forms import Lanes
    weight = torch.arange(24, dtype=torch.float32).reshape(6, 4) / 16
    file = tmp_path / 'model.safetensors'
    save_file({'0.weight': weight}, file)
    door = WeightsDoor(tmp_path / 'small')
    try:
        door.keep(tmp_path, file)
        kept = door.whole(tmp_path, [file])['0.weight']
        door.form.book.upgrade(bytes.fromhex(kept['place'][0]), Lanes.number, ())
        model = torch.nn.Sequential(torch.nn.Linear(4, 6, bias=False))
        calls = []
        original = door.tensor
        def read(reference):
            """Intention: measure when the stored operand is expanded."""
            calls.append(reference)
            return original(reference)
        door.tensor = read
        fill = SmallFill(door, model, torch.float32, {'': 'cpu'})
        assert fill.take('0.weight', kept), 'a non-row form must not fall through to a permanent dense weight'
        assert calls == []
        assert sum(p.numel() for p in model.parameters()) == 0
        x = torch.arange(8, dtype=torch.float32).reshape(2, 4).requires_grad_()
        other = x.detach().clone().requires_grad_()
        saved = []
        with torch.autograd.graph.saved_tensors_hooks(lambda t: saved.append(t) or t, lambda t: t):
            got = model(x)
        expected = torch.nn.functional.linear(other, weight)
        assert torch.equal(got, expected)
        assert not saved, 'backward must not retain the expanded frozen base'
        got.sum().backward()
        expected.sum().backward()
        assert torch.equal(x.grad, other.grad)
        assert len(calls) == 2
        assert torch.equal(model.state_dict()['0.weight'], weight)
    finally:
        door.close()
