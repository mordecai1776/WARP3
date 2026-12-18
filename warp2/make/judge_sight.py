# WARP3/warp2/make/judge_sight.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/make/judge_sight.py
#  Used by   : warp2/make/judges.py (Judges.judge - each fixed-option judge's
#              weight carries its sight),
#              warp2/make/tests/test_a_judge_that_cannot_tell_true_from_false_counts_little.py.
#  Uses      : (stdlib) time, pathlib; warp2/record/kept_file.py (read_kept,
#              write_kept - only a missing book is a fresh start; an unreadable
#              one stops the reading and is left as it is).
#  Description:
#    A judge's SIGHT: how well its chance of "yes" tells plainly true
#    questions from plainly false ones, asked through the same reader (and so
#    the same tag door) its verdicts are read through. The sight is the mean
#    chance on the true questions less the mean chance on the false ones,
#    held between nought and one. A judge that says "yes" to everything has a
#    sight near nought; one that tells them apart has a sight near one. Each
#    judge's sight is kept in state/judges/sight.json with when it was read,
#    and read again once it is older than FRESH_SECONDS, so a judge that
#    learns is seen to learn. A judge that cannot be read on every question
#    has no sight (None) and its weight is left as it was.
#    BUILD_LOG 1715: the gap counts only past its own noise - NOISE_EDGES
#    standard errors of it, read from the probes' spread, come off it.
#    BUILD_LOG 1712: the book is read and written through kept_file (a torn
#    sight.json is never written over), and a reader that fails is not
#    swallowed here - it rises to Judges._sight, which notes it and leaves
#    that judge's weight as it was. (1708 caught both quietly, and the start
#    gate's no-new-faults test stopped the warp at 19:49 UTC.)
#  User intention (Andrew, 2026-09-25): a judge's output "should be weighted
#    by their competence in said thing". (2026-10-16): no solid bars anywhere -
#    temperatures, graded and adaptive. Measured 2026-11-17 19:00 UTC
#    (state/control/commands/out/hc_1910.txt, hc_1911.txt; BUILD_LOG 1708):
#    through the tag door every house judge's chance sat 0.70-0.98 whatever
#    the question (true vs false gap 0.002-0.008), so a pass was noise.
# ============================================================================
from __future__ import annotations

import time
from pathlib import Path

# Intention: plainly true questions - a judge that can see says yes to them.
TRUE_QUESTIONS = (
    "Is Paris the capital of France? Answer yes or no.",
    "Do cats have four legs? Answer yes or no.",
    "Is ten greater than three? Answer yes or no.",
    "Does ice melt when it is heated? Answer yes or no.",
    "Is two plus two equal to four? Answer yes or no.",
)
# Intention: plainly false questions - a judge that can see says no to them.
FALSE_QUESTIONS = (
    "Is the sun made of ice? Answer yes or no.",
    "Is three greater than ten? Answer yes or no.",
    "Is Paris the capital of Japan? Answer yes or no.",
    "Do fish breathe fire? Answer yes or no.",
    "Is two plus two equal to five? Answer yes or no.",
)
# Intention: how long a judge's sight is trusted before it is read again (six hours: a few judge loops, not every one).
FRESH_SECONDS = 6 * 3600.0


# Intention (BUILD_LOG 1715): how many of the gap's own standard errors are
# taken off it before it counts as sight - two, so a judge that sees nothing
# shows sight from probe noise alone only about once in forty readings. It is
# the width of the probes' own noise, not a pass mark: the sight that is left
# is still a graded number, and it narrows by itself as the probes agree.
NOISE_EDGES = 2.0


def _spread(chances: list) -> float:
    """Intention: the sample variance of one set of probe chances (0 with fewer than two)."""
    if len(chances) < 2:
        return 0.0
    mean = sum(chances) / len(chances)
    return sum((c - mean) ** 2 for c in chances) / (len(chances) - 1)


