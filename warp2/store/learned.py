# WARP2/warp2/store/learned.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/store/learned.py
#  Used by   : warp2/models/fleet.py (what a model has learned decides what it
#              is given), warp2/run.py (`learned`), and later the training row.
#  Uses      : warp2/store/store.py, warp2/util.py, warp2/settings.py.
#  Description:
#    How much each model has learned each tag — one number, moved by testing,
#    faded by time, and one definition of when that counts as mastered.
#  User intention (Andrew, 2026-07-12):
#    "Each tag should have a learned tag for each model to note how much that
#    model has learned that tag ... and be able to test them after training as
#    well."
#    WARP built this and it wrote NOTHING: zero learned companions across 681 MB
#    of graph, and its 293 recorded tests were all against a single tag that is
#    not in the graph at all. It also carried two different answers to "has this
#    been mastered" — 800/5 in the measure, 900/3 in the policy — and which one
#    you got depended on which door you came in. So: one definition, in one
#    place, written where it can be read.
# ============================================================================
from __future__ import annotations

from datetime import datetime, timezone

from warp2.settings import fraction, number
from warp2.util import now_iso

# The scale, the same 1..1000 everything else uses. A model starts at 0 on a
# tag rather than at neutral: not knowing a thing is a fact, and pretending
# otherwise is what makes a curriculum start in the wrong place.
CEILING = number("WARP2_LEARNED_CEILING", 1000, minimum=2)

# How much one test moves the score. Half: recent evidence matters most, and a
# long history cannot make a model unteachable.
ALPHA = fraction("WARP2_LEARNED_ALPHA", 0.5, minimum=0.01)

# What counts as passing one test.
PASS_MARK = number("WARP2_LEARNED_PASS_MARK", 700, minimum=1)

# Mastery, in Andrew's numbers and in ONE place. WARP had these in two.
MASTERY_SCORE = number("WARP2_MASTERY_SCORE", 900, minimum=1)
MASTERY_STREAK = number("WARP2_MASTERY_STREAK", 3, minimum=1)

# And the decay WARP declared and never applied. A tenth of the remaining
# score per day since the last test, so a thing untested for a fortnight reads
# as something the model probably no longer knows — which is the only way
# "still knows it" can mean anything months later.
DECAY_PER_DAY = fraction("WARP2_LEARNED_DECAY", 0.1, minimum=0.0)

# Below this, a decayed score is treated as stale rather than as a reading. A
# score that has faded to nothing is not evidence the model has forgotten; it
# is evidence nobody has checked, and those are different things.
STALE_BELOW = number("WARP2_LEARNED_STALE_BELOW", 100, minimum=0)


