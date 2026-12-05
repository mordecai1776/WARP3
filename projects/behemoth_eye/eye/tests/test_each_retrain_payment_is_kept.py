# WARP3/projects/behemoth_eye/eye/tests/test_each_retrain_payment_is_kept.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_each_retrain_payment_is_kept.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : eye/used_by_master.py; eye/warp_eye.py, eye/eye.py,
#              warp2/work/side/eye.py (source read only).
#  Description:
#    Every retrain the master's use is paid with is written as its own line:
#    the concept, the path that paid it (part, held, raw), the seconds it
#    took, and how many are still owed after it. A use that was not owed
#    writes nothing. All three paying paths name themselves.
#  User intention (Andrew, muse-468: "when the master uses the subnetwork, of
#    any kind it should retrain that network"); asked by Codex 646 via
#    muse-2549, 2026-11-27: join each payment to its category and time,
#    keeping the net owed change apart. BUILD_LOG 2325.
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from behemoth_eye.eye.used_by_master import PAYMENTS_FILE, UsedByMaster  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]


def _seen(*names):
    return SimpleNamespace(cycles=[{"cycle": 0, "fired": list(names)}])


def test_each_payment_is_one_line_with_path_seconds_and_owed_after(tmp_path):
    """Intention: two owed, one paid -> one line naming it, its path and seconds, with one still owed."""
    ledger = tmp_path / PAYMENTS_FILE
    used = UsedByMaster(ledger=ledger)
    used.saw(_seen("cat", "tree"))
    assert used.paid("cat", path="part", seconds=1.25) is True
    lines = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 1
    assert lines[0]["concept"] == "cat" and lines[0]["path"] == "part"
    assert lines[0]["seconds"] == 1.25 and lines[0]["owed_after"] == 1
    assert lines[0]["used"] == 1 and lines[0]["retrained"] == 1


def test_a_debt_not_owed_writes_nothing_and_says_so(tmp_path):
    """Intention: paying what is not owed is not a payment - no line, and False."""
    ledger = tmp_path / PAYMENTS_FILE
    used = UsedByMaster(ledger=ledger)
    used.saw(_seen("cat"))
    assert used.paid("cat", path="held", seconds=0.5) is True
    assert used.paid("cat", path="held", seconds=0.5) is False
    assert used.paid("never used", path="raw") is False
    assert len(ledger.read_text(encoding="utf-8").splitlines()) == 1


def test_the_book_saved_is_unchanged_by_the_ledger(tmp_path):
    """Intention: used_by_master.json keeps its shape; the ledger is beside it, not inside it."""
    used = UsedByMaster(ledger=tmp_path / PAYMENTS_FILE)
    used.saw(_seen("cat"))
    used.paid("cat", path="raw", seconds=2.0)
    assert used.kept() == {"cat": {"used": 1, "owed": 0, "retrained": 1}}
    assert UsedByMaster().paid("x") is False  # no ledger: still works


def test_a_paying_block_names_and_times_its_payments(tmp_path):
    """Intention: inside `paying`, a plain paid() is written with that path and time; outside, path is empty."""
    import time
    ledger = tmp_path / PAYMENTS_FILE
    used = UsedByMaster(ledger=ledger)
    used.saw(_seen("cat", "tree"))
    with used.paying("part", time.monotonic() - 3.0):
        used.paid("cat")
    used.paid("tree")
    a, b = [json.loads(x) for x in ledger.read_text(encoding="utf-8").splitlines()]
    assert a["path"] == "part" and a["seconds"] >= 3.0
    assert b["path"] == "" and b["seconds"] is None and b["owed_after"] == 0


def test_every_paying_path_names_itself():
    """Intention: the three places that pay a debt each say which path they are and how long it took."""
    warp_eye = (ROOT / "projects/behemoth_eye/eye/warp_eye.py").read_text(encoding="utf-8")
    eye = (ROOT / "projects/behemoth_eye/eye/eye.py").read_text(encoding="utf-8")
    side = (ROOT / "warp2/work/side/eye.py").read_text(encoding="utf-8")
    assert 'with self.used_by_master.paying("part", class_began' in warp_eye  # counts may ride on it (BUILD_LOG 2673)
    assert "ledger=(self.home / PAYMENTS_FILE)" in warp_eye
    assert 'paid(name, path="held", seconds=spent)' in eye
    assert 'paid(name, path="raw", seconds=' in side