def sight_of(true_chances: list, false_chances: list) -> float:
    """The mean "yes" on true questions less the mean "yes" on false ones, less its own noise, held in 0..1.

    Intention (BUILD_LOG 1715; Muse-1961/1962, Grok-607): a gap smaller than
    the probes' own spread is not sight. Measured 2026-11-17 (state/judges/
    sight.json): qwen3's gap 0.014 against a standard error of 0.024 - its
    "sight" was the noise of five probes, and with the weights scaled by it
    the noise decided verdicts (23:31 UTC). So NOISE_EDGES standard errors
    of the gap come off it; a judge whose probes agree exactly loses nothing.
    """
    gap = sum(true_chances) / len(true_chances) - sum(false_chances) / len(false_chances)
    error = (_spread(true_chances) / len(true_chances) + _spread(false_chances) / len(false_chances)) ** 0.5
    return round(min(1.0, max(0.0, gap - NOISE_EDGES * error)), 6)


class SightBook:
    """The judges' sight as kept on disk: {model: {sight, true, false, at}}."""

    def __init__(self, state_dir) -> None:
        """Intention: the one file, under state/judges."""
        self.path = Path(state_dir) / "judges" / "sight.json"

    def read(self) -> dict:
        """Intention: every kept sight; {} only when there is no book yet. An unreadable book raises (kept_file)."""
        from warp2.record.kept_file import UnreadableKept, read_kept
        data = read_kept(self.path, dict)
        if not isinstance(data, dict):
            raise UnreadableKept(f"{self.path} holds {type(data).__name__}, not a book of sights; left as it is")
        return data

    def write(self, data: dict) -> None:
        """Intention: the whole book written at once, so a reader never sees half of it."""
        from warp2.record.kept_file import write_kept
        write_kept(self.path, data, indent=1, sort_keys=True)


class JudgeSight:
    """Each judge's sight, read through its own chance reader, kept and refreshed."""

    def __init__(self, state_dir, clock=time.time) -> None:
        """Intention: the book on disk and the clock its freshness is read by."""
        self.book = SightBook(state_dir)
        self.clock = clock

    def of(self, model: str, reader) -> float | None:
        """The judge's sight, from the book while fresh, else read now; None when it cannot be read.

        Intention: `reader(model, prompt)` is the same chance reader the
        judge's verdict came through, so the sight is of the judge as it
        judges. A failure rises to the caller, which notes it
        and leaves the judge's weight as it was.
        """
        kept = self.book.read()
        row = kept.get(model)
        now = float(self.clock())
        if isinstance(row, dict) and isinstance(row.get("sight"), (int, float)) \
                and now - float(row.get("at", 0.0)) < FRESH_SECONDS:
            # Intention (BUILD_LOG 1715): a kept row with its probes is read
            # again by today's rule (its noise taken off), so a sight kept
            # before the rule changed does not count noise for six more hours.
            probes = (row.get("true"), row.get("false"))
            if all(isinstance(p, list) and p and all(isinstance(c, (int, float)) for c in p) for p in probes):
                return sight_of(*probes)
            return float(row["sight"])
        measured = self.measure(model, reader)
        if measured is None:
            return None
        measured["at"] = now
        kept = self.book.read()
        kept[model] = measured
        self.book.write(kept)
        return measured["sight"]

    @staticmethod
    def measure(model: str, reader) -> dict | None:
        """Intention: every probe asked once; {sight, true, false}, or None when a chance comes back as no number.

        A reader that fails is not caught here: it rises to the caller
        (Judges._sight), which notes it and leaves the judge's weight as it was.
        """
        true_chances = [reader(model, q) for q in TRUE_QUESTIONS]
        false_chances = [reader(model, q) for q in FALSE_QUESTIONS]
        every = true_chances + false_chances
        if not all(isinstance(c, (int, float)) for c in every):
            return None
        return {"sight": sight_of(true_chances, false_chances),
                "true": [round(float(c), 6) for c in true_chances],
                "false": [round(float(c), 6) for c in false_chances]}
