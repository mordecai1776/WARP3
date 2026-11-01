# WARP/projects/SINGLE_POINT_OF_TRUTH/spot/determinism.py
#
# ============================================================================
#  Pathway   : WARP/projects/SINGLE_POINT_OF_TRUTH/spot/determinism.py
#  Used by   : model.py, train.py, negatives.py, augment.py, tests.
#  Uses      : (stdlib) os, random; numpy; torch (only inside harden()).
#  Description:
#    THE DETERMINISM LAW in one place. Randomness is confiscated, not merely
#    reduced: every module that needs "chance" asks here for a counter-seeded
#    generator, so the same step always produces the same bytes.
#  User intention (Andrew 2026-07-20):
#    "As little randomness as we can ... keep that in mind when deciding what
#    internal parts to use."
# ============================================================================
from __future__ import annotations

import hashlib
import os
import random

import numpy as np


def harden(seed: int) -> dict:
    """Pin every reachable source of nondeterminism; report what remains."""
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    report = {"python": True, "numpy": True, "hash_seed": True}
    try:
        import torch
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        torch.use_deterministic_algorithms(True)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
        report["torch"] = True
        report["remaining"] = "GPU float reduction order; library/driver drift"
    except ImportError:
        report["torch"] = "absent (numpy paths remain deterministic)"
    return report


def counter_rng(master_seed: int, counter: int, stream: str) -> np.random.Generator:
    """A generator owned by (master seed, counter, stream) — replayable draws,
    no global RNG state consumed."""
    # STABLE stream id: Python's built-in hash() for str is salted per process
    # (PYTHONHASHSEED can only be set BEFORE interpreter start, so harden()
    # setting it at runtime does nothing to the live process). Using it meant
    # the same (seed, counter, stream) drew DIFFERENT bytes in a fresh process
    # — augments/probes silently changed on every resume and no run was
    # replayable. blake2b is stable forever, in and across processes.
    sid = int.from_bytes(hashlib.blake2b(stream.encode("utf-8"), digest_size=4).digest(), "big")
    mix = np.random.SeedSequence([master_seed, counter, sid % (2**31)])
    return np.random.default_rng(mix)
