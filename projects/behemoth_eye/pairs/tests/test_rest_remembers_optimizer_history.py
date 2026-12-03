# WARP3/projects/behemoth_eye/pairs/tests/test_rest_remembers_optimizer_history.py
#
# Pathway   : projects/behemoth_eye/pairs/tests/test_rest_remembers_optimizer_history.py
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : torch, pairs.rest, stdlib copy and types.
# Description: Resting dehydrates optimizer history instead of forgetting it.
# User intention: Andrew, 2026-11-19: all stored parts are remembered.
import copy
from types import SimpleNamespace

import torch

from projects.behemoth_eye.pairs.rest import rest


def test_rest_preserves_the_next_training_step_and_saved_history():
    """Intention: Adam's moments and step survive rest, saving and another step exactly."""
    p = torch.nn.Parameter(torch.arange(6, dtype=torch.float32))
    optimizer = torch.optim.AdamW([p], lr=0.01)
    p.grad = torch.ones_like(p)
    optimizer.step()
    before = copy.deepcopy(optimizer.state_dict())
    other = torch.nn.Parameter(p.detach().clone())
    reference = torch.optim.AdamW([other], lr=0.01)
    reference.load_state_dict(copy.deepcopy(before))
    net = SimpleNamespace(optimizer=optimizer, model=None, _learned_since_rest=False)
    rest(net)
    saved = optimizer.state_dict()
    assert saved['state'], 'rest must retain the optimizer history for saving'
    for name, value in before['state'][0].items():
        assert torch.equal(saved['state'][0][name], value)
    rest(net)
    p.grad = torch.full_like(p, 0.25)
    other.grad = p.grad.clone()
    optimizer.step()
    reference.step()
    assert torch.equal(p, other)
    for name, value in reference.state[other].items():
        assert torch.equal(optimizer.state[p][name], value)
