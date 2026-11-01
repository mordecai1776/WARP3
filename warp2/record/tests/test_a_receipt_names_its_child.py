# WARP2/warp2/record/tests/test_a_receipt_names_its_child.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_a_receipt_names_its_child.py
#  Used by   : pytest (and the tiny runner on the Linux VM).
#  Uses      : warp2/record/supervisor.py (Supervisor.run),
#              warp2/record/tests/test_supervisor.py (_supervisor),
#              warp2/record/tests/test_pathway.py (_pathway).
#  Description:
#    An isolated step's outcome, and its journal entry, carry the child's
#    process id — also when the master deadline cut the child off — so the
#    receipt can be joined to the progress lines the child wrote under its
#    own mark (a mark starts with the child's process id).
#  User intention (Andrew): a stopped run is a valid smaller test (muse-369),
#    so its record must be readable from the receipt, not lost beside it.
# ============================================================================
from __future__ import annotations

import os
import time

from warp2.record.tests.test_pathway import _pathway
from warp2.record.tests.test_supervisor import _supervisor


def _says_its_pid():
    """Intention: a child that reports its own process id, to compare with the receipt."""
    return os.getpid()


def _keeps_going():
    """Intention: a child that is alive and beating but never finishes, so the master deadline cuts it off."""
    time.sleep(30)
    return "never"


def test_an_isolated_outcome_names_the_child_that_ran_it(tmp_path, monkeypatch):
    """Intention: the fix — the old outcome had no "child_pid" at all."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    got = sup.run("pid", _says_its_pid, isolate=True)
    assert got["outcome"] == "ok"
    assert got["child_pid"] == got["value"]


def test_a_cut_off_outcome_still_names_its_child(tmp_path, monkeypatch):
    """Intention: the case that mattered — a master-deadline cut-off says which child it was."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10, master=1.0)
    got = sup.run("long", _keeps_going, isolate=True)
    assert got["outcome"] == "cancelled"
    assert "master deadline" in got["error"]
    assert isinstance(got["child_pid"], int) and got["child_pid"] > 0


def test_the_journal_entry_carries_it_and_inline_does_not(tmp_path, monkeypatch):
    """Intention: the id is on the entry in the chain; an inline step ran in no child, so it has none."""
    p = _pathway(tmp_path, monkeypatch)
    got = p.act("pid", _says_its_pid, isolate=True)
    assert got["outcome"] == "ok"
    assert got["entry"]["child_pid"] == got["value"]
    inline = p.act("pid_inline", _says_its_pid, isolate=False)
    assert "child_pid" not in inline["entry"]
