# WARP3/warp2/models/tests/test_leases.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/models/tests/test_leases.py
#  Used by   : pytest.
#  Uses      : warp2/models/leases.py, warp2/models/machine.py,
#              warp2/store/store.py.
#  Description:
#    Holds the leases to three answers rather than two, expiry as a property
#    of the lease rather than a job that sweeps, and a degraded run that names
#    itself.
#  User intention (Andrew):
#    "One process or thread holds the heavy lease at a time", and "a degraded
#    run must name itself." WARP's lease layer recorded nothing at all, while
#    the machine's real contention left 37,983 abandoned lock files.
# ============================================================================
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from warp2.models.leases import DEGRADED, GRANTED, REFUSED, Leases
from warp2.models.machine import UNKNOWN, describe
from warp2.store.store import Store


def _leases(tmp_path, machine_mb=4096):
    return Leases(Store(tmp_path / "state"), machine_mb=machine_mb)


def _later(seconds: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()


def test_a_lease_says_who_is_holding_the_machine(tmp_path):
    """Intention: the one question a lease exists to answer, which WARP's lease
    layer could not answer about itself at any point in its life."""
    leases = _leases(tmp_path)
    assert leases.report()["says"] == "nothing is holding the machine"
    got = leases.take("gpu", "worker-a", megabytes=1000)
    assert got["state"] == GRANTED
    assert leases.holder("gpu") == "worker-a"
    assert "1 lease(s) holding 1000 MB" in leases.report()["says"]


def test_a_grant_for_less_than_was_asked_names_itself(tmp_path):
    """Intention: THE MIDDLE ANSWER IS THE POINT. A degraded run that does not
    name itself is how a system reports a generation attempt for something that
    crawled."""
    leases = _leases(tmp_path, machine_mb=2048)
    leases.take("gpu", "worker-a", megabytes=1000)
    got = leases.take("cpu-heavy", "worker-b", megabytes=1000)
    assert got["state"] == DEGRADED
    assert got["got"] < got["asked"]
    assert "THIS RUN IS DEGRADED" in got["says"]
    assert leases.report()["degraded"][0]["holder"] == "worker-b"


def test_too_little_room_is_a_refusal_not_a_token_grant(tmp_path):
    """Intention: under a quarter of what was asked, "here is some of it" is
    not help — and a refusal is RECORDED against the resource, because WARP's
    contention left 37,983 lock files and no reason anywhere."""
    leases = _leases(tmp_path, machine_mb=2048)
    leases.take("gpu", "worker-a", megabytes=1400)
    got = leases.take("gpu2", "worker-b", megabytes=1000)
    assert got["state"] == REFUSED and got["got"] == 0
    assert "no room for worker-b" in got["says"]
    assert leases.report()["held"][0]["holder"] == "worker-a"


def test_an_expired_lease_is_not_held_and_nothing_had_to_sweep(tmp_path):
    """Intention: expiry is a property of the lease, decided when somebody
    asks. That single choice is the whole difference from a lock directory that
    accumulated 37,983 abandoned files waiting for a cleanup that never ran."""
    leases = _leases(tmp_path)
    leases.take("gpu", "worker-a", megabytes=1000, seconds=60)
    assert leases.holder("gpu") == "worker-a"
    assert leases.held(at=_later(3600)) == []
    assert leases.holder("gpu", at=_later(3600)) == ""
    # And the room comes back without anything having been released.
    assert leases.free(at=_later(3600)) > leases.free()


def test_renewal_is_how_you_stay_and_silence_is_how_you_leave(tmp_path):
    """Intention: a holder still working renews; a holder that has gone away
    stops mattering on its own, with nothing running to notice."""
    leases = _leases(tmp_path)
    leases.take("gpu", "worker-a", megabytes=100, seconds=60)
    assert leases.renew("gpu", "worker-a", seconds=3600)["state"] == GRANTED
    assert leases.holder("gpu", at=_later(600)) == "worker-a"
    assert leases.renew("gpu", "worker-b")["state"] == REFUSED


def test_releasing_is_a_courtesy_and_never_a_requirement(tmp_path):
    """Intention: the deadline is what makes a lease safe. If a holder crashes,
    the lease ends anyway and nobody has to have remembered anything."""
    leases = _leases(tmp_path)
    leases.take("gpu", "worker-a", megabytes=1000, seconds=3600)
    # Nobody else may hand back what they are not holding.
    assert leases.release("gpu", "someone-else")["state"] == REFUSED
    assert leases.holder("gpu") == "worker-a"

    leases.release("gpu", "worker-a")
    assert leases.held() == []
    # And handing back what nobody holds is a harmless no-op, not an error —
    # a crashed holder must never leave a lease nobody is allowed to clear.
    assert leases.release("gpu", "someone-else")["state"] == "released"


def test_a_machine_that_will_not_say_is_not_a_machine_with_no_memory(tmp_path):
    """Intention: an unknown total is not a total of zero, which would refuse
    everything, and not a guess, which would admit anything. The lease is
    granted and the record says the machine never said."""
    leases = _leases(tmp_path, machine_mb=UNKNOWN)
    assert leases.free() is None
    got = leases.take("gpu", "worker-a", megabytes=99_999)
    assert got["state"] == GRANTED and got["free"] is None


def test_the_machine_reports_what_it_knows_and_says_when_it_does_not(tmp_path):
    """Intention: WARP's device layer had a fallback for every condition, so
    nobody reading a number could tell a measurement from a default."""
    said = describe()
    assert said["workers"] >= 1
    assert said["knows_memory"] is (said["memory_mb"] != UNKNOWN)
    if not said["knows_memory"]:
        assert "does not say how much memory" in said["says"]
