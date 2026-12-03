# WARP3/warp2/record/activity.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/activity.py
#  Used by   : warp2/run.py (`did`), warp2/observer.py, and later anything that
#              wants to ask the record a question.
#  Uses      : warp2/record/journal.py (read only), warp2/util.py,
#              warp2/settings.py; stdlib sqlite3.
#  Description:
#    The lanes made queryable. A projection over the append-only record —
#    rebuildable from nothing, thrown away rather than repaired, and never a
#    second record.
#  User intention (Andrew, 2026-08-09):
#    "WARP must constantly add what it has done to a KG log that models can
#    use."
#    WARP's version is the best-evidenced thing in the old tree: 52,412 events
#    over 259 MB of journal in 89 MB, 41 days, zero errors — and what it made
#    visible was that `source_work` stalled 79.2% of the time and
#    `execute_work` 89.3%, with a stack naming the exact function. The tree
#    then ran for five more weeks. So the projection is worth building for
#    what it SHOWS, and showing it is the part that has to be built too.
# ============================================================================
from __future__ import annotations

import sqlite3
from pathlib import Path

from warp2.settings import fraction, number
from warp2.util import now_iso

# The three outcomes that are not the same thing. WARP got this right and it is
# the only reason its 9,312 stalls were ever visible: a stall is NOT an error
# and NOT a success — "not finished, not failed".
OK = "ok"
STALLED = "stalled"
FAILED = "failed"

# A verb whose stall rate is this far above the tree's own average is out of
# line and is named. WARP's overall rate was 17.8% and hid two verbs at 79.2%
# and 89.3% — an average that hides its own worst case is a number that
# prevented the finding rather than producing it.
OUT_OF_LINE = fraction("WARP3_ACTIVITY_OUT_OF_LINE", 2.0, minimum=1.0)

# How much of one score may sit at the ceiling before the score is called a
# formality rather than a judgement. WARP had 80.4% of 45,533 events at exactly
# 1000 — including the stall quoted above, which scored full marks.
MOSTLY_CEILING = fraction("WARP3_ACTIVITY_MOSTLY_CEILING", 0.6, minimum=0.01)
CEILING = number("WARP3_ACTIVITY_CEILING", 1000, minimum=1)

# How few distinct values a score may take before it is not a measurement.
FEW_VALUES = number("WARP3_ACTIVITY_FEW_VALUES", 5, minimum=2)

SCHEMA = """
CREATE TABLE IF NOT EXISTS event (
  hash TEXT PRIMARY KEY, lane TEXT NOT NULL, seq INTEGER NOT NULL,
  ts TEXT NOT NULL, verb TEXT NOT NULL, target TEXT NOT NULL,
  outcome TEXT NOT NULL, score INTEGER, basis TEXT, seconds REAL, said TEXT);
CREATE INDEX IF NOT EXISTS event_by_verb ON event(verb);
CREATE INDEX IF NOT EXISTS event_by_outcome ON event(outcome);
CREATE INDEX IF NOT EXISTS event_by_ts ON event(ts);
CREATE TABLE IF NOT EXISTS lane_read (
  lane TEXT PRIMARY KEY, through INTEGER NOT NULL, at TEXT NOT NULL);
"""


