# WARP2/warp2/record/tests/test_cascade.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/record/tests/test_cascade.py
#  Used by   : pytest.
#  Uses      : warp2/record/cascade.py, warp2/record/stop.py.
#  Description:
#    The cascade held to what makes it different from a loop: energy ends it,
#    a refusal is recorded, and the account balances.
#  User intention (Andrew, 2026-08-07):
#    "no there should be no loop just triggers." "no phases just triggers."
# ============================================================================
from __future__ import annotations

import pytest

from warp2.record.cascade import Cascade, NotATrigger, depth_ceiling
from warp2.record.stop import Stop


def _counting():
    seen = []
    return seen, (lambda **_unused: seen.append(1))


def test_one_verb_and_the_call_stack_is_the_cascade():
    """Intention: an action that wants more work emits the next trigger from
    inside its own body, which re-enters here. There is no driver, no pass
    counter, no queue drain, no sleep and no entry ceremony."""
    cascade = Cascade()
    depth = []

    def deeper(**_unused):
        depth.append(cascade._depth)
        if len(depth) < 3:
            cascade.emit("on_gap")

    cascade.on("on_gap", "deeper", deeper)
    cascade.emit("on_gap", energy=2.0)
    assert depth == [1, 2, 3]
    assert cascade.report()["deepest"] == 3


def test_energy_is_what_ends_it_and_having_nothing_to_do_is_a_valid_outcome():
    """Intention: WARP's poller spun for as long as it was left running on work
    that could never succeed, because "never idle" made idling impossible. Here
    nothing to do means nothing emits, and that means it is simply over."""
    cascade = Cascade(cost=0.25)
    seen, run = _counting()
    cascade.on("on_gap", "work", run)

    def forever(**_unused):
        cascade.emit("on_gap")

    cascade.on("on_gap", "again", forever)
    cascade.emit("on_gap", energy=1.0)
    assert cascade.quiescent
    report = cascade.report()
    assert report["remaining"] <= cascade.floor
    assert any(one["reason"] == "remaining energy fell to the floor"
               for one in report["unaffordable"])


def test_a_bigger_reason_buys_more_work():
    """AN ABSOLUTE COST, NOT A FRACTION OF WHAT WAS DEPOSITED.

    Intention: it was a fraction in WARP's first draft, so a bigger reason
    bought exactly as much work as a small one — energy carried no meaning at
    all. Caught by a test that asked for three items and got two however much
    energy it supplied.
    """
    def spend(energy):
        cascade = Cascade(cost=0.25)

        def again(**_unused):
            cascade.emit("on_gap")

        cascade.on("on_gap", "again", again)
        cascade.emit("on_gap", energy=energy)
        return cascade.report()["fired"]

    small = spend(1.0)
    large = spend(4.0)
    assert large > small * 2, f"{small} then {large}"


def test_a_refused_emission_is_recorded(tmp_path, monkeypatch):
    """COULD NOT AFFORD IT AND DID NOT TRY MUST NOT LOOK THE SAME.

    Intention: LIVE FINDING IN WARP — a refusal never reached the controller,
    so it was never journaled and left no trace. `on_created` emitted
    `on_semantic` and then `on_research`; the run's energy bought exactly 16
    emissions and `on_research` was the 17th. Meaning was placed, research was
    refused, and the record showed only an absence — indistinguishable from
    research never having been wired at all, which is a bug this tree has
    genuinely had twice.
    """
    cascade = Cascade(cost=1.0)
    seen, run = _counting()
    cascade.on("on_semantic", "meaning", run)
    cascade.on("on_research", "research", run)
    cascade.emit("on_semantic", energy=1.0)
    refused = cascade.emit("on_research")
    assert refused.admitted is False
    assert refused.reason == "remaining energy fell to the floor"
    asked = cascade.report()["unaffordable"]
    assert [one["trigger"] for one in asked] == ["on_research"]
    assert len(seen) == 1


def test_the_account_balances():
    """Intention: conservation as a live number. If deposits stop equalling
    what was spent plus what is held, the account is lying."""
    cascade = Cascade(cost=0.3)
    cascade.on("on_gap", "nothing", lambda **_unused: None)
    for _ in range(5):
        cascade.emit("on_gap", energy=0.7)
    report = cascade.report()
    assert report["balance_error"] == 0.0
    assert abs(report["deposited"] - (report["spent"] + report["remaining"])) < 1e-9


