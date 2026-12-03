# WARP3/warp2/models/tests/test_generation_failures_remain_issues.py
#
# Pathway: warp2/models/tests/test_generation_failures_remain_issues.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: warp2/models/worker.py, warp2/models/backends.py, pytest.
# Description: a failed model call remains a structured issue as well as a diagnostic.
# User intention: report actual failures rather than treating execution as quality gain.
import pytest

from warp2.models.backends import Unreachable
from warp2.models.worker import Worker


@pytest.mark.parametrize("failure", [RuntimeError("CUDA out of memory"),
                                   Unreachable("server absent", reached=False)])
def test_generation_failure_is_an_issue_without_changing_reachability(failure):
    """Intention: both failed generation and absent server keep their reason and reachability."""
    class FailedFleet:
        """Intention: a model call that fails, with its accounting observable."""
        def __init__(self):
            """Intention: capture the failed-attempt accounting."""
            self.records = []

        def ask(self, name, prompt):
            """Intention: fail before any model answer exists."""
            raise failure

        def record(self, *args, **kwargs):
            """Intention: retain exactly what the worker charged."""
            self.records.append((args, kwargs))

    fleet = FailedFleet()
    worker = Worker.__new__(Worker)
    worker.fleet = fleet
    result = worker._attempt("model", "build", "make a module")
    reason = f"{type(failure).__name__}: {failure}"
    assert result["issues"] == [reason]
    assert result["said"] == reason
    assert result["files"] == {}
    assert result["reached"] is getattr(failure, "reached", True)
    assert fleet.records == [(("model", "build"), {"answered": False, "accepted": None})]