class Activity:
    """The record, queryable — and only ever a projection of it."""

    def __init__(self, state: Path) -> None:
        """Intention: it lives beside the record, never inside it, so deleting
        it is always safe. A projection that cannot be deleted has become a
        record, and then there are two."""
        self.path = Path(state) / "activity" / "events.sqlite3"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.view = sqlite3.connect(str(self.path))
        self.view.row_factory = sqlite3.Row
        self.view.execute("PRAGMA journal_mode=WAL")
        self.view.executescript(SCHEMA)
        self.view.commit()

    # -- filling it ----------------------------------------------------------

    def take_in(self, lane, name: str = "") -> dict:
        """Read whatever is new in one lane, from where we left off.

        Intention: A CURSOR PER LANE, so a crash resumes rather than re-reads,
        and the same entry seen twice is stored once — its own hash is the key,
        so idempotence is a property of the data rather than a promise by this
        method. WARP kept 251 cursors over 259 MB and never double-counted.
        """
        lane_name = name or Path(getattr(lane, "path", name)).stem
        through = self.through(lane_name)
        added = 0
        for entry in lane.entries():
            if int(entry.get("seq", -1)) <= through:
                continue
            self._put(lane_name, entry)
            through = int(entry.get("seq", -1))
            added += 1
        self.view.execute(
            "INSERT INTO lane_read(lane, through, at) VALUES(?,?,?) "
            "ON CONFLICT(lane) DO UPDATE SET through=excluded.through, at=excluded.at",
            (lane_name, through, now_iso()))
        self.view.commit()
        return {"lane": lane_name, "added": added, "through": through}

    def through(self, lane: str) -> int:
        """Intention: the last entry number already read from this lane into the view, or -1 if none yet."""
        row = self.view.execute(
            "SELECT through FROM lane_read WHERE lane = ?", (lane,)).fetchone()
        return int(row["through"]) if row else -1

    def forget(self) -> None:
        """Throw the whole projection away.

        Intention: THIS IS THE TEST OF WHETHER IT IS A PROJECTION. If losing it
        loses anything, it was a second record. It is rebuilt by reading the
        lanes again, which is the only place anything actually lives.
        """
        self.view.executescript(
            "DROP TABLE IF EXISTS event; DROP TABLE IF EXISTS lane_read;")
        self.view.executescript(SCHEMA)
        self.view.commit()

    # -- asking it questions -------------------------------------------------

    def count(self, **where) -> int:
        """Intention: how many events match the given column values."""
        sql, params = self._where(where)
        return int(self.view.execute(
            f"SELECT count(*) AS n FROM event{sql}", params).fetchone()["n"])

    def recent(self, limit: int = 20, **where) -> list:
        """Intention: the newest events that match the given column values, newest first."""
        sql, params = self._where(where)
        return [dict(row) for row in self.view.execute(
            f"SELECT * FROM event{sql} ORDER BY ts DESC LIMIT ?",
            params + (int(limit),))]

    def by_verb(self) -> list:
        """Every verb with its counts, and its stall rate.

        Intention: the shape the finding actually lives in. A total tells you
        17.8%; this tells you which two verbs it is.
        """
        rows = []
        for row in self.view.execute(
                "SELECT verb, count(*) AS total, "
                "sum(outcome = ?) AS stalled, sum(outcome = ?) AS failed "
                "FROM event GROUP BY verb ORDER BY total DESC", (STALLED, FAILED)):
            total = int(row["total"]) or 1
            rows.append({"verb": row["verb"], "total": int(row["total"]),
                         "stalled": int(row["stalled"] or 0),
                         "failed": int(row["failed"] or 0),
                         "stall_rate": round(int(row["stalled"] or 0) / total, 4)})
        return rows

    def stalling(self) -> list:
        """The verbs whose stall rate is out of line with the tree's own.

        Intention: WARP's 17.8% average hid `source_work` at 79.2% and
        `execute_work` at 89.3%. AN AVERAGE THAT HIDES ITS OWN WORST CASE IS A
        NUMBER THAT PREVENTED THE FINDING. This names them.
        """
        total = self.count()
        if not total:
            return []
        overall = self.count(outcome=STALLED) / total
        line = max(overall * float(OUT_OF_LINE), 0.25)
        return [row for row in self.by_verb()
                if row["total"] >= 4 and row["stall_rate"] >= line]

    def scores(self) -> dict:
        """Whether the score field is carrying any information at all.

        Intention: WARP recorded 45,533 scores taking 12 distinct values, with
        80.4% of them exactly 1000 — and the stall that named a hung function
        carried a score of 1000 too. A number that is nearly always the same is
        not a measurement, and nothing in WARP ever said so.
        """
        row = self.view.execute(
            "SELECT count(score) AS scored, count(DISTINCT score) AS distinct_values, "
            "sum(score >= ?) AS at_ceiling, avg(score) AS mean, "
            "sum(basis NOT IN ('', 'unmeasured')) AS measured "
            "FROM event WHERE score IS NOT NULL", (int(CEILING),)).fetchone()
        scored = int(row["scored"] or 0)
        if not scored:
            return {"scored": 0, "measured": 0, "share_measured": 0.0,
                    "says": "nothing has been scored yet", "a_formality": False}
        at_ceiling = int(row["at_ceiling"] or 0)
        share = at_ceiling / scored
        distinct = int(row["distinct_values"] or 0)
        measured = int(row["measured"] or 0)
        # Intention: A SCORE THAT SAYS WHERE IT CAME FROM IS NOT A FORMALITY,
        # however few values it takes. Row 7.25's answer is not to make the
        # number wiggle — it is to derive it from evidence where evidence
        # exists and to LABEL the rest unmeasured, so an unmeasured score is
        # visible as unmeasured rather than indistinguishable from a real one.
        # A tree at the start of its life legitimately has few measurements;
        # what it must not have is few measurements that look like many.
        formality = ((share >= float(MOSTLY_CEILING) or distinct < int(FEW_VALUES))
                     and measured * 2 < scored)
        return {
            "scored": scored, "distinct_values": distinct,
            "at_ceiling": at_ceiling, "share_at_ceiling": round(share, 4),
            "mean": round(float(row["mean"] or 0), 1),
            "measured": measured, "share_measured": round(measured / scored, 4),
            "a_formality": formality,
            "says": (f"{scored} scored, {distinct} distinct values, "
                     f"{share:.1%} at the ceiling, "
                     f"{measured / scored:.1%} from a measurement"
                     + (" — THIS SCORE IS A FORMALITY, NOT A JUDGEMENT"
                        if formality else "")),
        }

    def report(self) -> dict:
        """What the tree has done, and what about it is out of line.

        Intention: the projection reports and does nothing else. What to do
        about a stall is the queue's business — a projection that also
        intervenes is a second unaccountable writer.
        """
        total = self.count()
        outcomes = {row["outcome"]: int(row["n"]) for row in self.view.execute(
            "SELECT outcome, count(*) AS n FROM event GROUP BY outcome")}
        bad = self.stalling()
        return {
            "events": total, "outcomes": outcomes,
            "stalled": outcomes.get(STALLED, 0),
            "stall_rate": round(outcomes.get(STALLED, 0) / total, 4) if total else 0.0,
            "out_of_line": bad, "scores": self.scores(),
            "lanes": [dict(row) for row in
                      self.view.execute("SELECT * FROM lane_read ORDER BY lane")],
            "says": (f"{total} things done, {outcomes.get(STALLED, 0)} stalled"
                     + (f"; {len(bad)} verb(s) far worse than the rest" if bad else "")
                     if total else "nothing has been recorded yet"),
        }

    def close(self) -> None:
        """Intention: close the view's database connection."""
        self.view.close()

    # -- the small parts -----------------------------------------------------

    # Intention: THE ENTRY'S OWN HASH IS THE KEY. Projecting the same entry
    # twice writes the same row, so a re-read after a crash cannot double-count
    # and no de-duplication has to be remembered anywhere.
    def _put(self, lane: str, entry: dict) -> None:
        self.view.execute(
            "INSERT OR REPLACE INTO event"
            "(hash, lane, seq, ts, verb, target, outcome, score, basis, seconds, said)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (str(entry.get("hash") or ""), lane, int(entry.get("seq", -1)),
             str(entry.get("ts") or ""), str(entry.get("verb") or entry.get("fact") or ""),
             str(entry.get("target") or ""), _outcome(entry),
             _number(entry.get("score")), str(entry.get("basis") or ""), _seconds(entry),
             str(entry.get("error") or entry.get("note")
                 or entry.get("ended_because") or "")[:500]))

    @staticmethod
    def _where(where: dict) -> tuple:
        """Intention: turn column=value filters into a WHERE clause and its parameters; None means no filter."""
        parts, params = [], []
        for column, value in where.items():
            if value is None:
                continue
            parts.append(f"{column} = ?")
            params.append(value)
        return (" WHERE " + " AND ".join(parts) if parts else ""), tuple(params)


# Intention: A STALL IS NOT A FAILURE AND NOT A SUCCESS. WARP's record said
# "not finished, not failed" in those words, and keeping the third outcome is
# the only reason its 79% was ever visible rather than averaged into "ok".
def _outcome(entry: dict) -> str:
    said = str(entry.get("outcome") or "").lower()
    if said in (STALLED, "timed_out", "halted"):
        return STALLED
    if said in ("ok", "sealed", "recorded", "passed"):
        return OK
    if said:
        return FAILED
    # An entry with no outcome is a thing that happened, not a thing that
    # succeeded. Calling it ok would be the projection inventing a verdict.
    return OK if not entry.get("error") else FAILED


# Intention: a score that will not parse is ABSENT, not zero. Zero is a
# judgement; absent is the truth about a field nobody filled in, and the two
# must not be averaged together.
def _number(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# Intention: the same rule for how long it took. An entry with no timing did
# not take no time.
def _seconds(entry: dict) -> float | None:
    try:
        return float(entry.get("seconds"))
    except (TypeError, ValueError):
        return None
