# WARP3/warp2/record/deadline.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/deadline.py
#  Used by   : warp2/record/supervisor.py (how long a body may run before it is
#              late, and when it is cancelled), warp2/record/pathway.py.
#  Uses      : warp2/util.py (atomic_write_bytes, ensure_dir), warp2/record/locks.py
#              (one writer at a time across processes); stdlib json, os.
#  Description:
#    How long a thing usually takes, learned from watching it. WHAT IT IS FOR
#    CHANGED on 2026-09-11: it no longer decides when anything is cancelled —
#    that is the heartbeat's job, and the master deadline's. What it costs is
#    still measured, because two other things need it: whether a body is
#    expensive enough to be worth isolating, and how often a repeating step has
#    earned its turn.
#  User intention (Andrew):
#    Adaptive: "instead of hard limits there should be a design that makes the
#    need for the limit not exist" — so the boundary is DERIVED from what this
#    verb has actually cost, not chosen by whoever wrote the call.
#    Smooth: the history is a moving average and a moving spread, not a counter
#    of strikes.
#    Measured from WARP: 9,312 stalls were recorded against a single fixed
#    120-second notice, and not one of them could be acted on, because a notice
#    is not a control.
#
#    2026-09-11, Andrew: "we should take away the deadlines and have it more
#    reactive and adjust what fires by how much time it takes and have a master
#    deadline way after that." Deriving the boundary from measurement was still
#    a PREDICTION, and a prediction has to be set for the worst case and then it
#    cuts off the honest one — measured twice in one run, training killed at
#    602 s with a complete dataset. So the prediction is gone and the
#    measurement stays: `cost` and `budget` answer "what does this usually
#    take", which is a fact, and nothing here answers "how long may this run",
#    which was a guess.
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.settings import number as _setting
from warp2.util import atomic_write_bytes, ensure_dir

# How many spreads above the usual cost is still an ordinary run of this verb.
# Used to say what a verb typically costs at its dearest, never to cancel it.
SPREAD_MULTIPLE = _setting("WARP3_DEADLINE_SPREAD_MULTIPLE", 4, minimum=1)

# What a verb nobody has measured yet is given, in seconds. Generous on purpose:
# the first run of a model generation legitimately takes minutes, and a deadline
# that fires on the first observation teaches nothing except to widen it.
UNMEASURED_SECONDS = _setting("WARP3_DEADLINE_UNMEASURED_SECONDS", 900, minimum=1)

# The floor, so a verb that has only ever been fast is not cancelled for one
# slow day; and the ceiling, the single hard limit, because Andrew must be able
# to say "nothing runs longer than this" and have it be true.
FLOOR_SECONDS = _setting("WARP3_DEADLINE_FLOOR_SECONDS", 30, minimum=1)
CEILING_SECONDS = _setting("WARP3_DEADLINE_CEILING_SECONDS", 4 * 3600, minimum=1)


# How much one new run moves the recent cost (`Deadlines.recent`): a half, so three turns of a changed step carry
# seven eighths of the change.
RECENT_WEIGHT = 0.5


