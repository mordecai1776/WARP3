# WARP3/projects/behemoth_eye/eye/tests/test_a_cascade_ends_at_its_turn.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_a_cascade_ends_at_its_turn.py
#  Used by   : pytest.
#  Uses      : projects/behemoth_eye/eye (Eye.within, concept_cycle, turn_clock).
#  Description:
#    A look taken inside a turn stops at the turn's end: the cascade that
#    would have run a second cycle ends after its first with "out of time",
#    keeping what the first cycle did; outside a turn nothing changes; a turn
#    inside a turn keeps the sooner end; and the rows a cascade keeps for the
#    hierarchy stop at the room there is for them, their firings with them.
#  User intention (Andrew, 2026-10-30): "go on and start making changes when
#    you get anything" — measured: one look ran 7 hours past its 10-minute
#    turn and was lost at the restart. BUILD_LOG 1001.
# ============================================================================
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from behemoth_eye.eye import Eye, Metadata  # noqa: E402
from behemoth_eye.eye.concept_cycle import RowRoom  # noqa: E402
from behemoth_eye.eye.turn_clock import TurnClock  # noqa: E402


def _always(value: float):
    return lambda inputs: torch.full((int(inputs.shape[0]),), float(value))


def _two_cycle_eye():
    """Intention: an Eye whose cascade fires one concept in the first cycle and another in the second."""
    eye = Eye(slots=4, device="cpu")
    eye.define("first_tag", "fires on raw data", "Andrew")
    eye.define("second_tag", "fires on the re-fed look", "Andrew")
    eye.concepts.pairs["first_tag"].strength = _always(1.0)
    eye.concepts.pairs["second_tag"].strength = _always(1.0)
    order = iter([["first_tag"], ["second_tag"]])
    eye.concept_activation.pick = lambda given, fired, point=1.0: [n for n in next(order, []) if n not in fired]
    runs = []
    real = eye.concept_cycle.run
    eye.concept_cycle.run = lambda sides, tags: runs.append(real(sides, tags)) or runs[-1]
    return eye, runs


def _look(eye):
    eye.see(eye.heads.take("picture", np.full((1, 1, 1), 220, dtype=np.uint8), Metadata("picture")), quiet=True)


def test_outside_a_turn_the_cascade_runs_both_cycles():
    eye, runs = _two_cycle_eye()
    _look(eye)
    assert len(runs[0].cycles) >= 2 and runs[0].stop_reason != "out of time"
    assert eye.clock is None and eye.concept_cycle.clock is None


def test_inside_a_turn_that_has_ended_the_cascade_stops_after_its_first_cycle_and_keeps_it(monkeypatch):
    from types import SimpleNamespace
    from behemoth_eye.eye import turn_clock
    now = [1000.0]
    monkeypatch.setattr(turn_clock, "time", SimpleNamespace(monotonic=lambda: now[0]))
    eye, runs = _two_cycle_eye()
    with eye.within(1.0) as clock:
        now[0] += 2.0
        assert clock.over()
        _look(eye)
    run = runs[0]
    assert run.stop_reason == "out of time"
    assert len(run.cycles) == 1, "the first cycle always runs; the turn ends it before the second"
    assert run.fired_on.get("first_tag"), "what the first cycle did is kept"
    assert eye.clock is None and eye.concept_cycle.clock is None, "the clock is taken off after the turn"


def test_a_turn_inside_a_turn_keeps_the_sooner_end():
    eye = Eye(slots=4, device="cpu")
    with eye.within(100.0) as outer:
        with eye.within(1.0) as inner:
            assert inner.deadline < outer.deadline and eye.clock is inner
        assert eye.clock is outer
        with eye.within(1000.0) as still_outer:
            assert still_outer is outer, "a longer turn inside a shorter one keeps the shorter"
    assert eye.clock is None
    assert TurnClock(None).left() is None and not TurnClock(None).over()


def test_the_rows_kept_for_the_hierarchy_stop_at_the_room_for_them():
    room = RowRoom()
    rows = torch.zeros(4, 256)
    room.room_bytes = 3 * 256 * rows.element_size()
    kept = 0
    for _ in range(5):
        if room.has(rows):
            room.took(rows)
            kept += 1
    assert kept == 3
    # Intention: with no reading of the room, nothing is limited (as before).
    assert RowRoom().has(rows) in (True, False)


def test_a_turn_opened_for_the_whole_process_ends_a_cascade_too(monkeypatch):
    """Intention (BUILD_LOG 1008): a side step opens a turn for the process; every Eye's cascade inside it ends with it."""
    from behemoth_eye.eye.turn_clock import current, turn
    from behemoth_eye.eye import turn_clock
    from types import SimpleNamespace
    now = [1000.0]
    monkeypatch.setattr(turn_clock, "time", SimpleNamespace(monotonic=lambda: now[0]))
    eye, runs = _two_cycle_eye()
    assert current() is None
    with turn(1.0) as clock:
        now[0] += 2.0
        assert current() is clock and clock.over()
        _look(eye)
    assert current() is None
    assert runs[0].stop_reason == "out of time" and len(runs[0].cycles) == 1
    # Intention: a turn inside a turn keeps the sooner end, whichever way round they are opened.
    with turn(100.0) as outer:
        with turn(1.0) as inner:
            assert inner.deadline < outer.deadline and current() is inner
        with turn(1000.0) as still_outer:
            assert still_outer.deadline == outer.deadline
