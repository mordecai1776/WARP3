# WARP2/projects/master/negatives.py
#
# ============================================================================
#  Pathway   : WARP2/projects/master/negatives.py
#  Used by   : projects/master/tests/test_negatives.py; later, the verifier's
#              training, the preference signal, and the correction examples.
#  Uses      : stdlib only (dataclasses, hashlib). NOTHING from warp2.
#  Description:
#    Every failed attempt kept, in a store of its own, never as training text —
#    admitting only the near misses, and serving them for exactly three things.
#  User intention (Andrew, 2026-08-31):
#    "these batches will have all of the positive and negative examples." Put
#    to him with what WARP's own harvest.py header records — 402 rows that were
#    82% failures, 20 of 402 bound to a verified artifact, a final harvest of
#    {"failed": 132, "passed": 1} while four skills were marked "ready" — and
#    he chose a separate store with three sanctioned uses.
# ============================================================================
"""The failures: kept, because they are evidence; apart, because they are not lessons.

Every production pipeline measured discards failures from the training text.
The closest published analogue to this machine produced 491 successful
trajectories against 5,557 unsuccessful — an 8% yield — trained on the 491, and
used the failures ONLY to train the verifier.

What makes this file more than a filter is the third use. A wrong attempt, why
it was wrong, and the fix is a POSITIVE example, and that shape measured +1.5
to +3.4 points where feeding the failure in as text did not.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib

# The three things a failure may be used for, and there is no fourth. Named
# constants rather than strings at call sites, so a fourth use has to be added
# here — where the reason each one is sanctioned is written down.
VERIFIER = "verifier"          # train the thing that judges. The best-evidenced use.
PREFERENCE = "preference"      # a binary pass-or-fail signal, unpaired.
CORRECTION = "correction"      # wrong + why + fix, trained as a POSITIVE.
USES = (VERIFIER, PREFERENCE, CORRECTION)

# How a failure failed, which decides whether it is worth keeping at all.
# A near miss RAN and failed an assertion; the rest did not get that far.
RAN_AND_FAILED = "ran_and_failed"
DID_NOT_PARSE = "did_not_parse"
DID_NOT_IMPORT = "did_not_import"
TIMED_OUT = "timed_out"

# The only kind admitted. Measured: near-miss negatives gained about two points
# average across seven benchmarks, while negatives dominated by obvious errors
# performed WORSE than none at all — and hurt small models most, which is what
# this machine has. The distinction is free from the execution trace.
KEPT = (RAN_AND_FAILED,)

# How alike a wrong answer and a right one may be before the pair is dropped
# from the preference signal. Naive preference training on near-identical pairs
# collapsed a small model's refusal rate from 80.5% to 54.8%; filtering the
# most-similar few percent prevented it and beat adding a regulariser.
TOO_ALIKE = 0.95


class NotALesson(ValueError):
    """Raised when a failure is offered as training text.

    Intention: the mistake this whole file exists to prevent, refused where it
    would be made. It is loud because the damage is quiet — a small model
    trained on negatively-framed text reproduces the thing it was warned about,
    and nothing in the loss curve says so.
    """


@dataclass(frozen=True)
class Failure:
    """One attempt that did not work, and how far it got."""

    specialty: str
    task: str
    body: str
    how: str
    complaint: str = ""

    @property
    def key(self) -> str:
        joined = f"{self.task}\x00{self.body}".encode("utf-8", "replace")
        return hashlib.sha256(joined).hexdigest()[:32]

    @property
    def near_miss(self) -> bool:
        return str(self.how) in KEPT


# Intention: the words of a body, for asking whether two attempts are nearly
# the same thing. Crude on purpose — it is a similarity gate, not a judgement,
# and the measured intervention it implements only needed "most similar few".
def _words(body: str) -> frozenset:
    return frozenset(word for word in str(body).lower().split() if len(word) > 2)


# Intention: how alike two attempts are, as a share of the smaller. Asked of
# the smaller so a long answer quoting a short one is recognised as close to it.
def likeness(left: str, right: str) -> float:
    first, second = _words(left), _words(right)
    if not first or not second:
        return 0.0
    return len(first & second) / float(min(len(first), len(second)))


@dataclass
class Negatives:
    """The failures, kept apart from anything that trains on text."""

    failures: dict = field(default_factory=dict)
    turned_away: list = field(default_factory=list)

    # Intention: keep it, if it got far enough to be worth keeping. A failure
    # that never parsed teaches the model to write things that do not parse;
    # one that ran and failed an assertion is a genuine near miss.
    def keep(self, failure: Failure) -> str:
        if not failure.near_miss:
            self.turned_away.append((failure.key, failure.how))
            return (f"{failure.how} is not a near miss; only work that ran and "
                    f"failed an assertion is worth keeping")
        self.failures[failure.key] = failure
        return ""

    def __len__(self) -> int:
        return len(self.failures)

    def of(self, specialty: str) -> list:
        return [one for one in self.failures.values()
                if str(one.specialty) == str(specialty)]

    # Intention: THE DOOR THAT DOES NOT OPEN. Whatever a caller means by it,
    # asking for these as training text is the thing that was measured to do
    # harm, so it refuses and says where the three real uses are.
    def as_training_text(self):
        raise NotALesson(
            f"{len(self.failures)} failure(s) may not be trained on as text; "
            f"use for_verifier(), for_preference() or for_correction()")

    # Intention: the best-evidenced use. The thing that judges the work learns
    # from what wrong work looks like, which is exactly where the closest
    # published system put its 5,557 failures.
    def for_verifier(self, specialty: str = "") -> list:
        rows = self.of(specialty) if specialty else list(self.failures.values())
        return [{"task": one.task, "body": one.body, "label": False,
                 "why": one.complaint or one.how} for one in rows]

    # Intention: a binary pass-or-fail signal, unpaired, which is the shape an
    # execution result already has — and pairs that look too alike are dropped,
    # because that is the configuration measured to collapse a small model.
    def for_preference(self, winners) -> dict:
        good = {str(one.task): str(one.body) for one in winners}
        pairs = []
        dropped = []
        for one in self.failures.values():
            right = good.get(str(one.task))
            if right is None:
                pairs.append({"task": one.task, "body": one.body, "desirable": False})
                continue
            if likeness(right, one.body) >= TOO_ALIKE:
                dropped.append(one.task)
                continue
            pairs.append({"task": one.task, "body": one.body, "desirable": False})
            pairs.append({"task": one.task, "body": right, "desirable": True})
        return {"pairs": pairs, "dropped_too_alike": tuple(sorted(set(dropped))),
                "why": (f"{len(pairs)} unpaired label(s); {len(set(dropped))} "
                        f"dropped for being too like the right answer")}

    # Intention: THE USE THAT MAKES A FAILURE A POSITIVE. Wrong attempt, why it
    # was wrong, then the fix — trained as an example of correcting, which
    # measured real gains where feeding the failure in as text did not. It
    # needs the complaint, so a failure with none is not a correction.
    def for_correction(self, fixes) -> list:
        fixed = {str(task): str(body) for task, body in dict(fixes).items()}
        out = []
        for one in self.failures.values():
            right = fixed.get(str(one.task))
            if right is None or not str(one.complaint).strip():
                continue
            out.append({
                "task": one.task, "specialty": one.specialty,
                "wrong": one.body, "why": one.complaint, "fix": right,
                "trains_as": "positive",
            })
        return out

    # Intention: the reading, with the yield stated. A yield this low is normal
    # and worth seeing — the closest published system ran at about 8% — and a
    # yield of nearly one would mean the checks had stopped checking.
    def standing(self, winners: int = 0) -> dict:
        total = len(self.failures) + max(0, int(winners))
        return {
            "kept": len(self.failures),
            "turned_away": len(self.turned_away),
            "winners": max(0, int(winners)),
            "yield": round(max(0, int(winners)) / total, 4) if total else 0.0,
            "why": (f"{len(self.failures)} near miss(es) kept, "
                    f"{len(self.turned_away)} turned away for not getting far enough"),
        }