class Deadlines:
    """What each verb has cost, and therefore when it is late.

    Intention: one owner of the timing history. It is written where all other
    durable state is written, and it is small — a mean and a spread per verb,
    not a list of every duration ever seen, because the second one grows without
    end and answers no question the first does not.
    """

    def __init__(self, path: Path) -> None:
        """Intention: load the saved timing history from its file, making the folder if needed."""
        self.path = Path(path)
        ensure_dir(self.path.parent)
        self._history = self._load()
        self._touched: set = set()

    def _load(self) -> dict:
        """Intention: read the saved timing history; a missing or broken file starts empty."""
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    # Intention (2026-10-09, check G1): ONE FILE, MANY WRITERS. The runner and
    # the web lane each loaded this once and wrote their whole copy back, so
    # one wiped out the other's measurements. A save now re-reads the file
    # under a lock every process shares, puts in only the verbs THIS process
    # measured since its last save, and writes the result — and picks up what
    # the others measured.
    def save(self) -> None:
        from warp2.record.locks import Lock
        try:
            with Lock(self.path, seconds=60):
                merged = self._load()
                for verb in self._touched:
                    merged[verb] = self._history[verb]
                atomic_write_bytes(
                    self.path, json.dumps(merged, sort_keys=True, indent=1).encode("utf-8")
                )
                self._history, self._touched = merged, set()
        except OSError:
            pass

    # Intention: fold one observation into the history. The averaging weight
    # eases from "trust this new number" to "trust the accumulated picture" as
    # observations arrive — a gradient, not a switch at some n. `spread` is the
    # mean absolute deviation, which is the honest width of a distribution
    # nobody has any reason to assume is normal.
    def observe(self, verb: str, seconds: float) -> dict:
        row = self._history.get(verb) or {"n": 0, "mean": 0.0, "spread": 0.0, "max": 0.0}
        row["n"] = int(row["n"]) + 1
        alpha = max(2.0 / (row["n"] + 1.0), 0.05)
        deviation = abs(seconds - row["mean"])
        row["mean"] = (1 - alpha) * row["mean"] + alpha * float(seconds)
        row["spread"] = (1 - alpha) * row["spread"] + alpha * deviation
        row["max"] = max(float(row["max"]), float(seconds))
        # Intention (BUILD_LOG 2501; Muse-2873): WHAT IT COSTS NOW, beside what it has cost on the whole. The mean's
        # weight floors at a twentieth, so a step whose turn was cut from an hour to eight minutes (practice_centering,
        # BUILD_LOG 2490s) still read 2,098 s after it had run 454 and 539, and was spaced 11.7 h apart for it. The
        # recent cost weighs each new run by a half, so it follows a step that changed within a few turns. A row
        # saved before it existed starts it from its mean.
        recent = float(row.get("recent", row["mean"] if row["n"] > 1 else seconds))
        row["recent"] = RECENT_WEIGHT * float(seconds) + (1.0 - RECENT_WEIGHT) * recent
        self._history[verb] = row
        self._touched.add(verb)
        return row

    # Intention: what this verb TYPICALLY costs — the plain measured middle,
    # with no floor and no allowance for spread. Kept separate from `budget`
    # because two different questions were being answered by one number: "how
    # long before I worry" (which must be floored, or a fast verb sits on a hair
    # trigger) and "is this expensive enough to be worth watching from another
    # process" (which must NOT be floored, or every cheap verb looks dear).
    def cost(self, verb: str) -> dict:
        row = self._history.get(verb)
        if not row or int(row.get("n", 0)) < 3:
            return {"seconds": float(UNMEASURED_SECONDS), "basis": "unmeasured",
                    "n": int((row or {}).get("n", 0))}
        return {"seconds": float(row["mean"]), "basis": "measured", "n": int(row["n"])}

    def recent(self, verb: str) -> dict:
        """What this verb costs NOW: the recent cost, once it has been seen three times and has one.

        Intention (BUILD_LOG 2501): how often a repeating step earns its turn is a question about what its turn
        costs today, not what it cost a month ago (warp2/work/cadence.py `wait`). `cost` is left as it was: whether
        a body is dear enough to watch from another process is answered by the whole history. A row with no recent
        cost yet (saved before this) answers with `cost`.
        """
        row = self._history.get(verb)
        if not row or int(row.get("n", 0)) < 3 or row.get("recent") is None:
            return self.cost(verb)
        return {"seconds": float(row["recent"]), "basis": "measured", "n": int(row["n"]), "of": "recent"}

    # Intention: the derived boundary. Usual cost plus room for the spread this
    # verb actually shows; floored so a fast verb is not on a hair trigger,
    # ceilinged by the one limit the user sets. `basis` is returned because a
    # deadline derived from two observations should not be presented with the
    # same authority as one derived from two hundred.
    def budget(self, verb: str) -> dict:
        row = self._history.get(verb)
        if not row or int(row.get("n", 0)) < 3:
            return {
                "seconds": min(float(UNMEASURED_SECONDS), float(CEILING_SECONDS)),
                "basis": "unmeasured",
                "n": int((row or {}).get("n", 0)),
            }
        derived = float(row["mean"]) + SPREAD_MULTIPLE * float(row["spread"])
        seconds = max(float(FLOOR_SECONDS), min(derived, float(CEILING_SECONDS)))
        return {"seconds": seconds, "basis": "measured", "n": int(row["n"])}

    # GONE, 2026-09-11: `stages()` returned `late_at` and `cancel_at` and the
    # supervisor killed bodies by them — a prediction from a verb's measured
    # mean, used as grounds to end work that was still doing it. Andrew: "take
    # away the deadlines and have it more reactive." A body is now ended when
    # it STOPS BEATING (warp2/record/heartbeat.py) or when it passes the master
    # deadline (warp2/record/supervisor.py), and neither of those is a guess
    # about how long this verb ought to take.
    #
    # Kept as a note and not as a function that refuses, because this tree's
    # own rule is wire it, delete it, or declare it a door — and a stub that
    # only raises is none of the three. `warp2/tests/test_the_tree_keeps_its
    # _discipline.py` said so on the first run after it was written.
