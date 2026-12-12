# WARP3/warp2/record/tests/test_a_child_step_says_which_build_it_ran.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_a_child_step_says_which_build_it_ran.py
#  Used by   : pytest (CHECK_FIXES.bat; the Linux VM).
#  Uses      : warp2/record/supervisor.py (Supervisor.run, judged_alone), warp2/record/loaded_code.py,
#              warp2/record/tests/test_supervisor.py (_supervisor).
#  Description:
#    A child step says which build it ran (BUILD_LOG 2888, Codex 875, Muse 3588): the code of its step and of every
#    function of ours it calls, hashed in the child, the count of functions hashed, the Python that pins the rest,
#    and the runner's own receipt writer hashed as loaded. A rise in the runner's peak with no step beside the child
#    is set aside, cause unnamed, not passed (Muse 3586).
#  User intention (Andrew, 2026-08-27): "everything is checked, guarded and recorded."
# ============================================================================
from __future__ import annotations

import os

from warp2.record import loaded_code, supervisor
from warp2.record.tests.test_supervisor import _supervisor


def _helper(n):
    """Intention: a function of ours the step calls, so the walk must follow the call."""
    return n + 1


def _step_with_a_helper():
    """Intention: a small child body that calls into our own code."""
    return _helper(os.getpid())


def test_a_child_step_says_the_code_it_ran(tmp_path, monkeypatch):
    """Intention: the fix - the old receipt said nothing of which build the child ran."""
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30, cancel_multiple=10)
    got = sup.run("built", _step_with_a_helper, isolate=True)
    assert got["outcome"] == "ok"
    loaded = got["loaded"]
    assert loaded["functions"] >= 2 and loaded["process_start"] > 0
    assert loaded["pid"] == got["value"] - 1
    assert loaded["python"].split()[0]
    assert "not proof" in loaded["disk"]["is"]
    assert {w["module"] for w in loaded["writer"]} == {"warp2.record.supervisor", "warp2.record.loaded_code"}


def test_the_walk_follows_calls_and_a_changed_helper_changes_the_hash():
    """Intention: a helper change changes what the step does, so it must change the hash (Muse 3588)."""
    first = loaded_code.CodeWalk().walk(_step_with_a_helper)
    assert any(key.endswith(":_helper") for key in first.hashed)
    was = _helper.__code__
    try:
        _helper.__code__ = (lambda n: n + 2).__code__
        second = loaded_code.CodeWalk().walk(_step_with_a_helper)
    finally:
        _helper.__code__ = was
    assert first.digest() != second.digest()


def _calls_itself(n):
    """Intention: a function of ours that calls itself, so the walk must end without a cap."""
    return n if n < 1 else _calls_itself(n - 1)


def test_a_walk_ends_on_its_own_and_hashes_each_function_once():
    """Intention: the walk has no cap; it ends because each function is walked once (BUILD_LOG 2888)."""
    walk = loaded_code.CodeWalk().walk(_calls_itself)
    assert list(walk.hashed) == [f"{__name__}:_calls_itself"]


def test_a_rise_with_no_step_beside_is_set_aside_not_passed():
    """Intention (Muse 3586): the tripwire on the written limit."""
    got = supervisor.judged_alone({"runner_peak_rose_mb": 12, "peak_mb": 40}, {"others_in_flight": 0, "begun": 3},
                                  {"others_in_flight": 0, "begun": 3})
    assert got["runner_peak_judged"].startswith("set aside") and "cause unnamed" in got["runner_peak_judged"]
    flat = supervisor.judged_alone({"runner_peak_rose_mb": 0}, {"others_in_flight": 0, "begun": 3},
                                   {"others_in_flight": 0, "begun": 3})
    assert flat["runner_peak_judged"] == "alone"
