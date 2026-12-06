# WARP3/warp2/work/queue.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/queue.py
#  Used by   : the loop (this piece), which offers derived work to it and takes
#              the next thing to do from it.
#  Uses      : warp2/store/store.py (an item is a fact like everything else),
#              warp2/work/settled.py (what was true when an item was set down),
#              warp2/settings.py, warp2/util.py; stdlib datetime.
#  Description:
#    The bounded queue. How much work may be open at once is DERIVED from how
#    much actually gets finished, and when it is full the source is refused.
#  User intention (Andrew):
#    The measured defect this exists to end: WARP held 20,172 open build items
#    and had finished 185. Little's Law says the rest — an unbounded queue is
#    not a queue with a long wait, it is the decision that waiting time has no
#    ceiling. So the bound is real, it is derived rather than chosen (Adaptive:
#    "the design removes the need for the limit"), and a full queue REFUSES the
#    source instead of absorbing it.
# ============================================================================
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

from warp2.settings import fraction, number
from warp2.util import now_iso
from warp2.work import settled
from warp2.work.cadence import by_cost
from warp2.work.owner import owner_of
from warp2.record.swallowed import noted

# How long an item may reasonably wait between being raised and being finished.
# This is the one number a person sets, and everything else follows from it:
# with a measured finish rate, the queue length that keeps this promise is
# arithmetic, not judgement.
TARGET_WAIT_HOURS = fraction("WARP3_WORK_TARGET_WAIT_HOURS", 24.0, minimum=0.01)

# What the queue may hold before anything has been finished — enough to get
# started, small enough that a first run cannot bury itself.
UNMEASURED_CAPACITY = number("WARP3_WORK_UNMEASURED_CAPACITY", 12, minimum=1)

# The floor and the ceiling on the derived bound. The floor keeps one item
# always admissible so a slow start cannot deadlock; the ceiling is the last
# guard against a burst of finishes opening the gates.
MIN_CAPACITY = number("WARP3_WORK_MIN_CAPACITY", 1, minimum=1)
MAX_CAPACITY = number("WARP3_WORK_MAX_CAPACITY", 500, minimum=1)

# How far back to look when measuring how much gets finished.
WINDOW_HOURS = fraction("WARP3_WORK_WINDOW_HOURS", 168.0, minimum=0.1)

# The shortest span a rate may be computed over. A minute of work does not
# prove an hourly rate, and dividing by a fraction of a second would let three
# quick finishes claim thousands an hour and open the gates on that.
MIN_SPAN_HOURS = fraction("WARP3_WORK_MIN_SPAN_HOURS", 0.25, minimum=0.001)

OPEN = "open"
DONE = "done"
SUNK = "sunk"
# Intention (Andrew, 2026-10-29; BUILD_LOG 911): set down after a failed attempt — learned from, not open and not sunk.
LEARNED = "learned"


class Refused(RuntimeError):
    """The queue would not take the work, and says why.

    Intention: back-pressure has to be felt by whatever is producing the work.
    A refusal that is logged and swallowed is the unbounded queue again, with
    extra steps.
    """


# Intention: so an owner served a moment ago is a small number rather than a
# zero that wipes its rank out entirely (#126).
_TINY = 1e-3


