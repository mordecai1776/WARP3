# WARP2/warp2/train/mistakes.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/mistakes.py
#  Used by   : warp2/work/loop.py (writes one on every refused write, reads the
#              worst before a training round), warp2/train/weights.py (what a
#              mistake is worth in the corpus), warp2/train/competence.py.
#  Uses      : the store, warp2/settings.py, warp2.util (sha256_hex).
#  Description:
#    How often each thing has been refused, for what, and how much of the
#    machine's recent work the door has been accepting. Counted where it
#    happens; read cheaply anywhere.
#  User intention (Andrew, 2026-09-11):
#    "when a mistake is made it should be added to the training weighted to
#    where it needs to be."
#
#    A COUNTER, AND HERE IS WHY IT HAS TO BE ONE. Two records already held
#    refusals and NEITHER could be counted.
#
#    The fact lane holds the complaint text, and the store refuses to record a
#    restatement of something already exactly true — the fact key covers
#    subject, relation, attribute and value, so a file refused sixteen times
#    for one identical complaint is ONE row there for ever. Measured on
#    Andrew's lane: 65.2% of every assert ever made was a restatement, and not
#    writing them is the compression he asked for. That record can say WHAT is
#    wrong and never HOW OFTEN.
#
#    The write lane appends every event — but a refused write never reaches it.
#    The gate refuses inside `pathway.act`, so `Writes.write` is never called
#    and no receipt is appended. MEASURED on the live record 2026-09-11: the
#    write lane held 115 accepted writes and ZERO refusals, while the pathway
#    journal held 140 refusals of `write_file` over the same twelve days. A
#    reading built on the write lane would have said this machine gets
#    everything right and needs no training at all — the exact opposite of the
#    truth, and it would have set the training budget.
#
#    The pathway journal has both, and cannot be the source either: 20,799
#    entries and 20 MB, of which write_file is 255. Reading a window of it
#    costs the whole file and yields a couple of dozen useful lines.
#
#    So the count is kept as a NUMBER, which is a belief that changes — and a
#    changing value is recorded every time, because it is never a restatement.
#    One live row per thing, read with one indexed question.
# ============================================================================
from __future__ import annotations

from warp2.settings import fraction
from warp2.util import sha256_hex
from warp2.record.swallowed import noted

# How many times this thing has been refused, all reasons together.
REFUSALS = "refusals"

# How many times for ONE reason. The reason's digest is in the name because an
# attribute holds one live value per subject, so a single `refused_for` could
# hold only the last reason counted.
FOR = "refused_for:"

# The attribute `put_down` writes with the complaint text itself. It is what the
# NEXT ATTEMPT is shown, and it is the only place the words live.
COMPLAINT = "last_complaint"

# Negative stamp provenance and appeal path attributes.
STAMPED_BY = "stamped_by"
APPEAL_CHECK = "appeal_check"
OVERTURNED_BY = "overturned_by"
BAD_STAMPS = "bad_stamps"
BAD_STAMP_FOR = "bad_stamp_for:"
DEFAULT_APPEAL = "re-run verification check on current bytes"

# Where the running tally of accepted against refused is kept.
DOOR = "warp2:door"
ACCEPTED = "accepted"
REFUSED = "refused"

# How much of the tally survives each write. Competence has to be about NOW —
# Andrew asked for a training share that goes "down as it makes less mistakes",
# and a lifetime ratio can never recover from a bad first week. At 0.98 the
# tally is a moving average over roughly the last fifty writes: long enough to
# be steady, short enough that a run of good work is felt within an hour.
KEEP = fraction("WARP2_DOOR_DECAY", 0.98, minimum=0.5)


def digest_of(said: str) -> str:
    """A short, stable name for one complaint.

    Intention: the complaint itself cannot be part of an attribute name — it is
    four hundred characters of prose with colons and quotes in it. The digest
    is the same length whatever was said, and the same reason always lands on
    the same counter, which is the entire trick.
    """
    return sha256_hex(str(said or "").strip().encode("utf-8"))[:12]


def _count(store, subject: str, attr: str) -> float:
    """One counter, read as a number, never raising.

    Intention: a value that will not parse reads as none. A counter that
    throws would stop the loop at the moment it was trying to record that
    something had gone wrong, which is the worst possible time.
    """
    if store is None or not subject:
        return 0.0
    facts = store.current(subject=str(subject), attr=str(attr))
    if not facts:
        return 0.0
    try:
        return max(0.0, float(facts[0]["value"]))
    except (TypeError, ValueError):
        return 0.0


