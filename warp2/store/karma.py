# WARP3/warp2/store/karma.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/store/karma.py
#  Used by   : warp2/run.py (`run karma`); warp2/store/webs.py names the web.
#  Uses      : warp2/train/mistakes.py (Mistakes — the one tally of refusals),
#              warp2/store/store.py (read only).
#  Description:
#    The Karma Web, read off the mistake tally. Every write the gate refused
#    is a pull back on the thing that tried it. It stays strained until the
#    thing is built or proven after its last refusal, and then it is balanced.
#  User intention (Andrew, 2026-09-15):
#    "it is not universal debt it is univeral connection and that means if you
#     pull something pulls on you...
#     we need to find a system that we can base off of math and make sure we
#     dont push slop or nonsense."
#    Andrew, 2026-09-18, chose to fold it into the tally. The first version
#    kept its own second record that nothing wrote to. The gate's refusal is
#    the pull back, and the tally already counts it, so this now only reads.
#    The old file is in archive/2026-09-18_karma_second_tally/.
# ============================================================================
from __future__ import annotations

from typing import Any

# Intention: what proves a thing is back in balance — it was built and judged,
# a test proved it, or its negative stamp was overturned on appeal.
RESTORED_BY = ("built_by", "verified_by", "overturned_by")


class KarmaTension:
    """One refused thing, how hard it is pulling, and how to appeal it.

    Intention: the tension is 1 - 0.5**repeats of its latest reason. Refused
    once for a reason is half; the same reason again and again comes close to
    one and never past it. It is the same saturating shape the training
    weights use for a mistake, so the two agree on how bad a thing is.
    """

    def __init__(self, source: str, counter_force: str, repeats: int,
                 total: int, balanced: bool, appeal_check: str = "") -> None:
        """Intention: every field comes off the tally; nothing is invented here."""
        self.source = str(source)
        self.counter_force = str(counter_force)
        self.repeats = int(repeats)
        self.total = int(total)
        self.balanced = bool(balanced)
        self.appeal_check = str(appeal_check)
        self.tension = 0.0 if self.balanced else 1.0 - 0.5 ** max(1, self.repeats)

    def as_dict(self) -> dict[str, Any]:
        """Intention: a plain form for the cockpit and the command line."""
        out = {"source": self.source, "counter_force": self.counter_force,
               "repeats": self.repeats, "total": self.total,
               "balanced": self.balanced, "tension": round(self.tension, 4)}
        if self.appeal_check:
            out["appeal_check"] = self.appeal_check
        return out


class KarmaWeb:
    """Every refused thing, strained or balanced, read from the one tally."""

    def __init__(self, store: Any = None, mistakes: Any = None) -> None:
        """Intention: hand in the loop's Mistakes when there is one, so both read one record."""
        from warp2.train.mistakes import Mistakes
        self.store = store
        self.mistakes = mistakes if mistakes is not None else Mistakes(store)

    def threads(self) -> list[KarmaTension]:
        """Every thing ever refused, worst first."""
        return [KarmaTension(row["target"], row["said"], row["repeats"], row["total"],
                             self.restored(row["target"]), row.get("appeal_check", ""))
                for row in self.mistakes.worst()]

    def restored(self, target: str) -> bool:
        """Whether this thing was built or proven after it was last refused.

        Intention: compared by the record's own sequence numbers, not by
        clocks. A proof from before the refusal does not balance it.
        """
        if self.store is None:
            return False
        refused = self.store.current(subject=str(target), attr="refusals")
        if not refused:
            return False
        last = max(int(row.get("seq") or 0) for row in refused)
        return any(int(row.get("seq") or 0) > last
                   for attr in RESTORED_BY
                   for row in self.store.current(subject=str(target), attr=attr))

    def active_tensions(self) -> list[KarmaTension]:
        """Intention: the ones still pulling."""
        return [t for t in self.threads() if not t.balanced]

    def balanced_tensions(self) -> list[KarmaTension]:
        """Intention: the ones put right after being refused."""
        return [t for t in self.threads() if t.balanced]

    def net_strain(self) -> float:
        """Intention: the sum of what is still pulling. Nought is at rest."""
        return float(sum(t.tension for t in self.active_tensions()))

    def equilibrium_ratio(self) -> float:
        """Intention: balanced over all. Nothing ever refused is at rest, so one."""
        every = self.threads()
        if not every:
            return 1.0
        return sum(1 for t in every if t.balanced) / len(every)