class Learned:
    """What each model has learned each tag, and whether that is mastery."""

    def __init__(self, store) -> None:
        """Intention: facts in the store, keyed by (subject, attr) and
        superseded — so a new reading always lands. WARP's went into a companion
        tag that a name collision could drop, and every one of them was."""
        self.store = store

    # -- moving the number ---------------------------------------------------

    def tested(self, model: str, tag: str, score: int, passed: bool | None = None,
               trials: int = 1) -> dict:
        """Fold one test result into what this model knows about this tag.

        Intention: a running average, never a flag, and the streak kept beside
        it rather than standing in for it. `trials` is how many items the score
        rests on, recorded because WARP's "continuous 0..1000" measure took five
        distinct values in five weeks — the mean of a three-item rubric — and
        nothing said so.
        """
        subject = self._subject(model, tag)
        before = self.knows(model, tag)
        raw = max(0, min(int(CEILING), int(score)))
        after = int(round(float(ALPHA) * raw + (1.0 - float(ALPHA)) * before))
        worked = (raw >= int(PASS_MARK)) if passed is None else bool(passed)
        streak = (self.streak(model, tag) + 1) if worked else 0

        self.store.assert_fact(subject, "has", attr="kind", value="learned")
        self.store.assert_fact(subject, "has", attr="model", value=str(model))
        self.store.assert_fact(subject, "has", attr="tag", value=str(tag))
        self.store.assert_fact(subject, "has", attr="score", value=str(after))
        self.store.assert_fact(subject, "has", attr="streak", value=str(streak))
        self.store.assert_fact(subject, "has", attr="tests",
                               value=str(self._int(subject, "tests") + 1))
        self.store.assert_fact(subject, "has", attr="trials",
                               value=str(self._int(subject, "trials") + max(1, int(trials))))
        self.store.assert_fact(subject, "has", attr="tested_at", value=now_iso())
        self.store.assert_fact(subject, "derives", str(tag))
        return {"model": model, "tag": tag, "was": before, "score": after,
                "streak": streak, "passed": worked,
                "mastered": self.mastered(model, tag)}

    # -- reading it ----------------------------------------------------------

    def knows(self, model: str, tag: str, at: str = "") -> int:
        """What this model knows about this tag right now, decay included.

        Intention: THE DECAY IS APPLIED, not merely declared. WARP's
        `DECAY_RATE = 0.1` was never read by anything, which made every learned
        score a claim about the day it was tested wearing today's date. Here the
        number a caller gets is already faded by how long ago that was.
        """
        subject = self._subject(model, tag)
        recorded = self._int(subject, "score")
        if recorded <= 0:
            return 0
        days = self._days_since(subject, at)
        if days <= 0 or float(DECAY_PER_DAY) <= 0:
            return recorded
        faded = recorded * ((1.0 - float(DECAY_PER_DAY)) ** days)
        return max(0, int(round(faded)))

    def measured(self, model: str, tag: str) -> int:
        """What the last test actually said, before any fading.

        Intention: the two numbers are kept apart on purpose. One is what was
        measured; the other is what it is still worth. Collapsing them is how a
        score becomes unarguable — nobody can tell a low reading caused by a bad
        test from a low reading caused by an old one.
        """
        return self._int(self._subject(model, tag), "score")

    def streak(self, model: str, tag: str) -> int:
        """Intention: the current streak of a model on a tag, as stored (0 if none)."""
        return self._int(self._subject(model, tag), "streak")

    def stale(self, model: str, tag: str) -> bool:
        """Faded far enough that it is a question rather than an answer.

        Intention: not knowing and not having checked are different, and a
        curriculum that confuses them re-teaches what a model still knows.
        """
        return (self.measured(model, tag) > 0
                and self.knows(model, tag) < int(STALE_BELOW))

    def mastered(self, model: str, tag: str) -> bool:
        """THE ONE DEFINITION. Level and consistency, both, and only here.

        Intention: WARP answered this in two places with two answers — 800 with
        a streak of 5 in the measure, 900 with a streak of 3 in the policy — and
        which one applied depended on which door a caller came in. Two systems
        that will disagree and never find out is worse than either number.
        """
        return (self.knows(model, tag) >= int(MASTERY_SCORE)
                and self.streak(model, tag) >= int(MASTERY_STREAK))

    def gap(self, model: str, tag: str) -> dict:
        """How far off mastery this is, in the two ways it can be short."""
        return {"score": max(0, int(MASTERY_SCORE) - self.knows(model, tag)),
                "streak": max(0, int(MASTERY_STREAK) - self.streak(model, tag))}

    def report(self, model: str = "") -> dict:
        """Who knows what, and how much of the network has been looked at.

        Intention: THE LINE THAT WOULD HAVE CAUGHT WARP. Its measure ran 293
        times against exactly one tag and read as a working per-tag measure.
        `tags` says how many distinct tags have ever been tested, so one is
        visible as one.
        """
        rows = []
        for fact in self.store.current(attr="kind", value="learned"):  # BUILD_LOG 932: narrow
            subject = fact["subject"]
            who = self._text(subject, "model")
            if model and who != model:
                continue
            tag = self._text(subject, "tag")
            rows.append({"model": who, "tag": tag,
                         "score": self.knows(who, tag),
                         "measured": self.measured(who, tag),
                         "streak": self.streak(who, tag),
                         "tests": self._int(subject, "tests"),
                         "trials": self._int(subject, "trials"),
                         "stale": self.stale(who, tag),
                         "mastered": self.mastered(who, tag)})
        rows.sort(key=lambda one: (-one["score"], one["model"], one["tag"]))
        return {"rows": rows,
                "models": len({one["model"] for one in rows}),
                "tags": len({one["tag"] for one in rows}),
                "mastered": sum(1 for one in rows if one["mastered"]),
                "stale": sum(1 for one in rows if one["stale"]),
                "says": (f"{len(rows)} readings over {len({one['tag'] for one in rows})} "
                         f"tags and {len({one['model'] for one in rows})} models"
                         if rows else "nothing has been tested yet")}

    # -- the small parts -----------------------------------------------------

    # Intention: one address per model per tag, so the pair is the key and a
    # second model's record can never overwrite the first's.
    @staticmethod
    def _subject(model: str, tag: str) -> str:
        return f"learned:{model}:{tag}"

    # Intention: whole days, floored, so a score does not creep downward inside
    # the hour it was written. A measure that changes while nothing happens is
    # a measure nobody can reason about.
    def _days_since(self, subject: str, at: str = "") -> int:
        when = self._text(subject, "tested_at")
        if not when:
            return 0
        try:
            then = datetime.fromisoformat(when)
            now = datetime.fromisoformat(at) if at else datetime.now(timezone.utc)
        except ValueError:
            return 0
        if then.tzinfo is None:
            then = then.replace(tzinfo=timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        return max(0, int((now - then).total_seconds() // 86400))

    def _text(self, subject: str, attr: str) -> str:
        """Intention: the latest value of one attribute of a subject as text, or empty if there is none."""
        found = self.store.current(subject=subject, attr=attr)
        return str(found[-1]["value"]) if found else ""

    def _int(self, subject: str, attr: str) -> int:
        """Intention: the latest value of one attribute of a subject as a whole number, or 0 if missing or not a
        number.
        """
        raw = self._text(subject, attr)
        try:
            return int(raw)
        except ValueError:
            return 0