def test_the_depth_ceiling_is_derived_from_the_energy():
    """Intention: a safety bound derived from the energy rather than declared
    beside it, so a healthy chain never reaches it and reaching it is a
    finding. A bigger reason is allowed to go deeper — the bound scales with
    the work, it does not cap it."""
    assert depth_ceiling(1.0, 0.25) == 5
    assert depth_ceiling(4.0, 0.25) == 17
    small = Cascade(cost=0.25)
    small.on("on_gap", "x", lambda **_unused: None)
    small.emit("on_gap", energy=1.0)
    big = Cascade(cost=0.25)
    big.on("on_gap", "x", lambda **_unused: None)
    big.emit("on_gap", energy=8.0)
    assert big.depth_ceiling() > small.depth_ceiling()


def test_the_ceiling_stops_a_runaway_before_the_stack_does():
    # Intention: it exists only because runaway emission would blow the
    # interpreter's stack before the floor stopped it.
    cascade = Cascade(cost=0.0001, ceiling=6)

    def forever(**_unused):
        cascade.emit("on_gap")

    cascade.on("on_gap", "forever", forever)
    cascade.emit("on_gap", energy=1000.0)
    report = cascade.report()
    assert report["deepest"] <= 6
    assert any(one["reason"] == "depth ceiling reached before quiescence"
               for one in report["unaffordable"])


def test_nothing_emits_under_a_halt(tmp_path, monkeypatch):
    monkeypatch.setenv("WARP2_RUNTIME_DIR", str(tmp_path / "runtime"))
    stop = Stop(mirror=tmp_path / "stop.flag")
    cascade = Cascade(stop=stop)
    seen, run = _counting()
    cascade.on("on_gap", "work", run)
    stop.raise_stop("a person said so")
    try:
        refused = cascade.emit("on_gap", energy=10.0)
        assert refused.admitted is False
        assert refused.reason == "ALL_STOP is raised"
        assert seen == []
    finally:
        stop.clear()


def test_a_trigger_nothing_is_hung_on_is_an_error_not_a_silence():
    """Intention: a typo that silently emits nothing is a wiring bug that looks
    exactly like a thing that had nothing to do — and this tree has genuinely
    shipped that twice."""
    cascade = Cascade()
    cascade.on("on_close", "x", lambda **_unused: None)
    with pytest.raises(NotATrigger) as refused:
        cascade.emit("on_clsoe", energy=1.0)
    assert "on_close" in str(refused.value)


def test_one_bad_listener_does_not_stop_the_others():
    # Intention: a cascade that dies on its first bad listener is a cascade
    # nobody can wire safely. The failure is recorded against its own name.
    cascade = Cascade()
    seen, run = _counting()
    cascade.on("on_close", "boom", lambda **_unused: 1 / 0)
    cascade.on("on_close", "work", run)
    fired = cascade.emit("on_close", energy=1.0)
    assert fired.fired == ("work",)
    assert fired.failed and "ZeroDivisionError" in fired.failed[0]
    assert seen == [1]


def test_what_is_registered_can_be_read_back():
    """Intention: WARP added this after three live runs fired exactly seven
    actions every round while the eighth and ninth never appeared — no refusal,
    no halt, no exception."""
    cascade = Cascade()
    cascade.on("on_close", "refine", lambda **_unused: None)
    cascade.on("on_close", "tidy", lambda **_unused: None)
    cascade.on("on_gap", "source", lambda **_unused: None)
    assert cascade.registered() == {"on_close": ["refine", "tidy"],
                                    "on_gap": ["source"]}
    assert cascade.registered("on_gap") == {"on_gap": ["source"]}


def test_a_magnitude_is_a_magnitude():
    # Intention: a boolean is not one even though Python will happily add it,
    # and an infinity is not one either — both are how a bound stops bounding.
    cascade = Cascade()
    cascade.on("on_gap", "x", lambda **_unused: None)
    for bad in (True, float("inf"), float("nan"), -1.0, "lots"):
        with pytest.raises(ValueError):
            cascade.emit("on_gap", energy=bad)
    with pytest.raises(ValueError):
        Cascade(cost=0.0)