class WorkQueue:
    """What is open, how much may be, and what to do next.

    Intention: an item is an ordinary subject in the store, so the queue is a
    question rather than a second place where state lives. That also means the
    whole history of an item — raised, ranked, finished or sunk — is readable
    afterwards without anything extra being written down.
    """

    def __init__(self, store, target_wait_hours: float = 0.0, deadlines=None) -> None:
        """Intention: keep the store, the target wait time, and the measured cost of each kind of work."""
        self.store = store
        self.target_wait_hours = float(target_wait_hours or TARGET_WAIT_HOURS)
        # Intention: the measured cost of each kind, passed in rather than
        # opened here — the record of timings has one owner and the queue is a
        # reader of it. None means nothing is known and nothing is tilted.
        self.deadlines = deadlines

    # -- the bound -----------------------------------------------------------

    def throughput(self, kind: str = "") -> dict:
        """How much actually gets finished, per hour, measured.

        Intention: the loop's own rate, taken from the record of what it did —
        not a setting, not an estimate. Everything the bound promises rests on
        this number being real.

        PER KIND, because different work has different service times and one
        rate for all of them is the wrong number for every one. Found by the
        soak: describing is fast, so thirty-eight quick describes measured a
        rate that opened the bound to its ceiling — and the bound is what stops
        twenty thousand SLOW build items being raised. A rate measured on cheap
        work must not set the bound that expensive work then fills.
        """
        now = datetime.now(timezone.utc)
        since = now - timedelta(hours=WINDOW_HOURS)
        finished = [f for f in self._finished_since(since)
                    if not kind or _kind_of(self.store, f["subject"]) == kind]
        # Intention: OVER THE TIME ACTUALLY OBSERVED, NOT OVER THE WINDOW.
        # Dividing by the whole window says a system that has been running for
        # thirty seconds and finished eight things does 0.05 an hour — so the
        # bound collapsed to one item the moment the rate became measurable,
        # and a loop that had just proved it could work was told it could not
        # have any. Found by a forty-pass soak. The window is how far back to
        # LOOK; the span is how long it took.
        span = _span_hours(finished, now)
        rate = len(finished) / span if span > 0 else 0.0
        return {"finished": len(finished), "per_hour": rate, "hours": round(span, 4),
                "basis": "measured" if len(finished) >= 3 else "unmeasured"}

    def reliability(self, kind: str = "") -> int | None:
        """Of this kind's finished work, how much of it actually closed, 0..1000.

        Intention: ROW 7.25. A doer's confidence that it can do a kind of work
        is a measurement the record already holds — done against done-plus-sunk
        — and nothing was reading it, so every altering action declared a
        constant instead. NOTHING FINISHED MEANS NOTHING RETURNED: a rate with
        no denominator is the easiest way to sound certain about nothing.
        """
        done = sunk = 0
        for fact in self._work_states():
            if kind and _kind_of(self.store, fact["subject"]) != kind:
                continue
            if fact["value"] == DONE:
                done += 1
            elif fact["value"] == SUNK:
                sunk += 1
        total = done + sunk
        return int(round(1000 * done / total)) if total else None

    def capacity(self, kind: str = "") -> dict:
        """How many items of a kind may be open at once — Little's Law, applied.

            open items  =  finish rate  x  the wait we are willing to promise

        Intention: nobody chooses this. If the loop finishes two things an hour
        and an item should not wait more than a day, then forty-eight may be
        open; if it finishes nothing, almost nothing may be. That sentence is
        the whole answer to 20,172.
        """
        rate = self.throughput(kind)
        if rate["basis"] == "unmeasured":
            return {"items": int(UNMEASURED_CAPACITY), "basis": "unmeasured",
                    "kind": kind, "per_hour": rate["per_hour"]}
        derived = rate["per_hour"] * self.target_wait_hours
        items = int(max(MIN_CAPACITY, min(round(derived), MAX_CAPACITY)))
        return {"items": items, "basis": "measured", "kind": kind,
                "per_hour": rate["per_hour"]}

    # -- the door ------------------------------------------------------------

    def offer(self, item_id: str, kind: str, target: str, verification: str,
              rank: float = 0.0, deadline: str = "", stands_for: str = "") -> dict:
        """Offer work. It is taken only if there is room and it can be checked.

        Intention: two refusals, and both are the audit's findings made
        structural.

        THE FIRST — a full queue refuses the SOURCE. Not a warning, not a
        silent drop: the thing producing work is told no, and the telling is
        recorded like any other outcome. Absorbing it is how 20,172 happened.

        THE SECOND — an item that cannot say how it will be known to be
        finished is objective misspecification, which the loop literature names
        as a top failure mode and which describes most of WARP's backlog.
        `NEEDS_BUILD` with no stated test is a wish, not work.
        """
        if not str(verification or "").strip():
            raise Refused(f"{item_id}: work must say how it will be checked")
        # Intention: THE BOUND IS PER KIND, and there is a ceiling on the whole
        # queue behind it. One kind finishing quickly may not buy room for a
        # kind that does not.
        room = self.capacity(str(kind))
        open_now = len([item for item in self.open_items()
                        if item["kind"] == str(kind)])
        total = len(self.open_items())
        if total >= int(MAX_CAPACITY):
            portfolio = self.portfolio(str(kind), float(rank))
            self.store.assert_fact("queue:portfolio", "has", attr="admission",
                                   value={"item": str(item_id), "kind": str(kind),
                                          "rank": round(float(rank), 6),
                                          "reason": "global_capacity",
                                          "completion_rate": portfolio["completion_rate"],
                                          "completion_samples": portfolio["completion_samples"],
                                          "recommendation": portfolio["recommendation"]})
            raise Refused(
                f"queue is full: {total} open, ceiling {int(MAX_CAPACITY)} — "
                f"finish something before raising more")
        # Intention (2026-09-25): A STEP OF WORK ALREADY TAKEN USES THAT
        # WORK'S PLACE. `stands_for` names an open item this one is the next
        # step of — the proof of an accepted build — so it is not new work and
        # its kind's bound does not refuse it. Measured: the test kind stayed
        # full of failing tests on the warp's own modules, every proof of an
        # accepted build was refused, and no build closed after 2026-09-23.
        # The ceiling on the whole queue still holds.
        standing = bool(stands_for) and _subject(stands_for) in {
            item["item"] for item in self.open_items()}
        if open_now >= room["items"] and not standing:
            portfolio = self.portfolio(str(kind), float(rank))
            self.store.assert_fact("queue:portfolio", "has", attr="admission",
                                   value={"item": str(item_id), "kind": str(kind),
                                          "rank": round(float(rank), 6),
                                          "reason": "kind_capacity",
                                          "open": open_now, "capacity": room["items"],
                                          "lowest_open_rank": portfolio["lowest_open_rank"],
                                          "would_replace": portfolio["would_replace"],
                                          "recommendation": portfolio["recommendation"],
                                          "completion_rate": portfolio["completion_rate"],
                                          "completion_samples": portfolio["completion_samples"]})
            raise Refused(
                f"queue is full for {kind}: {open_now} open, capacity {room['items']} "
                f"({room['basis']}, {room['per_hour']:.2f} finished/hour) — "
                f"finish something before raising more"
            )
        subject = _subject(item_id)
        self.store.assert_fact(subject, "has", attr="kind", value="work")
        self.store.assert_fact(subject, "has", attr="work_kind", value=str(kind))
        self.store.assert_fact(subject, "has", attr="verification", value=str(verification))
        self.store.assert_fact(subject, "has", attr="state", value=OPEN)
        self.store.assert_fact(subject, "has", attr="rank", value=f"{float(rank):.6f}")
        self.store.assert_fact(subject, "has", attr="raised", value=now_iso())
        if deadline:
            self.store.assert_fact(subject, "has", attr="deadline", value=str(deadline))
        # The item is ABOUT its target, which is what lets the context slice and
        # the tag network reach the work from the thing and back again.
        self.store.assert_fact(subject, "derives", str(target))
        if standing:
            self.wait_on(stands_for, subject)
        return {"accepted": True, "item": subject, "open": open_now + 1,
                "capacity": room["items"]}

    def portfolio(self, kind: str, rank: float) -> dict:
        """Compare a candidate with the lowest-value admitted item.

        The decision is advisory until an explicit replacement policy is
        enabled; recording the comparison first makes portfolio policy
        explainable and reversible.
        """
        rows = [item for item in self.open_items() if item["kind"] == str(kind)]
        lowest = min((float(item.get("rank") or 0.0) for item in rows), default=None)
        completions = [f for f in self.store.current(subject="queue:portfolio", attr="completion")
                       if isinstance(f.get("value"), dict)]
        same = [f for f in completions if str(f["value"].get("kind") or kind) == str(kind)]
        completed = sum(1 for f in same if f["value"].get("worked"))
        completion_rate = (completed / len(same)) if same else None
        would_replace = lowest is not None and float(rank) > lowest
        recommendation = ("replace_lowest" if would_replace and completion_rate is not None and completion_rate < 0.75
                          else "hold" if lowest is not None else "admit_if_capacity")
        return {"kind": str(kind), "candidate_rank": float(rank),
                "lowest_open_rank": lowest,
                "would_replace": would_replace,
                "completed": completed, "completion_samples": len(same),
                "completion_rate": completion_rate,
                "recommendation": recommendation}

    def wait_on(self, item_id: str, step_id: str) -> None:
        """An open item waits while its next step is open.

        Intention: the build whose proof is asked for is not handed to a model
        again while the proof is open — rebuilding an accepted file is the
        waste that sank builds (2026-09-24). It is taken again by itself once
        the step is no longer open, whatever became of it.
        """
        self.store.assert_fact(_subject(item_id), "has", attr="waits_on", value=_subject(step_id))

    def next(self, can_do=None) -> dict | None:
        """The next thing that can actually be done, or nothing.

        Intention: cheap ON PURPOSE. WARP recomputed every item's share against
        every candidate on every pop, which was quadratic and cost 79% of its
        sourcing actions a stall notice. The rank is computed when an item is
        raised or its evidence changes; taking the best of an open set that is
        already bounded is a sort over a few dozen rows.
        """
        items = self.open_items()
        # Intention: AN ITEM WAITING ON AN OPEN STEP IS NOT NEXT (wait_on):
        # the step is the work to do, and it is in the queue itself.
        open_ids = {item["item"] for item in items}
        items = [item for item in items if not (item.get("waits_on") and item["waits_on"] in open_ids)]
        if can_do is not None:
            # Intention: THE BEST ITEM NOBODY CAN DO IS NOT THE NEXT ITEM.
            # Found on the first run with no models: the queue handed back the
            # same top-ranked unit every pass, nothing could do it, no attempt
            # was ever counted, so it never sank — and the loop was stuck on it
            # forever with work behind it that it could have finished. Taking
            # work that cannot be done is a stall wearing a queue's clothes.
            items = [item for item in items if can_do(item)]
        if not items:
            return None
        # Intention: NOT THE SAME UNIT TWICE RUNNING, WHILE ANYTHING ELSE CAN
        # BE DONE. The worth below is a gradient and gradients cannot promise
        # this: a turn resets an item to its own rank, so the highest-ranked
        # open unit simply wins again, and again. Measured 2026-09-04 with no
        # model seatable — `work:confirm:…` taken on nine passes in a row while
        # twenty-odd other units waited. Waiting longer does eventually
        # overtake, but at the measured ranks that takes 32 hours against a
        # queue that promises 24, so the promise was the thing being broken.
        #
        # One unit steps aside for one pass. That is the whole rule: it is not
        # a rotation, nothing is reserved, and with only one candidate left the
        # rule does not apply — a queue of one is not starving anybody.
        if len(items) > 1:
            latest = max(items, key=lambda i: (str(i["turn"] or ""), i["item"]))
            if latest["turn"]:
                items = [item for item in items if item is not latest]
        now = datetime.now(timezone.utc)
        served = self.owner_waits(items, now)
        items.sort(key=lambda i: (-self.worth(i, now, served), i["raised"], i["item"]))
        return items[0]

    def owner_waits(self, items: list, now=None) -> dict:
        """How long each owner waiting here has gone without a turn, and the usual wait.

        Intention: MEASURED AGAINST THE OTHERS WAITING, not against a number
        of hours. A sitting is minutes long and the queue's promise is a day,
        so a lift written as a fraction of that promise is nothing inside one
        sitting — the top-ranked project would win every turn of it, which is
        the whole complaint. Against the mean wait of the owners actually in
        the queue, an owner just served falls below one and a rested one
        rises above, whatever the time scale. An owner never served waits as
        long as the longest.
        """
        now = now or datetime.now(timezone.utc)
        rows = self.store.facts(subject_begins="turn:", attr="last_turn")   # Intention (BUILD_LOG 1656c): the KG held small
        last = {str(r.get("subject") or "")[len("turn:"):]: str(r.get("value") or "")
                for r in rows}
        waits = {}
        for item in items:
            owner = owner_of(str(item.get("target") or ""), str(item.get("kind") or ""))
            if owner in waits:
                continue
            when = last.get(owner)
            waits[owner] = _hours_since(when, now) if when else None
        longest = max([w for w in waits.values() if w is not None], default=0.0)
        for owner, wait in waits.items():
            if wait is None:
                waits[owner] = max(longest, float(self.target_wait_hours))
        return waits

    def worth(self, item: dict, now=None, served: dict | None = None) -> float:
        """An item's rank, lifted by how long it has gone without a turn.

        Intention: RANK ALONE STARVES EVERY KIND BUT THE TOP ONE. Sourcing
        already takes turns by kind when it OFFERS — `_taking_turns` exists
        because a bound filled by one kind starves the rest — and the taking
        side had no such rule at all. Measured on the 2026-08-29..09-04 run:
        `test` is worth 0.60 and `connect` 0.55, so all 80 units the loop did
        were `test`, while 16 to 19 `connect` items sat open the whole time,
        over their own capacity, refusing sourcing every pass with "queue is
        full for connect". Nothing could ever drain them.

        The lift is a GRADIENT, not a rotation: an item's worth grows with its
        wait as a fraction of the wait this queue promises, so a lower-ranked
        kind overtakes a higher one when — and only when — it has waited long
        enough that the promise is the thing at stake. Nothing is reserved for
        anybody and no kind is special.

        THE WAIT IS SINCE THE LAST TURN, NOT SINCE THE ITEM WAS RAISED, and
        that is the second half of the same defect: an item just looked at has
        not been waiting. The same run took 45 consecutive turns on one item,
        because a failed attempt left its rank exactly where it was and it won
        the next sort by the same margin. Now a turn drops it back to its own
        rank and it climbs again behind whatever else is waiting.

        The turn is `touch()`, not the attempt count — a unit nobody could be
        seated for is still a unit that was picked up, and reading the attempt
        instead put the loop back on one item for ever the moment withholding
        an attempt became the right thing to do.
        """
        rank = float(item.get("rank") or 0.0)
        now = now or datetime.now(timezone.utc)
        waited = _hours_since(item.get("touched"), now)
        lifted = rank * (1.0 + waited / max(float(self.target_wait_hours), 1e-6))
        # User intention (Andrew, 2026-09-27): user-tasked work and until_it_passes
        # must stay active and cannot be starved or put aside while unfinished.
        if item.get("until_it_passes") or item.get("requested_by") == "user":
            lifted = max(lifted, 50.0) * (1.0 + waited)
        # Intention: AND WHOSE TURN IT IS (#126). Andrew: "make sure it works
        # on all of the projects each run", "and itself as well as the rest of
        # its duitys". The same gradient as the wait above, asked of the
        # OWNER: how long since this project, the WARP itself, or this duty
        # had a turn, as a fraction of the wait the queue promises. Nothing is
        # reserved and no project is special — one that has just been worked
        # on simply stops outbidding one that has been waiting.
        if served:
            owner = owner_of(str(item.get("target") or ""), str(item.get("kind") or ""))
            waited_here = float(served.get(owner, 0.0))
            usual = sum(served.values()) / len(served)
            lifted *= (waited_here + _TINY) / (usual + _TINY)
        # Intention: AND WHAT IT COSTS TILTS IT. Andrew, 2026-09-11: "adjust
        # what fires by how much time it takes" — and choosing is a kind of
        # firing. Sorting on rank alone gives an expensive kind the same
        # standing as a cheap one, so a sitting can go entirely on the dearest
        # thing the machine knows how to do and close nothing.
        #
        # A MULTIPLIER, NOT A SORT OF ITS OWN, so the rule above still decides
        # and cost only leans on it: an expensive kind still wins once it has
        # waited long enough, which is the promise the wait already makes.
        # Exactly 1.0 while nothing is measured, so a guess moves nothing.
        return lifted * by_cost(self.deadlines, str(item.get("kind") or ""))

    def touch(self, item_id: str) -> dict:
        """Say this unit has just had a turn.

        Intention: A TURN AND AN ATTEMPT ARE DIFFERENT FACTS, and `attempts`
        was doing both jobs. It could not do them both: a unit nobody could be
        seated for must not spend one of its three attempts on the machine's
        condition, but if nothing else records that it was picked, its wait
        never moves and `next()` hands back the same unit for ever — the exact
        stall the `can_do` filter exists to prevent, arriving by another door.
        Measured here on 2026-09-04 the moment the attempt was withheld: the
        same research unit taken on six passes in a row.

        So the turn is written on its own. `attempts` stays what it says it is,
        and the ordering asks the question it actually means to ask: how long
        since this was last looked at.
        """
        subject = _subject(item_id)
        when = now_iso()
        self.store.assert_fact(subject, "has", attr="touched", value=when)
        # Intention: AND WHOSE TURN IT WAS (#126). One project can hold the
        # machine for a whole sitting while the others wait — measured
        # 2026-09-20: 36 of the week's 45 build attempts were one project's.
        # Writing down when each owner last had a turn is what lets `worth`
        # lift whoever has waited longest, the same way it lifts a waiting
        # unit.
        # Intention: the item is ABOUT its target through `derives` (see
        # `offer`), which is where the owner is read from.
        owner = owner_of(_object(self.store, subject, "derives"), _kind_of(self.store, subject))
        self.store.assert_fact(f"turn:{owner}", "has", attr="last_turn", value=when)
        return {"item": subject, "owner": owner}

    def rerank(self, item_id: str, rank: float, why: str = "") -> dict:
        """Intention: set an item's new rank (and why) as a new fact, so its past ranks can still be read."""
        # Intention: ranks move when the evidence moves, not on a timer, and the
        # move supersedes rather than overwrites — so why an item rose can be
        # read afterwards.
        subject = _subject(item_id)
        self.store.assert_fact(subject, "has", attr="rank", value=f"{float(rank):.6f}")
        if why:
            self.store.assert_fact(subject, "has", attr="rank_reason", value=why)
        return {"item": subject, "rank": float(rank)}

    def finish(self, item_id: str, worked: bool = True, note: str = "") -> dict:
        """Close an item, which is also what raises the queue's own capacity.

        Intention: the loop's rate is not reported by the loop — it is the
        record of things it actually closed. Finishing is therefore the only
        thing that lets more work in, which is the pressure the whole design
        rests on.
        """
        subject = _subject(item_id)
        self.store.assert_fact(subject, "has", attr="state", value=DONE if worked else SUNK)
        try:
            ranked = self.store.current(subject=subject, attr="rank")
            rank = ranked[-1]["value"] if ranked else 0.0
            kind = _kind_of(self.store, subject)
            self.store.assert_fact(
                "queue:portfolio", "has", attr="completion",
                value={"item": subject, "worked": bool(worked),
                       "rank": float(rank or 0.0), "kind": kind,
                       "state": DONE if worked else SUNK})
        except Exception as exc:
            noted("warp2/work/queue.py:WorkQueue.finish", exc)
        # Intention: SETTLING A THING IS A MEASUREMENT, AND IT IS KEPT — for
        # DONE exactly as for SUNK. What was true about the target at this
        # moment is written on the item, so sourcing can tell "we already
        # learned this" from "something has changed since". Written HERE
        # because this is the one place anything settles; a second writer would
        # be a second thing to keep in step.
        #
        # It was written only for `sunk` at first, which left the closing side
        # wide open: a unit that CLOSED was raised again on the next pass and
        # closed again. The 2026-09-05 live run has every reconcile close in it
        # exactly twice — 44 closings for 22 units.
        # Intention (Andrew, 2026-09-26): "lets have it make a thing to do that
        # is done until it passes when the user ask for it and have it get back
        # to the user when it is done. We should have this be the case when ever
        # the user ask for something."
        until_passes = self.store.current(subject=subject, attr="until_it_passes")
        keep_going = until_passes and any(str(u.get("value", "")).lower() == "true" for u in until_passes) and not worked
        user_req = self.store.current(subject=subject, attr="requested_by")
        is_user = user_req and any(str(r.get("value", "")).lower() == "user" for r in user_req)
        if not keep_going:
            settled.remember(self.store, subject,
                             _object(self.store, subject, "derives"))
        else:
            self.store.assert_fact(subject, "has", attr="state", value="open")
            reason = "user asked work continues until it passes" if is_user else "warp engine task continues until verification passes"
            self.store.assert_fact(subject, "has", attr="retry_reason", value=reason)
        if note:
            self.store.assert_fact(subject, "has", attr="outcome_note", value=note)

        if is_user:
            intent_facts = self.store.current(subject=subject, attr="user_intention")
            intention = intent_facts[-1]["value"] if intent_facts else ""
            target = _object(self.store, subject, "derives") or subject
            try:
                from warp2.ask.thread import Thread, WARP
                store_state = getattr(self.store, "state", None)
                home = (store_state.parent if store_state and store_state.name == "store"
                        else (store_state or Path("state")))
                if worked:
                    Thread(home).add(
                        WARP,
                        f"✓ Done! I have finished what you asked for: \"{intention or target}\". "
                        f"All tests and gate verifications passed!",
                        target=target, status="passed"
                    )
                else:
                    Thread(home).add(
                        WARP,
                        f"⚙️ Still working on what you asked for: \"{intention or target}\" "
                        f"(this attempt did not pass yet). Continuing until it passes...",
                        target=target, status="in_progress"
                    )
            except Exception as exc:
                noted("warp2/work/queue.py:WorkQueue.finish", exc)
        return {"item": subject, "state": "open" if keep_going else (DONE if worked else SUNK),
                "capacity": self.capacity()["items"]}

    def set_aside(self, item_id: str, rules: list, level: float | None, model: str = "", note: str = "") -> dict:
        """Set a unit down as LEARNED FROM after an attempt the check refused.

        Intention (Andrew, 2026-10-29: "The fact that it hasn't proven something shouldn't be a barrier"; the hybrid
        he chose; BUILD_LOG 911): a failed attempt is not a unit left open to be tried the same way again, and not
        a unit sunk — it is a lesson. The attempt is already in the record for training (warp2/train/outputs.py);
        the unit leaves the open queue (room for other work) carrying the rules it failed, the level the best model
        had on them then, and who tried, and comes back when a model's level on those rules has risen
        (warp2/work/reopen.py). Written here because the queue is the one writer of a unit's state.
        """
        subject = _subject(item_id)
        self.store.assert_fact(subject, "has", attr="state", value=LEARNED)
        self.store.assert_fact(subject, "has", attr="learned_from", value=", ".join(str(r) for r in rules) or "unknown")
        self.store.assert_fact(subject, "has", attr="learned_level",
                               value="" if level is None else f"{float(level):.6f}")
        if model:
            self.store.assert_fact(subject, "has", attr="learned_model", value=str(model))
        if note:
            self.store.assert_fact(subject, "has", attr="outcome_note", value=str(note))
        # Intention: held down like any settled unit, so sourcing does not raise it again as new work while its target
        # is unchanged; `reopen` forgets the shape when its level has risen.
        settled.remember(self.store, subject, _object(self.store, subject, "derives"))
        try:
            kind = _kind_of(self.store, subject)
            self.store.assert_fact("queue:portfolio", "has", attr="completion",
                                   value={"item": subject, "worked": False, "kind": kind, "state": LEARNED,
                                          "rules": [str(r) for r in rules]})
        except Exception as exc:
            noted("warp2/work/queue.py:WorkQueue.set_aside", exc)
        return {"item": subject, "state": LEARNED, "rules": [str(r) for r in rules], "level": level,
                "capacity": self.capacity()["items"]}

    def learned_items(self) -> list:
        """Intention: every unit set down as learned, with what it failed and the level it was set down at."""
        out = []
        for fact in self._work_states():
            if fact["value"] != LEARNED:
                continue
            subject = fact["subject"]
            rules = [r.strip() for r in _text(self.store, subject, "learned_from").split(",") if r.strip()]
            said = _text(self.store, subject, "learned_level")
            try:
                level = float(said) if said else None
            except ValueError:
                level = None
            out.append({"item": subject, "rules": [r for r in rules if r != "unknown"], "level": level,
                        "model": _text(self.store, subject, "learned_model"),
                        "kind": _text(self.store, subject, "work_kind")})
        return out

    def reopen(self, item_id: str, why: str) -> dict:
        """Put a settled item back to open, for a stated reason.

        Intention: THE MIRROR OF `finish`, HERE FOR THE REASON `finish` IS HERE.
        The queue is the one writer of a work item's state — the STANDING RULE
        of 2026-09-04, after 118 subject/attribute pairs were found with two
        live answers. A correction that reopened items by asserting `state`
        itself would be exactly that second writer, however careful it was.

        The closure is ENDED with the reason rather than quietly replaced, and
        the reading that held the item down is ended with it: `settled.held_down`
        refuses to raise a settled item while nothing about its target has
        changed, so leaving the shape behind would put the item back to open and
        keep it unreachable — which is no correction at all.
        """
        subject = _subject(item_id)
        for fact in self.store.current(subject=subject, attr="state"):
            if str(fact["value"]) in settled.SETTLED:
                self.store.invalidate(str(fact["key"]), reason=str(why))
        self.store.assert_fact(subject, "has", attr="state", value=OPEN)
        forgotten = settled.forget(self.store, subject, why)
        return {"item": subject, "state": OPEN, "shape_forgotten": forgotten}

    # -- reading -------------------------------------------------------------

    def _written_through(self):
        """Where the fact lane is up to, or None when this store cannot say.

        Intention: THE ONE KEY FOR EVERY MEMO BELOW. Any write to the store
        moves it, so an answer kept under it is exactly as current as asking
        again. A store with no lane (a test double) is simply asked every time.
        """
        return getattr(getattr(self.store, "lane", None), "_seq", None)

    def _work_states(self) -> list:
        """Every current `state` fact that belongs to a work item.

        Intention: MEASURED 2026-09-23. `derive_work` spent 5.7 s of its 13.7 s
        offering nothing: every offer re-read every state fact in the store,
        and asked the store once per subject whether it was work — three and
        four times per offer, through `open_items`, `throughput` and the
        ledger. The answer only changes when the store is written, so it is
        kept until it is.
        """
        seq = self._written_through()
        memo = getattr(self, "_states_memo", None)
        if seq is not None and memo is not None and memo[0] == seq:
            return memo[1]
        # Intention (2026-11-22, measured on the PC: current(attr="state") 29.6 s cold for 10,343 rows, then one
        # question per subject about its kind - 5,083 of them work): who is in which state, and which things are
        # work, are read from the attributes' own columns (store.said_now_of) - the same subjects, states and order.
        # Each fact here is {"subject", "value"}; throughput reads the time a unit finished on its own (_finished_since).
        from warp2.store.store import said_now_of
        work = {f["subject"] for f in said_now_of(self.store, "kind")
                if str(f["subject"]).startswith("work:") and str(f["value"]) == "work"}
        got = [fact for fact in said_now_of(self.store, "state") if fact["subject"] in work]
        self._states_memo = (seq, got)
        return got

    def _finished_since(self, since) -> list:
        """Intention (2026-11-22): the work units whose standing state is DONE and that were finished after `since`, as
        their state facts (with valid_from). Only the facts recorded since then are read - a fact is recorded at or
        after the time it is valid from - and each is kept when it is still the unit's state.

        Intention (2026-12-06, BUILD_LOG 2727): NO subject_begins="work:" here. That condition made the KG walk and
        read the name of every thing beginning "work:" in its book on each call (the live stacks of 08:20 and 08:28
        UTC were inside names.beginning under this line), and derive_work's offering ran 1,149 s for 6 items. The
        answer does not need it: `finished` holds only work units, so a DONE state fact of anything else is dropped
        by the same membership check below."""
        finished = {f["subject"] for f in self._work_states() if f["value"] == DONE}
        recent = self.store.facts(attr="state", value=DONE, since=since.isoformat())
        newest: dict = {}
        for fact in recent:   # oldest first, so a unit said DONE twice keeps its newest, as current() did
            if fact["subject"] in finished:
                newest[fact["subject"]] = fact
        return [f for f in newest.values() if _after(f["valid_from"], since)]

    def open_items(self) -> list:
        """Every open work item, with what the loop needs to choose between them.

        Intention: kept until the store is next written, like the states it is
        built from. Each call hands back fresh dicts, so a caller that changes
        one cannot change the next caller's answer.
        """
        seq = self._written_through()
        memo = getattr(self, "_open_memo", None)
        if seq is None or memo is None or memo[0] != seq:
            memo = (seq, self._read_open_items())
            self._open_memo = memo
        return [dict(item) for item in memo[1]]

    def _read_open_items(self) -> list:
        """Intention: every open work item with the fields the loop and worker need, read from current facts."""
        # Intention: one query, and it reads the CURRENT state — an item that
        # was finished is not open, and nothing has to be removed from anywhere
        # for that to be true.
        out = []
        for fact in self._work_states():
            if fact["value"] != OPEN:
                continue
            subject = fact["subject"]
            out.append({
                "item": subject,
                "rank": _number(self.store, subject, "rank"),
                "raised": _text(self.store, subject, "raised"),
                "kind": _text(self.store, subject, "work_kind"),
                # Intention: what the item is ABOUT travels with it. The loop
                # and the worker both need it, and reading it from the record
                # rather than unpicking the id means a renamed id cannot point
                # the work at the wrong thing.
                "target": _object(self.store, subject, "derives"),
                "verification": _text(self.store, subject, "verification"),
                "deadline": _text(self.store, subject, "deadline"),
                "until_it_passes": _text(self.store, subject, "until_it_passes") == "true",
                "requested_by": _text(self.store, subject, "requested_by"),
                # Intention: the step this item waits on, when it has one (wait_on).
                "waits_on": _text(self.store, subject, "waits_on"),
                # Intention: WHEN THIS ITEM LAST HAD A TURN, which is what the
                # worth below is a wait against. Three readings, in the order
                # they are trustworthy: the turn itself, written by `touch()`
                # when the loop picks the unit up; failing that the stamp on
                # its last attempt, which is what items raised before `touched`
                # existed still carry; and failing both, when it was raised,
                # because a unit that has never been looked at has been waiting
                # since it was asked for.
                "touched": (_text(self.store, subject, "touched")
                            or _stamp(self.store, subject, "attempts")
                            or _text(self.store, subject, "raised")),
                # Intention: THE TURN ITSELF, WITH NO FALLBACK. `touched` above
                # answers "how long has this been waiting" and falls back to
                # when the item was raised, which is right for a wait and wrong
                # for "did this just have a turn" — reading it that way made
                # the newest-RAISED item step aside for a turn it never had.
                # Empty means it has never been picked up.
                "turn": _text(self.store, subject, "touched"),
            })
        return out

    def ledger(self) -> dict:
        """The output ledger — the loop's own scoreboard.

        Intention: the audit's second rule. Built and proven against open, in
        one call, because a change is only an improvement if this moves. WARP
        could count these and nothing ever read them.
        """
        states: dict[str, int] = {}
        for fact in self._work_states():
            states[fact["value"]] = states.get(fact["value"], 0) + 1
        done = states.get(DONE, 0)
        opened = states.get(OPEN, 0)
        total = done + opened + states.get(SUNK, 0)
        # Intention: THE CAPACITY IS PER KIND, so reporting one number for the
        # queue would say 500 while `build` is rationed to twelve — a figure
        # that is true of nothing and reassuring about everything.
        by_kind = {}
        for item in self.open_items():
            by_kind.setdefault(item["kind"], 0)
            by_kind[item["kind"]] += 1
        room = {kind: self.capacity(kind)["items"] for kind in sorted(by_kind)}
        # Capacity is derived from recent throughput and can legitimately fall
        # below work that was already admitted.  Surface that state explicitly
        # so the observer/doctor can distinguish "full" from "temporarily over
        # the newly-derived bound"; never hide or delete admitted work.
        over = {kind: max(0, by_kind[kind] - room[kind])
                for kind in sorted(by_kind)}
        return {"done": done, "open": opened, "sunk": states.get(SUNK, 0),
                "share_done": round(done / total, 4) if total else 0.0,
                "open_by_kind": by_kind, "capacity_by_kind": room,
                "over_capacity_by_kind": over,
                "over_capacity": sum(over.values()),
                "ready_for_new_work": sum(over.values()) == 0,
                "ceiling": int(MAX_CAPACITY),
                "capacity": self.capacity()["items"]}


