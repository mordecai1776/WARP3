# WARP3/projects/behemoth_eye/eye/errors/tests/test_flower_rows_keep_the_picture_as_a_view.py
# Used by: pytest; CHECK_FIXES.bat.
# Uses: FlowerReader and its real plane sampler; numpy, torch, pytest.
# Description: sparse pixel rows do not copy the full picture to expand channels.
# User intention: investigate the observed memory-heavy image worker while preserving its readings.
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
from behemoth_eye.eye.errors import error_concept as module


@pytest.mark.parametrize("channels", [1, 2, 3, 4])
def test_sparse_rows_sample_a_view_and_keep_channel_expansion_exact(monkeypatch, channels):
    """A noncontiguous picture reaches the sampler by view; repeated/missing channels read exactly as before."""
    picture = np.random.default_rng(32).random((channels, 19, 46))[:, :, ::2]
    where = np.array([[0., 0.], [4.25, 8.75], [18., 22.], [-2., 26.]])
    reader = module.FlowerReader()
    expanded = np.stack([picture[min(c, channels - 1)] for c in range(module.CHANNELS)])
    expected = reader.rows(expanded, where)
    sampled = []
    original = module.read_planes

    def observe(planes, rows, cols):
        """Record the real sampler's input without replacing its interpolation."""
        sampled.append(np.shares_memory(planes, picture))
        return original(planes, rows, cols)

    monkeypatch.setattr(module, "read_planes", observe)
    actual = reader.rows(picture, where)
    torch.testing.assert_close(actual, expected, rtol=0, atol=0)
    assert sampled and all(sampled), "each sparse read must reuse the existing picture planes"
