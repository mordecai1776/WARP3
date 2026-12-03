# WARP3/warp2/seed/__init__.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/seed/__init__.py
#  Used by   : warp2/run.py, warp2/seed/bloom.py, warp2/seed/tests/test_seed_bloom.py.
#  Uses      : warp2/seed/bloom.py.
#  Description:
#    Package entry for the Warp Seed: thin seed packaging, cryptographic
#    manifest verification, hardware profiling, Light-Warp vs Nexus fitting,
#    and hardware reality temperature recording.
#  User intention (Andrew, 2026-10-18, muse-70 & muse-85):
#    "The warp seed: a package that spins up the warp on any computer... On
#    boot the seed unpacks and fits itself to the machine it's on. Hardware
#    check first — CPU, GPU, RAM, disk, OS — then the warp configures itself
#    to that hardware... The phone is the lightest warp; the home computer is
#    its Nexus."
# ============================================================================
from __future__ import annotations

from warp2.seed.bloom import (
     fit_hardware,
    pack_thin_seed,
    probe_hardware,
    record_bloom,
    verify_and_bloom,
)

__all__ = [
    "fit_hardware",
    "pack_thin_seed",
    "probe_hardware",
    "record_bloom",
    "verify_and_bloom",
]