# Intention: IS THIS A UNIT OF WORK AT ALL. `state` is a plain attribute that
# anything may carry, and a PROJECT has `state = open` for its own reasons — so
# the queue counted six projects as six open work items, and the ledger counted
# them too. Found by reading the doctor's own output, where six items had no
# kind at all. The name is checked first because it is free; the fact is what
# decides, because a name is a convention and a fact is a claim.
# Intention: what kind of work an item is, read once per question rather than
# carried around. The kind lives on the item like every other fact about it.
def _kind_of(store, subject: str) -> str:
    facts = store.current(subject=subject, attr="work_kind")
    return str(facts[0]["value"]) if facts else ""


# Intention: how long the measurement actually covers — from the first finish
# in the window to now, never less than a floor, because a rate computed over
# a fraction of a second is a number about the clock rather than about the work.
def _span_hours(finished: list, now) -> float:
    if not finished:
        return float(WINDOW_HOURS)
    stamps = []
    for fact in finished:
        try:
            stamps.append(datetime.fromisoformat(str(fact["valid_from"])))
        except (TypeError, ValueError):
            continue
    if not stamps:
        return float(WINDOW_HOURS)
    earliest = min(stamps)
    if earliest.tzinfo is None:
        earliest = earliest.replace(tzinfo=timezone.utc)
    hours = (now - earliest).total_seconds() / 3600.0
    return max(float(MIN_SPAN_HOURS), min(float(WINDOW_HOURS), hours))


