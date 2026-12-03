# WARP3/warp2/house/tests/test_adapters_run_the_base_from_its_small_form.py
#
# Pathway   : warp2/house/tests/test_adapters_run_the_base_from_its_small_form.py
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : torch, peft, the Eye's exact SmallRows and SmallLinear.
# Description: A real LoRA adapter can run over an exact compact base layer.
# User intention: Andrew, 2026-11-19: all stored parts must work from their dehydrated forms.
import copy

import torch
from peft import LoraConfig, get_peft_model

from projects.behemoth_eye.eye.held_small.small_math.layers import SmallLinear
from projects.behemoth_eye.eye.held_small.small_math.rows import SmallRows


def test_lora_accepts_the_compact_base_and_keeps_its_answers_and_gradients():
    """Intention: actual PEFT injection, inference and adapter learning preserve the ordinary model's result."""
    ordinary = torch.nn.Sequential(torch.nn.Linear(4, 6))
    with torch.no_grad():
        ordinary[0].weight.copy_(torch.arange(12).reshape(3, 4).repeat(2, 1))
    compact = copy.deepcopy(ordinary)
    compact[0] = SmallLinear(SmallRows.of(ordinary[0].weight), compact[0].bias)
    config = LoraConfig(r=2, lora_alpha=2, target_modules=['0'])
    torch.manual_seed(12)
    dense = get_peft_model(ordinary, config)
    torch.manual_seed(12)
    small = get_peft_model(compact, config)
    for model in (dense, small):
        with torch.no_grad():
            model.base_model.model[0].lora_B['default'].weight.fill_(0.25)
    x = torch.arange(8, dtype=torch.float32).reshape(2, 4)
    torch.testing.assert_close(small(x), dense(x))
    small(x).sum().backward()
    dense(x).sum().backward()
    for name, parameter in small.named_parameters():
        if parameter.requires_grad:
            torch.testing.assert_close(parameter.grad, dict(dense.named_parameters())[name].grad)
    assert isinstance(small.base_model.model[0].base_layer, SmallLinear)
    assert small.base_model.model[0].base_layer.kept.shape == (3, 4)


def test_production_base_loader_uses_compact_layers_with_a_saved_adapter(tmp_path):
    """Intention: the production factory reads exact book rows and a real saved LoRA without disabling them."""
    from peft import PeftModel
    from transformers import AutoModelForCausalLM
    from warp2.house.held_small.door import door_of
    from warp2.house.held_small.text_base import base_from_book, weight_files
    from warp2.house.held_small.tests.test_a_model_is_run_from_the_rows_the_book_keeps import _tiny_text, Q_PROJ
    from projects.behemoth_eye.eye.held_small.forms import Rows
    path = _tiny_text(tmp_path / 'model')
    home = tmp_path / 'book'
    door = door_of(home)
    try:
        for file in weight_files(path):
            door.keep(path, file)
        tensors = door.whole(path, weight_files(path))
        door.form.book.upgrade(bytes.fromhex(tensors[Q_PROJ]['place'][0]), Rows.number, ())
        original = AutoModelForCausalLM.from_pretrained(path).eval()
        adapted = get_peft_model(original, LoraConfig(r=2, lora_alpha=2, target_modules=['q_proj']))
        with torch.no_grad():
            for name, parameter in adapted.named_parameters():
                if 'lora_B' in name:
                    parameter.fill_(0.125)
        adapted.save_pretrained(tmp_path / 'adapter')
        compact = base_from_book(path, 'float32', {'where': 'memory', 'kwargs': {}}, home)
        assert compact.small_use['layers_run_small'] >= 1
        carried = PeftModel.from_pretrained(compact, tmp_path / 'adapter').eval()
        ids = torch.tensor([[3, 4, 5]])
        with torch.no_grad():
            torch.testing.assert_close(carried(ids).logits, adapted.eval()(ids).logits, rtol=1e-5, atol=1e-6)
        assert isinstance(carried.base_model.model.model.layers[0].self_attn.q_proj.base_layer, SmallLinear)
    finally:
        door.close()
