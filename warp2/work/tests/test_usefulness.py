# WARP2/warp2/work/tests/test_usefulness.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_usefulness.py
#  Used by   : pytest.
#  Uses      : warp2/work/usefulness.py.
#  Description:
#    A sweep runs as often as it finds something: every pass when it always
#    finds, rarely when it seldom does, never not at all, straight back after
#    a find, and whenever it is forced.
#  User intention (Andrew, 2026-09-23): "it only calls things when needed".
# ============================================================================
from __future__ import annotations

from warp2.work.usefulness import Usefulness


def _runs(useful, verb, passes, finds):
    ran = 0
    for _ in range(passes):
        if useful.due(verb):
            ran += 1
            useful.ran(verb, finds)
    return ran


def test_a_sweep_that_always_finds_runs_every_pass(tmp_path):
    assert _runs(Usefulness(tmp_path), "busy", 50, True) == 50


def test_a_sweep_that_never_finds_comes_round_less_and_less_but_never_stops(tmp_path):
    useful = Usefulness(tmp_path)
    first = _runs(useful, "idle", 50, False)
    later = _runs(useful, "idle", 200, False)
    assert 0 < later / 200 < first / 50 < 1


def test_a_find_brings_it_back_next_pass_and_forced_always_runs(tmp_path):
    useful = Usefulness(tmp_path)
    _runs(useful, "idle", 100, False)
    useful.ran("idle", True)
    assert useful.due("idle")
    assert useful.due("idle", forced=True)
    assert Usefulness(tmp_path).rate("idle") == useful.rate("idle")
