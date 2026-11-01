# WARP2/projects/master/tests/test_until_writes_no_real_state.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/tests/test_until_writes_no_real_state.py
#  Used by   : pytest (RUN_TESTS.bat, the master project's tests).
#  Uses      : projects/master/until.py (until), projects/master/trust.py,
#              warp2/train/scratch_state.py (scratch_state).
#  Description:
#    A pass with no state folder given writes nothing where it is run from;
#    its expansion goes to a throwaway folder outside the tree.
#  User intention (Andrew, 2026-09-18): "when fixing loose ends, build the
#    prevention into the system so they cannot recur".
# ============================================================================
from __future__ import annotations

import os
from pathlib import Path

import trust
import until

from warp2.train.scratch_state import scratch_state


def _passes(produced):
    """Intention: a check that passes the first time, so the 100% path runs."""
    return [trust.Verdict("pytest", trust.EXECUTION, passed=True, ran_it=True)]


def test_a_pass_with_no_state_writes_nothing_where_it_runs(tmp_path):
    """Intention: the fix — a bare "state" path made WARP2/state/training/ during the tests."""
    here = os.getcwd()
    os.chdir(tmp_path)
    try:
        until.until(lambda number, complaints: "made", _passes,
                    [trust.standing("pytest", trust.EXECUTION, 200, 0, 0)])
    finally:
        os.chdir(here)
    assert not (tmp_path / "state").exists()


def test_the_scratch_state_is_outside_the_tree():
    """Intention: the throwaway folder is never under WARP2."""
    tree = Path(__file__).resolve().parents[3]
    assert tree not in scratch_state().resolve().parents