# Intention: one place that names an item, so a work id and its subject can
# never drift apart.
def _subject(item_id: str) -> str:
    text = str(item_id)
    return text if text.startswith("work:") else f"work:{text}"


def _text(store, subject: str, attr: str) -> str:
    """Intention: read one attribute of a subject from the store as text; "" when none."""
    facts = store.current(subject=subject, attr=attr)
    return str(facts[0]["value"]) if facts else ""


# Intention: WHEN a fact was stated, rather than what it says. The store keeps
# `valid_from` on every row, so "when was this item last attempted" is already
# in the record and needs nothing written to answer it.
def _stamp(store, subject: str, attr: str) -> str:
    facts = store.current(subject=subject, attr=attr)
    return str(facts[0].get("valid_from") or "") if facts else ""


# Intention: how long ago, in hours, and never negative. A stamp that will not
# parse means "no measured wait" rather than an exception in the middle of the
# sort — an unreadable timestamp must not be able to make the queue unorderable.
def _hours_since(stamp, now) -> float:
    try:
        when = datetime.fromisoformat(str(stamp))
    except (TypeError, ValueError):
        return 0.0
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, (now - when).total_seconds() / 3600.0)


# Intention: the same reading for the other side of a fact — what an item
# points at, rather than what it says about itself.
def _object(store, subject: str, relation: str) -> str:
    facts = store.current(subject=subject, relation=relation)
    return str(facts[0]["object"]) if facts else ""


# Intention: a rank arrives from the store as text, and a value that will not
# parse must not make the whole queue unorderable — it sorts last instead.
def _number(store, subject: str, attr: str) -> float:
    try:
        return float(_text(store, subject, attr) or 0.0)
    except ValueError:
        return 0.0


# Intention: timestamps arrive as text from the store, and a comparison that
# quietly fails would make the throughput window meaningless rather than wrong
# in a way anyone would notice.
def _after(stamp: str, moment: datetime) -> bool:
    try:
        return datetime.fromisoformat(str(stamp)) >= moment
    except (TypeError, ValueError):
        return False
