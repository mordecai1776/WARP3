# WARP3/projects/behemoth_eye/eye/tests/test_adapted_batch_assembly.py
# Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_adapted_batch_assembly.py (Eye / cascade adaptation / batched row assembly).
# Used by   : pytest; CHECK_FIXES.bat.
# Uses      : concept_cycle.py; numpy, torch, pytest, types.
# Description: preserve look order, coverage and gradients without row tensor wrappers.
# User intention: reduce image-worker memory without dropping tags or hierarchy.
"""Compare batched assembly with the original row-wise tensor stack."""
from types import SimpleNamespace

import numpy as np
import pytest
import torch
from torch.utils._python_dispatch import TorchDispatchMode

from projects.behemoth_eye.eye import concept_cycle as module


class _Operations(TorchDispatchMode):
    """Intention: count tensor unbinds, which create one tensor wrapper per look."""

    def __init__(self):
        """Intention: begin with no row-unbinding operations observed."""
        super().__init__()
        self.unbinds = 0

    def __torch_dispatch__(self, func, types, args=(), kwargs=None):
        """Intention: observe without changing the result or gradient path."""
        if func == torch.ops.aten.unbind.int:
            self.unbinds += 1
        return func(*args, **(kwargs or {}))


@pytest.mark.parametrize('names', [('a', 'a', 'a'), ('b', 'a', 'b', 'a', 'c')])
def test_adaptation_preserves_order_coverage_and_gradients_without_unbinding(monkeypatch, names):
    """Intention: mixed-side and single-side batches match old values and upstream gradients exactly."""
    monkeypatch.setattr(module, 'glimpse_width', lambda shape: 2)
    # Intention (BUILD_LOG 2843, closes 2832.10): read_looks reads a side's looks together through lines_of (one
    # read_many per side, concept_cycle.py) - the stand-in is put there, where the code reads, not on line_of.
    monkeypatch.setattr(module, 'lines_of', lambda side, looks: [np.array([look.number, .125 * look.number, 1.])
                                                                 for look in looks])
    looks = [SimpleNamespace(side=name, number=i + 1) for i, name in enumerate(names)]
    sides = {name: SimpleNamespace(name=name, modality='fixture', kind=name, shape=object()) for name in set(names)}
    weight = torch.nn.Parameter(torch.arange(12., dtype=torch.float64).reshape(3, 4))
    produced = []

    def read(modality, kind, shape, lines):
        """Intention: a real differentiable batch with side-specific values."""
        batch = torch.as_tensor(np.stack(lines)) @ weight + ord(kind)
        produced.append(batch)
        return batch

    cycle = module.ConceptCycle(SimpleNamespace(read=read), None, None, None, None, {})
    operations = _Operations()
    with operations:
        actual, coverage = cycle.read_looks(sides, looks)
    assert operations.unbinds == 0, 'one unbind creates a tensor wrapper for every look on a side'
    expected_rows = [None] * len(looks)
    by_side = {}
    for i, look in enumerate(looks):
        by_side.setdefault(look.side, []).append(i)
    for indices, batch in zip(by_side.values(), produced):
        for i, row in zip(indices, batch):
            expected_rows[i] = row
    expected = torch.stack(expected_rows)
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    assert coverage == [.125 * (i + 1) for i in range(len(looks))]
    multipliers = torch.arange(actual.numel(), dtype=actual.dtype).reshape_as(actual)
    grad_actual = torch.autograd.grad((actual * multipliers).sum(), weight, retain_graph=True)[0]
    grad_expected = torch.autograd.grad((expected * multipliers).sum(), weight)[0]
    torch.testing.assert_close(grad_actual, grad_expected, rtol=0, atol=0)
    assert actual.is_contiguous()
    assert all(actual.data_ptr() != batch.data_ptr() for batch in produced)
