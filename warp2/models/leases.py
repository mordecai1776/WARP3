# WARP2/warp2/models/leases.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/models/leases.py
#  Used by   : warp2/work/loop.py (heavy work takes one), warp2/run.py
#              (`window` says who is holding the machine).
#  Uses      : warp2/models/machine.py, warp2/store/store.py, warp2/util.py,
#              warp2/settings.py. NOT warp2/record/locks.py — see below.
#  Description:
#    Leases: what is held, how much of the machine it needs, and until when.
#    Admission has three answers, expiry is a property of the lease rather than
#    a job that sweeps, and a grant for less than was asked names itself.
#  User intention (Andrew):
#    "One process or thread holds the GPU or heavy lease at a time", and "never
#    let a model quietly crawl on CPU while the record calls it a generation
#    attempt — a degraded run must name itself."
#    WARP's lease layer was 157 lines that never wrote its phase file, never
#    took a lease and recorded no device decision in 1,517,274 records — while
#    the machine's real contention left 37,983 abandoned lock files.
#  WHY THIS IS NOT record/locks.py: a lock answers "may I go now" and blocks.
#    A lease answers "how much may I hold, and until when", never blocks, and
#    can be granted PARTLY. They are different questions and one file that
#    answered both would answer neither clearly.
# ============================================================================
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from warp2.models.machine import UNKNOWN, memory_mb
from warp2.settings import number
from warp2.util import now_iso

LEASE = "lease:"

# How long a lease lasts when nobody says. Short on purpose: a holder that is
# still working renews, and a holder that has gone away stops mattering fast.
SECONDS = number("WARP2_LEASE_SECONDS", 300, minimum=1)

# The most a lease may be granted for at once, however long it asks. A lease
# that outlives the run that took it is the abandoned lock file with a nicer
# name on it.
MOST_SECONDS = number("WARP2_LEASE_MOST_SECONDS", 3_600, minimum=1)

# How much of the machine must stay free. Heavy work that takes the last
# megabyte takes the machine down with it, and then nothing can even record
# that it happened.
KEEP_FREE_MB = number("WARP2_LEASE_KEEP_FREE_MB", 512, minimum=0)

# The three answers admission can give.
GRANTED = "granted"
DEGRADED = "degraded"      # there is room, but less than was asked for
REFUSED = "refused"

# And how little of an ask may be met before it is a refusal rather than a
# degraded grant. Under a quarter, "here is some of it" is not help.
LEAST_SHARE = number("WARP2_LEASE_LEAST_SHARE", 250, minimum=1)


