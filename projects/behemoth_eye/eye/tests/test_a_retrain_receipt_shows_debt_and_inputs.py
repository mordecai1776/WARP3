# WARP3/projects/behemoth_eye/eye/tests/test_a_retrain_receipt_shows_debt_and_inputs.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_retrain_receipt_shows_debt_and_inputs.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/used_by_master.py; eye/warp_eye.py (source read only).
#  Description:
#    Each retrain payment line says the debt before and after it, the one
#    paid, and the examples the retrain used and how many of them were kept
#    before - so a retrain on nothing new (BUILD_LOG 2662) is proved by its
#    own receipt, apart from any test fixture.
#  User intention (Andrew, muse-468: "when the master uses the subnetwork, of
#    any kind it should retrain that network"); asked by Codex 795 via
#    muse-3148, 2026-12-05. BUILD_LOG 2668.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.used_by_master import PAYMENTS_FILE, UsedByMaster  # noqa: E402

EYE = Path(__file__).resolve().parents[1]


def _seen(*names):
    """Intention: a stand-in cycle reports which concepts fired, so the fixture can create their retrain debt."""
    return SimpleNamespace(cycles=[{"cycle": 0, "fired": list(names)}])


def test_the_line_has_owed_before_after_paid_and_inputs(tmp_path):
    """Intention: three owed, one paid on 2 examples all kept before -> owed 3 then 2, paid 1, 0 new."""
    ledger = tmp_path / PAYMENTS_FILE
    used = UsedByMaster(ledger=ledger)
    used.saw(_seen("a", "b", "c"))
    assert used.paid("a", path="part", seconds=1.0, inputs=2, kept_before=2) is True
    line = json.loads(ledger.read_text(encoding="utf-8").splitlines()[0])
    assert line["owed_before"] == 3 and line["owed_after"] == 2 and line["paid"] == 1
    assert line["inputs"] == 2 and line["inputs_kept_before"] == 2 and line["inputs_new"] == 0


def test_unknown_inputs_are_null_not_guessed(tmp_path):
    """Intention: a path that does not know its examples writes null, never a made-up count."""
    ledger = tmp_path / PAYMENTS_FILE
    used = UsedByMaster(ledger=ledger)
    used.saw(_seen("a"))
    used.paid("a", path="held", seconds=0.5)
    line = json.loads(ledger.read_text(encoding="utf-8").splitlines()[0])
    assert line["owed_before"] == 1 and line["owed_after"] == 0
    assert line["inputs"] is None and line["inputs_kept_before"] is None and line["inputs_new"] is None


def test_the_part_path_passes_its_examples_and_kept_set():
    """Intention: warp_eye's part path gives the payment the set it trained on and its kept set before."""
    src = (EYE / "warp_eye.py").read_text(encoding="utf-8")
    assert 'paying("part", class_began, inputs=len(items),' in src
    assert 'kept_before=int(known.get("kept_after", 0))' in src
    assert "self.used_by_master.paid(concept)" in src, "the call Andrew's design test reads (BUILD_LOG 2673)"


def test_the_paying_block_carries_the_counts_to_a_bare_paid(tmp_path):
    """Intention (BUILD_LOG 2673): `paid(name)` inside a block given the counts writes them on the receipt."""
    ledger = tmp_path / PAYMENTS_FILE
    used = UsedByMaster(ledger=ledger)
    used.saw(_seen("a"))
    with used.paying("part", 0.0, inputs=3, kept_before=1):
        assert used.paid("a") is True
    line = json.loads(ledger.read_text(encoding="utf-8").splitlines()[0])
    assert line["path"] == "part" and line["inputs"] == 3 and line["inputs_kept_before"] == 1
    assert line["inputs_new"] == 2
