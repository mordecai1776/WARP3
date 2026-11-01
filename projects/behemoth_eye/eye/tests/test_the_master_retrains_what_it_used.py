# WARP2/projects/behemoth_eye/eye/tests/test_the_master_retrains_what_it_used.py
#
# ============================================================================
#  Pathway   : WARP2/projects/behemoth_eye/eye/tests/test_the_master_retrains_what_it_used.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/used_by_master.py, eye/warp_eye.py (source read only).
#  Description:
#    Every pair that fired in a cascade the master was taught on is owed a
#    retrain; the debt is paid by a retrain and comes back with the next use;
#    the record survives a save; and the warp's training turn trains a part
#    that holds an owed network even when its pace says it is not due.
#  User intention (Andrew, muse-468, 2026-10-23): "when the master uses the
#    subnetwork, of any kind it should retrain that network". BUILD_LOG 590.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye.used_by_master import UsedByMaster  # noqa: E402


def _seen(*cycles):
    return SimpleNamespace(cycles=[{"cycle": i, "fired": list(names)} for i, names in enumerate(cycles)])


def test_what_fired_is_owed_a_retrain_until_paid():
    """Intention: used once -> owed; paid -> not owed; used again -> owed again."""
    used = UsedByMaster()
    assert used.saw(_seen(["cat", "cat paw"], ["cat whiskers"])) == ["cat", "cat paw", "cat whiskers"]
    assert used.owed(["cat", "tree", "cat paw"]) == ["cat", "cat paw"]
    used.paid("cat")
    assert used.owed(["cat"]) == []
    used.saw(_seen(["cat"]))
    assert used.owed(["cat"]) == ["cat"]
    assert used.rows["cat"] == {"used": 2, "owed": 1, "retrained": 1}


def test_the_record_comes_back_as_saved():
    """Intention: kept() and back give the same record."""
    used = UsedByMaster()
    used.saw(_seen(["cat"]))
    assert UsedByMaster(used.kept()).owed(["cat"]) == ["cat"]


def test_the_training_turn_trains_an_owed_part_even_when_not_due():
    """Intention: the pace wait is skipped when the part holds a network the master used, and the debt is paid."""
    source = Path(__file__).resolve().parents[1].joinpath("warp_eye.py").read_text(encoding="utf-8")
    turn = source[source.index("    def train_pending("):source.index("    def _in_order(")]
    assert "self.used_by_master.saw(seen)" in turn
    assert "if not owed and not pace.due():" in turn
    assert "self.used_by_master.paid(concept)" in turn
    assert '"retrained_after_master_use": retrained' in turn