def _text(store, subject: str, attr: str) -> str:
    """Intention: read one text attribute of a subject from the store, or empty string when absent."""
    if store is None or not subject:
        return ""
    facts = store.current(subject=str(subject), attr=str(attr))
    return str(facts[0]["value"]) if facts else ""


class Mistakes:
    """How often each thing has been refused, and how the door is doing overall."""

    def __init__(self, store) -> None:
        """Intention: keep the store the refusal counts are read from."""
        self.store = store

    # -- writing, from the one place that knows ------------------------------

    def note(self, target: str, said: str, stamped_by: str = "",
             appeal_check: str = "") -> dict:
        """One refusal of one thing, for one reason, carrying how to appeal it.

        Intention: THREE COUNTS FROM ONE EVENT, because three questions get
        asked of it — how bad is this thing, how bad is this particular lesson,
        and how is the machine doing overall. Deriving any of them from the
        others afterwards is not possible. Every negative stamp also carries an
        appeal path so a stamp that fails re-test can be overturned and marked
        as a bad stamp.
        """
        if self.store is None or not target:
            return {"target": str(target), "refusals": 0, "for_this": 0,
                    "appeal_check": str(appeal_check or DEFAULT_APPEAL)}
        been = int(_count(self.store, target, REFUSALS)) + 1
        self.store.assert_fact(str(target), "has", attr=REFUSALS, value=str(been))
        here = FOR + digest_of(said)
        for_this = int(_count(self.store, target, here)) + 1
        self.store.assert_fact(str(target), "has", attr=here, value=str(for_this))
        if said:
            self.store.assert_fact(str(target), "has", attr=COMPLAINT, value=str(said))
        if stamped_by:
            self.store.assert_fact(str(target), "has", attr=STAMPED_BY, value=str(stamped_by))
        if appeal_check:
            self.store.assert_fact(str(target), "has", attr=APPEAL_CHECK, value=str(appeal_check))
        self.tally(REFUSED)
        try:
            from warp2.store.problem_web import ProblemWeb
            root_dir = getattr(self.store, "path", None)
            state_dir = root_dir.parent if (root_dir and hasattr(root_dir, "parent")) else None
            pweb = ProblemWeb(store=self.store, state_dir=state_dir)
            pweb.record_incident(source=str(target), error_text=str(said))
        except Exception as exc:
            noted("warp2/train/mistakes.py:Mistakes.note", exc)
        return {"target": str(target), "refusals": been, "for_this": for_this,
                "appeal_check": str(appeal_check or _text(self.store, target, APPEAL_CHECK) or DEFAULT_APPEAL)}

    def appeal(self, target: str, passed: bool, by: str = "",
               stamper: str = "", said: str = "") -> dict:
        """Re-test a negative stamp on `target`; if the re-test passes, overturn the stamp and mark it as a bad stamp.

        Intention (Andrew, 2026-10-18): every negative stamp carries an appeal
        path, and a stamp that fails re-test is marked as a bad stamp — "every
        failure mints a new error type" applied to stamps.
        """
        if self.store is None or not target:
            return {"target": str(target), "overturned": False, "status": "no_store"}
        latest = self.latest(target)
        complaint = str(said or latest.get("said") or "refusal")
        who = str(stamper or latest.get("stamped_by") or "gate")
        if not passed:
            return {"target": str(target), "overturned": False, "status": "upheld",
                    "stamper": who, "appeal_check": latest.get("appeal_check", DEFAULT_APPEAL)}
        verifier = str(by or latest.get("appeal_check") or DEFAULT_APPEAL)
        self.store.assert_fact(str(target), "has", attr=OVERTURNED_BY, value=verifier)
        sig = digest_of(complaint)
        bad_total = int(_count(self.store, who, BAD_STAMPS)) + 1
        self.store.assert_fact(who, "has", attr=BAD_STAMPS, value=str(bad_total))
        bad_here = int(_count(self.store, who, BAD_STAMP_FOR + sig)) + 1
        self.store.assert_fact(who, "has", attr=BAD_STAMP_FOR + sig, value=str(bad_here))
        self.tally(ACCEPTED)
        error_type = f"problem:contract:gate:bad_stamp:{sig}"
        try:
            from warp2.store.problem_web import ProblemWeb
            root_dir = getattr(self.store, "path", None)
            state_dir = root_dir.parent if (root_dir and hasattr(root_dir, "parent")) else None
            pweb = ProblemWeb(store=self.store, state_dir=state_dir)
            incident = pweb.record_bad_stamp(stamper=who, target=str(target),
                                             complaint=complaint, digest=sig)
            error_type = str(incident.get("node_id") or error_type)
        except Exception as exc:
            noted("warp2/train/mistakes.py:Mistakes.appeal", exc)
        return {
            "target": str(target),
            "overturned": True,
            "status": "bad_stamp",
            "stamper": who,
            "overturned_by": verifier,
            "bad_stamps": bad_total,
            "bad_for_this": bad_here,
            "error_type": error_type,
        }

    def bad_stamps(self, stamper: str, said: str = "") -> int:
        """Intention: how many negative stamps from `stamper` failed re-test on appeal, overall or for one complaint."""
        if not stamper:
            return 0
        if not said:
            return int(_count(self.store, stamper, BAD_STAMPS))
        return int(_count(self.store, stamper, BAD_STAMP_FOR + digest_of(said)))

    def note_accepted(self) -> None:
        """One thing the door let through.

        Intention: the other half of the tally. Counting only refusals would
        make a machine that is asked to do more look worse than one that is
        asked to do nothing.
        """
        self.tally(ACCEPTED)

    def tally(self, which: str) -> float:
        """Add one to a running tally and let the rest of it fade.

        Intention: A MOVING AVERAGE, WRITTEN DOWN. Both tallies decay on every
        event, so the pair keeps its meaning as a ratio while forgetting at a
        steady rate — a machine that spent a week getting everything refused
        and then learned is not held to that week.
        """
        if self.store is None:
            return 0.0
        for name in (ACCEPTED, REFUSED):
            was = _count(self.store, DOOR, name)
            now = was * float(KEEP) + (1.0 if name == which else 0.0)
            self.store.assert_fact(DOOR, "has", attr=name, value=f"{now:.4f}")
        return _count(self.store, DOOR, which)

    def door(self) -> dict:
        """The running tally, as it stands."""
        return {"accepted": round(_count(self.store, DOOR, ACCEPTED), 4),
                "refused": round(_count(self.store, DOOR, REFUSED), 4)}

    # -- reading -------------------------------------------------------------

    def repeats(self, target: str, said: str = "") -> int:
        """How many times this thing has been refused, for this reason or at all."""
        if not target:
            return 0
        if not said:
            return int(_count(self.store, target, REFUSALS))
        return int(_count(self.store, target, FOR + digest_of(said)))

    def targets(self) -> list:
        """Every thing that has ever been refused, as (target, count).

        Intention: THE NARROW DOOR. One indexed question over one attribute,
        two columns wide — not a scan, and not a query per file.
        """
        if self.store is None:
            return []
        seen = []
        for subject, value in self.store.attributed(REFUSALS):
            try:
                seen.append((str(subject), int(float(value))))
            except (TypeError, ValueError):
                continue
        return sorted(seen)

    def latest(self, target: str) -> dict:
        """The most recent complaint about one thing, how often it has come, who stamped it, and its appeal path.

        Intention: the count of THE REASON, not of the thing. Refused three
        times for three different reasons is a file being worked on; refused
        three times for one reason is a lesson that is not landing, and only
        the second is worth bending a training round towards.
        """
        total = self.repeats(target)
        said = _text(self.store, target, COMPLAINT)
        appeal_check = _text(self.store, target, APPEAL_CHECK) or (DEFAULT_APPEAL if total > 0 else "")
        stamped_by = _text(self.store, target, STAMPED_BY)
        return {"target": str(target), "said": said, "total": total,
                "repeats": self.repeats(target, said) if said else total,
                "stamped_by": stamped_by, "appeal_check": appeal_check}

    def worst(self, limit: int = 0) -> list:
        """The things refused most often for one reason, worst first."""
        seen = [self.latest(target) for target, _ in self.targets()]
        seen.sort(key=lambda one: (-one["repeats"], -one["total"], one["target"]))
        return seen[:int(limit)] if limit else seen
