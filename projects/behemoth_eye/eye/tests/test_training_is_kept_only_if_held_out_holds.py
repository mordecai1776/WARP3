# WARP2/projects/behemoth_eye/eye/tests/test_training_is_kept_only_if_held_out_holds.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_training_is_kept_only_if_held_out_holds.py
#  Used by   : pytest.
#  Uses      : eye/keep_if_better.py (share_noise, worse, snapshot, restore),
#              pairs/pop_pair.py (a small vector pair on the CPU).
#  Description:
#    The noise of a held-back share is its own standard error (wider on fewer
#    rows, never zero); a fall inside it is not worse, past it is; a pair's
#    networks copied before training and put back read exactly as before,
#    and stay the same objects.
#  User intention (Andrew, 2026-11-01): "If there is no improvement from
#    training there is a problem. It means we need better training."
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.keep_if_better import restore, share_noise, snapshot, worse  # noqa: E402
from behemoth_eye.pairs.fronts import VECTOR  # noqa: E402
from behemoth_eye.pairs.pop_pair import PopPair  # noqa: E402


def test_the_noise_is_the_reading_s_own_standard_error():
    assert share_noise(0.5, 4) > share_noise(0.5, 400) > 0.0
    assert share_noise(1.0, 10) > 0.0 and share_noise(0.0, 10) > 0.0
    assert share_noise(None, 10) is None and share_noise(0.5, 0) is None


def test_a_fall_inside_the_noise_is_not_worse_and_past_it_is():
    noise = share_noise(0.6, 100)
    assert not worse(0.6, 0.6 - noise / 2, noise)
    assert worse(0.6, 0.6 - 2 * noise, noise)
    assert not worse(0.6, 0.1, None) and not worse(None, 0.1, noise)


def test_a_pair_put_back_reads_as_it_did_before_training():
    torch.manual_seed(0)
    pair = PopPair("test:keep if better", ["is", "is not"], VECTOR, "cpu", width=8)
    x = torch.randn(32, 8)
    normal, inverse = pair.normal, pair.inverse
    before = pair.read_values(x).detach().clone()
    kept = snapshot(pair)
    assert kept is not None
    for _ in range(5):
        pair.learn(x, ["is"] * 16 + ["is not"] * 16)
    assert not torch.allclose(pair.read_values(x), before)
    assert restore(pair, kept)
    assert torch.allclose(pair.read_values(x), before)
    assert pair.normal is normal and pair.inverse is inverse
    pair.learn(x, ["is"] * 16 + ["is not"] * 16)  # and it still trains after
    assert not torch.allclose(pair.read_values(x), before)