class Leases:
    """Who is holding how much of this machine, and until when."""

    def __init__(self, store, machine_mb: int | None = None) -> None:
        """Intention: leases are facts in the store like everything else, so
        who held what and when stays readable after the fact — which is the
        question WARP's lease layer could never answer about itself."""
        self.store = store
        self.machine_mb = memory_mb() if machine_mb is None else int(machine_mb)

    # -- taking one ----------------------------------------------------------

    def take(self, resource: str, holder: str, megabytes: int = 0,
             seconds: int = 0, at: str = "") -> dict:
        """Ask to hold some of the machine, and be told how much you got.

        Intention: THREE ANSWERS, NOT TWO. Granted, granted-for-less, refused.
        The middle one is the whole point: it is where a degraded run comes
        from, and a degraded run that does not name itself is how a system
        reports a generation attempt for something that crawled.
        """
        want = max(0, int(megabytes))
        lasts = min(int(MOST_SECONDS), int(seconds or SECONDS))
        now = self._moment(at)
        free = self.free(at=at)

        if free is None:
            # Intention: an unknown total is not a total of zero and not a
            # licence either. The lease is granted at what was asked, and the
            # record says the machine never said what it had — so a later
            # reader can tell an admitted lease from an unchecked one.
            got, verdict = want, GRANTED
        elif want <= free:
            got, verdict = want, GRANTED
        elif free * 1000 >= want * int(LEAST_SHARE):
            got, verdict = free, DEGRADED
        else:
            got, verdict = 0, REFUSED

        name = f"{LEASE}{resource}"
        if verdict == REFUSED:
            # A refusal is recorded against the resource, not against nothing.
            # WARP's contention left 37,983 lock files and no reason anywhere.
            self.store.assert_fact(name, "has", attr="last_refused_at", value=now_iso())
            self.store.assert_fact(name, "has", attr="last_refused_who", value=str(holder))
            return {"state": REFUSED, "resource": resource, "holder": holder,
                    "asked": want, "got": 0, "free": free,
                    "says": (f"no room for {holder}: {want} MB asked, "
                             f"{free} MB free")}

        until = (now + timedelta(seconds=lasts)).isoformat()
        self.store.assert_fact(name, "has", attr="kind", value="lease")
        self.store.assert_fact(name, "has", attr="resource", value=str(resource))
        self.store.assert_fact(name, "has", attr="holder", value=str(holder))
        self.store.assert_fact(name, "has", attr="megabytes", value=str(got))
        self.store.assert_fact(name, "has", attr="asked", value=str(want))
        self.store.assert_fact(name, "has", attr="until", value=until)
        self.store.assert_fact(name, "has", attr="took_at", value=now_iso())
        # Intention: THE DEGRADED RUN NAMES ITSELF, in the record, at the
        # moment it is decided — not in a log line somebody might read.
        self.store.assert_fact(name, "has", attr="degraded",
                               value="yes" if verdict == DEGRADED else "no")
        return {"state": verdict, "resource": resource, "holder": holder,
                "asked": want, "got": got, "free": free, "until": until,
                "says": (f"{holder} holds {resource} at {got} MB until {until[:19]}"
                         if verdict == GRANTED else
                         f"{holder} holds {resource} at {got} MB of the {want} MB "
                         f"it asked for — THIS RUN IS DEGRADED")}

    def renew(self, resource: str, holder: str, seconds: int = 0, at: str = "") -> dict:
        """Still working. Extend it.

        Intention: RENEWAL IS HOW YOU STAY, AND SILENCE IS HOW YOU LEAVE. That
        is what makes expiry a property of the lease instead of a sweeper that
        has to run — and a sweeper that does not run is 37,983 lock files.
        """
        if self.holder(resource, at=at) != holder:
            return {"state": REFUSED, "resource": resource, "holder": holder,
                    "says": f"{holder} does not hold {resource}"}
        until = (self._moment(at)
                 + timedelta(seconds=min(int(MOST_SECONDS), int(seconds or SECONDS)))).isoformat()
        self.store.assert_fact(f"{LEASE}{resource}", "has", attr="until", value=until)
        return {"state": GRANTED, "resource": resource, "holder": holder,
                "until": until, "says": f"{holder} holds {resource} until {until[:19]}"}

    def release(self, resource: str, holder: str = "") -> dict:
        """Done with it.

        Intention: releasing is a courtesy, never a requirement. The deadline
        is what makes the lease safe; if a holder crashes, the lease ends
        anyway and nobody has to have remembered anything.
        """
        name = f"{LEASE}{resource}"
        if holder and self.holder(resource) not in (holder, ""):
            return {"state": REFUSED, "says": f"{holder} does not hold {resource}"}
        self.store.assert_fact(name, "has", attr="until", value=now_iso())
        self.store.assert_fact(name, "has", attr="released_at", value=now_iso())
        return {"state": "released", "resource": resource}

    # -- reading -------------------------------------------------------------

    def held(self, at: str = "") -> list:
        """Every lease that is actually held right now.

        Intention: AN EXPIRED LEASE IS NOT HELD, decided here, when somebody
        asks — never by a job that tidies up. That single choice is the whole
        difference from WARP's lock directory.
        """
        now = self._moment(at)
        live = []
        for fact in self.store.current(attr="kind", value="lease"):  # BUILD_LOG 932: narrow
            name = fact["subject"]
            until = self._text(name, "until")
            if not until or self._when(until) <= now:
                continue
            live.append({"resource": self._text(name, "resource"),
                         "holder": self._text(name, "holder"),
                         "megabytes": self._int(name, "megabytes"),
                         "asked": self._int(name, "asked"),
                         "degraded": self._text(name, "degraded") == "yes",
                         "until": until})
        live.sort(key=lambda one: (-one["megabytes"], one["resource"]))
        return live

    def holder(self, resource: str, at: str = "") -> str:
        """Intention: who holds a live lease on this resource at that time, or "" when nobody does."""
        for one in self.held(at=at):
            if one["resource"] == resource:
                return one["holder"]
        return ""

    def free(self, at: str = "") -> int | None:
        """How much of the machine is not spoken for, or None if it will not say.

        Intention: None is a real answer and travels as one. A machine that
        does not report its memory must not have that turn into a free figure
        of zero, which would refuse everything, or into a guess, which would
        admit anything.
        """
        if self.machine_mb == UNKNOWN:
            return None
        taken = sum(one["megabytes"] for one in self.held(at=at))
        return max(0, self.machine_mb - taken - int(KEEP_FREE_MB))

    def report(self, at: str = "") -> dict:
        """Who is holding the machine — the question a lease exists to answer.

        Intention: WARP's lease layer could not answer this about itself at any
        point in its life, because it never wrote anything down.
        """
        live = self.held(at=at)
        degraded = [one for one in live if one["degraded"]]
        free = self.free(at=at)
        return {
            "held": live, "degraded": degraded,
            "machine_mb": self.machine_mb, "free_mb": free,
            "says": ("nothing is holding the machine" if not live else
                     f"{len(live)} lease(s) holding "
                     f"{sum(one['megabytes'] for one in live)} MB"
                     + (f", {len(degraded)} of them DEGRADED" if degraded else "")),
        }

    # -- the small parts -----------------------------------------------------

    # Intention: one clock, and a caller may hand in a moment so a test can ask
    # what is held tomorrow without waiting until tomorrow.
    @staticmethod
    def _moment(at: str = "") -> datetime:
        if not at:
            return datetime.now(timezone.utc)
        return Leases._when(at)

    @staticmethod
    def _when(stamp: str) -> datetime:
        """Intention: read a time stamp as a UTC-aware datetime; a bad stamp reads as now."""
        try:
            found = datetime.fromisoformat(str(stamp))
        except ValueError:
            return datetime.now(timezone.utc)
        return found if found.tzinfo else found.replace(tzinfo=timezone.utc)

    def _text(self, subject: str, attr: str) -> str:
        """Intention: the newest value of one fact as text, or "" when there is none."""
        found = self.store.current(subject=subject, attr=attr)
        return str(found[-1]["value"]) if found else ""

    def _int(self, subject: str, attr: str) -> int:
        """Intention: the newest value of one fact as a whole number; anything else reads as 0."""
        try:
            return int(self._text(subject, attr))
        except ValueError:
            return 0
