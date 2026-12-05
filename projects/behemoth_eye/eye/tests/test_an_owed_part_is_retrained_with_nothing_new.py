# WARP3/projects/behemoth_eye/eye/tests/test_an_owed_part_is_retrained_with_nothing_new.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_an_owed_part_is_retrained_with_nothing_new.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/warp_eye.py (WarpEye.claims, train_pending source), eye/used_by_master.py.
#  Description:
#    A part whose waiting set is no bigger than its last kept set waits for new
#    examples - unless the master used one of its networks: then the retrain it
#    owes is claimed and given, on the set it already has. Measured 2026-12-05:
#    "blocks: hidden_concept" held 2 examples with kept_after 2, and its owed
#    retrain stayed unpaid (used_by_master.json: retrained 0). BUILD_LOG 2662.
#  User intention (Andrew, muse-468, 2026-10-23): "when the master uses the
#    subnetwork, of any kind it should retrain that network".
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.used_by_master import UsedByMaster  # noqa: E402
from behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402


def _warp(owed: bool):
    """Intention: a bare WarpEye with one part whose 2 waiting examples were all kept last time."""
    warp = object.__new__(WarpEye)
    warp.parts = {"blocks: hidden_concept": {"classes": ["right", "wrong"], "kept_after": 2}}
    warp.pending = {"blocks: hidden_concept": [("a", "right"), ("b", "wrong")]}
    warp.used_by_master = UsedByMaster()
    if owed:
        warp.used_by_master.saw(SimpleNamespace(cycles=[{"cycle": 0, "fired": ["blocks: hidden_concept: right"]}]))
    return warp


def test_nothing_new_and_nothing_owed_claims_no_time():
    """Intention: the old rule stands where no retrain is owed - nothing new, no claim."""
    assert _warp(owed=False).claims() == {}


def test_nothing_new_but_owed_claims_its_turn():
    """Intention: an owed retrain is claimed even with nothing new (fails on the old code: it claimed nothing)."""
    assert "blocks: hidden_concept" in _warp(owed=True).claims()


def test_the_training_turn_lets_an_owed_part_past_the_nothing_new_wait():
    """Intention: train_pending's nothing-new wait is passed by an owed part, as claims is."""
    source = Path(__file__).resolve().parents[1].joinpath("warp_eye.py").read_text(encoding="utf-8")
    turn = source[source.index("    def train_pending("):source.index("    def _in_order(")]
    assert 'if len(items) < 2 or (len(items) <= int(known.get("kept_after", 0)) and not owed):' in turn
    assert turn.index("owed = self.used_by_master.owed(") < turn.index('known.get("kept_after", 0)) and not owed')
