# WARP3/warp2/record/tests/test_the_dead_man_waits_as_long_as_the_machine_makes_it.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_the_dead_man_waits_as_long_as_the_machine_makes_it.py
#  Used by   : CHECK_FIXES.bat.
#  Uses      : warp2/record/supervisor.py (LateStacks); warp2/record/children.py (run_watched, Registering).
#  Description:
#    The dead man's count is twice the longest the stack reader has really waited between wakes, never less than two
#    periods - so a busy machine is not read as a frozen child. And a child's watch starts when it does: the process
#    register runs beside it, so a child quiet past its silence bound is ended even when registering is slow.
#  User intention (Andrew, 2026-12-09 15:01): "Quit leaveing tings not done get it done".
# ============================================================================
from __future__ import annotations

import io
import sys
import time

from warp2.record import children
from warp2.record.supervisor import LateStacks


def test_the_count_grows_with_the_longest_wait_seen():
    """Intention: a wake that came late sets the count; a quicker one after it does not lower it."""
    late = LateStacks(io.StringIO(), 0.5)
    assert late.longest == 0.5
    late._woke = time.monotonic() - 3.0
    late._noted_wake()
    assert late.longest >= 3.0
    late._noted_wake()
    assert late.longest >= 3.0


def test_a_slow_register_does_not_hold_back_the_watch(monkeypatch):
    """Intention: a register that takes four seconds; the child is quiet for two and a half after it speaks; the
    silence bound of one second still ends it."""
    class Slow:
        """Intention: a register as slow as the one measured on Andrew's machine."""

        def register(self, role, pid):
            """Intention: four seconds to register."""
            time.sleep(4.0)

        def unregister(self, pid):
            """Intention: nothing to take off."""

    monkeypatch.setattr(children, "_board", lambda: Slow())
    child = [sys.executable, "-c", "import time; print('BEGIN', flush=True); time.sleep(2.5); print('done', flush=True)"]
    done = children.run_watched(child, seconds=30.0, quiet_seconds=1.0)
    assert done["how"] == children.TIMED_OUT, done
