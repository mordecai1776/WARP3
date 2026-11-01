# WARP2/projects/behemoth_eye/eye/tests/test_prime_home_is_kept.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_prime_home_is_kept.py
#  Used by   : CHECK_FIXES.bat; pytest.
#  Uses      : eye/prime_space.py; torch.
#  Description:
#    A writer's home spread in the prime space is fixed by its name and the
#    slot count. It is worked out once and kept (BUILD_LOG 919): train_eye
#    spent its hours re-working every writer's home, hop by hop, on every
#    cycle of a long cascade. These checks hold the numbers to the old
#    hop-by-hop way, prove the second ask does not work it out again, and
#    prove a caller changing what it got back cannot change the kept home.
#  User intention (2026-10-16): fix what is slow or broken; complete code,
#    a test that fails on the old code and passes on the new.
# ============================================================================
"""The prime space keeps each writer's home spread."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import prime_space  # noqa: E402
from behemoth_eye.eye.prime_space import PrimeSpace  # noqa: E402


def _old_home(space: PrimeSpace, name: str) -> torch.Tensor:
    """Intention: the home spread exactly as the old code worked it out, hop by hop."""
    digest = hashlib.blake2b(str(name).encode("utf-8"), digest_size=8).digest()
    home = int.from_bytes(digest[:4], "little") % space.slots
    stride = space.strides[int.from_bytes(digest[4:], "little") % space.slots]
    order = torch.full((space.slots,), float(space.slots))
    for hop in range(space.slots):
        slot = (home + hop * stride) % space.slots
        if order[slot] > hop:
            order[slot] = float(hop)
    weights = torch.exp(-order)
    return weights / weights.sum()


def test_home_numbers_match_the_old_way():
    """Intention: keeping the home changes no number — every name, several slot counts, including 1 and primes that divide."""
    for slots in (1, 2, 3, 5, 6, 16, 37, 64):
        space = PrimeSpace(slots)
        for i in range(200):
            name = f"pair-{i}"
            assert torch.allclose(space.home(name), _old_home(space, name), atol=0.0, rtol=0.0), (slots, name)


def test_second_ask_is_not_worked_out_again(monkeypatch):
    """Intention: the old code hashed the name and walked every hop on each ask; now only the first ask does."""
    space = PrimeSpace(16)
    first = space.home("close")
    calls = []
    real = prime_space.hashlib.blake2b

    def counted(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(prime_space.hashlib, "blake2b", counted)
    for _ in range(50):
        again = space.home("close")
        assert torch.equal(again, first)
    assert calls == []


def test_a_caller_cannot_change_the_kept_home():
    """Intention: what is handed out is a copy; writing into it leaves the kept home as it was."""
    space = PrimeSpace(16)
    first = space.home("far")
    handed = space.home("far")
    handed.mul_(0.0).add_(7.0)
    assert torch.equal(space.home("far"), first)
    assert torch.equal(space.position("far"), first)
