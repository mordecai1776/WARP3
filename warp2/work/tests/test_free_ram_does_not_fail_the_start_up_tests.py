# WARP2/warp2/work/tests/test_free_ram_does_not_fail_the_start_up_tests.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_free_ram_does_not_fail_the_start_up_tests.py
#  Used by   : pytest; run_tests.py --preflight; CHECK_FIXES.bat.
#  Uses      : WARP2/conftest.py (`_no_live_memory_floor`),
#              warp2/work/memory_floor.py (above_floor), warp2/work/memory_gate.py.
#  Description:
#    A test reads no live memory floor: the painter's checks inside a test
#    never stop on how much RAM the machine has free right then.
#  User intention (Andrew): the start-up tests are the regression gate for
#    the code; a failed gate keeps the warp down. 2026-10-25 20:47 UTC the
#    gate failed five times on "1371 MB free, under the floor of 1536 MB"
#    with no code fault, and the warp stayed down (BUILD_LOG 645).
# ============================================================================
from warp2.work import memory_floor, memory_gate


def test_a_test_runs_with_the_live_floor_off():
    """Intention: inside any test the floor is 0 unless that test sets its own."""
    assert int(memory_gate.MIN_FREE_MB) == 0


def test_little_free_ram_does_not_stop_a_test():
    """Intention: 100 MB free (a busy machine) passes the painter's check in a test."""
    assert memory_floor.above_floor("painter: building a picture's lessons",
                                    free=lambda: 100 * 2 ** 20) == 100 * 2 ** 20


def test_a_test_that_sets_the_floor_still_gets_it(monkeypatch):
    """Intention: the floor's own tests keep working — a set floor still stops cleanly."""
    monkeypatch.setattr(memory_gate, "MIN_FREE_MB", 1536)
    monkeypatch.setattr(memory_floor, "give_back", lambda: None)
    try:
        memory_floor.above_floor("here", free=lambda: 100 * 2 ** 20)
    except memory_floor.LowMemory:
        return
    raise AssertionError("a set floor should still stop the work")
