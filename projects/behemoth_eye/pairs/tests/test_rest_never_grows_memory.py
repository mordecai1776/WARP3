# WARP3/projects/behemoth_eye/pairs/tests/test_rest_never_grows_memory.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/pairs/tests/test_rest_never_grows_memory.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : pairs/rest.py, pairs/optimizer_memory.py; torch.
#  Description:
#    Resting a network never makes its optimizer hold more, and never counts
#    a negative "freed". A small optimizer whose packed form would be bigger
#    keeps its dense state; a big one is packed and frees memory. Both keep
#    their whole history. (Before: a small one was packed bigger and rest
#    said it freed a negative number of bytes.)
#  User intention (Andrew, 2026-11-19): all stored parts remain remembered.
#    BUILD_LOG 2167.
# ============================================================================
"""Resting never grows an optimizer's memory, and never counts a negative freed."""
from __future__ import annotations

from types import SimpleNamespace

import torch

from projects.behemoth_eye.pairs.rest import rest, state_bytes


def _stepped(size: int):
    """Intention: an AdamW optimizer that has taken one step on a parameter of this size."""
    p = torch.nn.Parameter(torch.zeros(size))
    optimizer = torch.optim.AdamW([p], lr=0.01)
    p.grad = torch.ones_like(p)
    optimizer.step()
    return optimizer


def test_a_small_optimizer_keeps_its_dense_state_and_frees_nothing_negative():
    """Intention: packing that would grow memory is not done; history is still whole."""
    optimizer = _stepped(4)
    before = state_bytes(optimizer)
    net = SimpleNamespace(optimizer=optimizer, model=None, _learned_since_rest=False)
    assert rest(net) >= 0
    assert rest(net) >= 0, "a second rest does not go negative either"
    held = state_bytes(optimizer) + len(optimizer._remembered_optimizer.packed or b"")
    assert held <= before
    assert optimizer.state_dict()["state"][0]["exp_avg"].numel() == 4


def test_a_big_optimizer_is_packed_and_frees_memory():
    """Intention: a big, mostly-alike state is packed, its dense copy let go, and its history kept."""
    optimizer = _stepped(200_000)
    net = SimpleNamespace(optimizer=optimizer, model=None, _learned_since_rest=False)
    assert rest(net) > 0
    assert state_bytes(optimizer) == 0
    assert optimizer.state_dict()["state"][0]["exp_avg"].numel() == 200_000
