# WARP3/warp2/record/tests/test_a_child_error_says_where.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_a_child_error_says_where.py
#  Used by   : pytest.
#  Uses      : warp2/record/supervisor.py (Supervisor.run, _child),
#              warp2/record/tests/test_supervisor.py (_supervisor).
#  Description:
#    A Python error inside an isolated child writes its whole traceback into
#    the dump file the record points at.
#  User intention (Andrew, defect rule 7): no silent degradation. 2026-10-16:
#    the picture maker failed with one line and an empty dump file.
# ============================================================================
from __future__ import annotations

from warp2.record.tests.test_supervisor import _supervisor


def _fails_in_a_named_place():
    """Intention: the same kind of error the picture maker hit — float() of nothing."""
    return float(None)


def test_a_child_error_leaves_its_traceback(tmp_path, monkeypatch):
    """Intention: the fix — the dump used to be empty for an ordinary error in a child."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    got = sup.run("fails", _fails_in_a_named_place, isolate=True)
    assert got["outcome"] == "error" and got.get("dump")
    said = open(got["dump"], encoding="utf-8").read()
    assert "_fails_in_a_named_place" in said and "TypeError" in said
