# WARP3/warp2/work/tests/test_asked_goes_first.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_asked_goes_first.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py (Loop.take_a_phase) with stand-ins for the
#              door, the side steps and the cadence.
#  Description:
#    While a person's request is open and its step went well, a phase's own
#    work waits (the request goes again next pass); when the step failed, or
#    nothing is asked, the phase's own work goes on.
#  User intention (Andrew, 2026-10-03): "Cat waits less".
# ============================================================================
from __future__ import annotations

from types import SimpleNamespace

from warp2.work.loop import Loop


class Door:
    """Intention: the one door, recording what went through it."""
    def __init__(self):
        self.acted = []
        self.stop = SimpleNamespace(raised=lambda: False)

    def act(self, verb, *args, **kwargs):
        self.acted.append(verb)
        return {"outcome": "ok", "value": {}}


class Side:
    """Intention: the side steps — one asked step, and whether a request is open."""
    def __init__(self, outcome, open_, fair=False):
        self.outcome, self.open_, self.fair = outcome, open_, fair
        self.book = SimpleNamespace(ran=lambda name: None)

    def fair_for(self, name, cadence):
        """Intention (2026-10-04, "Fair turns"): whether the phase's own work has waited longer than a turn of the asked work."""
        return self.fair

    def take(self, cadence, occurrence=""):
        return {"outcome": self.outcome}

    take_urgent = take

    def someone_asked(self):
        return self.open_

    def take_round(self, cadence, occurrence="", first=()):
        return ["a round of the machine's own steps"]


def _loop():
    return SimpleNamespace(passes_taken=0, pathway=Door(), taking=SimpleNamespace(take=lambda: {}),
                           fleet=None, state=None, store=None, OWN_STEP=Loop.OWN_STEP,
                           this_pass=lambda: "test-epoch:0")


def _cadence():
    return SimpleNamespace(due=lambda verb: False)


def test_an_open_request_goes_before_the_phases_own_work():
    loop = _loop()
    said = Loop.take_a_phase(loop, "training", Side("ok", True), _cadence(), None, None)
    assert said["moved"] and said["ended"] is False and "round" not in said
    assert "request is still open" in said["did"]


def test_a_failed_request_does_not_hold_the_phase_up():
    said = Loop.take_a_phase(_loop(), "training", Side("error", True), _cadence(), None, None)
    assert said["round"] == ["a round of the machine's own steps"]


def test_with_nothing_asked_the_phase_does_its_own_work():
    said = Loop.take_a_phase(_loop(), "training", Side("ok", False), _cadence(), None, None)
    assert said["round"] == ["a round of the machine's own steps"]


def test_a_phase_that_waited_longer_than_the_asked_work_gets_its_turn():
    """Intention (Andrew, 2026-10-04, "Fair turns"): a request open for six days had stopped every phase's own work."""
    said = Loop.take_a_phase(_loop(), "training", Side("ok", True, fair=True), _cadence(), None, None)
    assert said["round"] == ["a round of the machine's own steps"]
