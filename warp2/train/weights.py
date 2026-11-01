# WARP2/warp2/train/weights.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/weights.py
#  Used by   : warp2/train/runner.py (what each example is worth before the
#              dataset is written), warp2/train/arm.py (which shuffles them).
#  Uses      : warp2/train/mistakes.py, warp2/settings.py, warp2/parts/blame.py,
#              warp2/train/outputs_rows.py (the `temp_weight` it gives),
#              (how often each part's shape is blamed), warp2/parts/atoms.py;
#              stdlib datetime, posixpath.
#  Description:
#    What one training example is worth for one task, and why. Six readings —
#    the mistake, the time, the task, how often this example has been taught
#    already, (for one part of code) how often parts of its SHAPE are blamed,
#    and what the dataset refinery measured its group to be worth — each
#    bounded, multiplied, and then normalised so the average example still
#    counts one.
#  User intention (Andrew, 2026-09-11):
#    "The training should be everything that is known with the added mistake
#    but each thing should have its own weighting to where it prioritizes what
#    is needed for that task based off of previous actions and results along
#    with time factors along with anything else we can use to adjust each
#    weighting."
#
#    EVERYTHING THAT IS KNOWN, NOT JUST THE MISTAKE. The corpus stays the whole
#    verified set; the mistake moves where the weight sits in it. That is what
#    keeps this from being the thing that forgets everything else each time it
#    gets one thing wrong.
#
#    AND THE TEXT IS THE CORRECTED CODE, NEVER THE WRONG CODE. Andrew chose
#    this directly, and it agrees with both his own 2026-08-31 rule ("failures
#    kept but NEVER as training text") and with FGit (arXiv 2503.16913), which
#    trains "exclusively on correct implementations" and uses the incorrect
#    variant only to decide where the weight goes: +4.9% over plain supervised
#    fine-tuning on 6.7-7B models. The refusal sets the WEIGHT. It is never the
#    lesson.
#
#    NORMALISED TO A MEAN OF ONE on purpose. Scaling a loss scales the
#    gradient, so a corpus whose weights average three is a corpus trained at
#    three times the learning rate — which is a different experiment from the
#    one being run, and would be read as "weighting helped" or "weighting hurt"
#    when all that changed was the step size.
# ============================================================================
from __future__ import annotations

import posixpath
from datetime import datetime, timezone

from warp2.settings import fraction
from warp2.train.mistakes import Mistakes

# How much a mistake may lift one example above an unremarkable one. Three is
# the top of the range: a repeatedly refused file ends up worth four ordinary
# examples, which is a priority and not a replacement of the corpus.
MISTAKE_LIFT = fraction("WARP2_WEIGHT_MISTAKE_LIFT", 3.0, minimum=0.0)

# How quickly what is known stops being recent. Seventy-two hours: long enough
# that a weekend does not erase the week, short enough that this run's evidence
# outweighs a fortnight-old file.
HALF_LIFE_HOURS = fraction("WARP2_WEIGHT_HALF_LIFE_HOURS", 72.0, minimum=0.1)

# How far age may push an example down. Never to nothing: an old proven file is
# still true, and a corpus that forgets everything older than a weekend is a
# corpus that unlearns what it has already been taught.
OLDEST_WORTH = fraction("WARP2_WEIGHT_OLDEST_WORTH", 0.5, minimum=0.05)

# What being about the task in hand is worth, by how close the example is to it.
SAME_FILE = fraction("WARP2_WEIGHT_SAME_FILE", 4.0, minimum=1.0)
SAME_FOLDER = fraction("WARP2_WEIGHT_SAME_FOLDER", 2.0, minimum=1.0)
ELSEWHERE = fraction("WARP2_WEIGHT_ELSEWHERE", 0.5, minimum=0.01)

# How much each round of having already been taught takes off. A file the model
# has now seen five times is not the thing standing between it and the task.
TAUGHT_DECAY = fraction("WARP2_WEIGHT_TAUGHT_DECAY", 0.25, minimum=0.0)
TAUGHT_FLOOR = fraction("WARP2_WEIGHT_TAUGHT_FLOOR", 0.4, minimum=0.05)

# The attribute that counts how many training rounds an example has been in.
TAUGHT = "taught_rounds"

# The outer edges of one example's weight, so no single reading can silence the
# corpus or drown it.
LEAST = fraction("WARP2_WEIGHT_LEAST", 0.1, minimum=0.001)
MOST = fraction("WARP2_WEIGHT_MOST", 8.0, minimum=1.0)


def _when(stamp):
    """The moment something was stated, or nothing.

    Intention: an unreadable timestamp means "no time known" and never an
    exception. An example with a bad stamp is still an example, and a weighing
    that threw on one would take out the whole round.
    """
    try:
        moment = datetime.fromisoformat(str(stamp))
    except (TypeError, ValueError):
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _paths(example) -> tuple:
    """The files one example is about: what was proven, and what proved it."""
    return (str((example or {}).get("artifact") or ""),
            str((example or {}).get("test") or ""))


def _folder(path: str) -> str:
    """The folder a file sits in, spelled one way.

    Intention: a path arrives from the store as it was written, which on
    Andrew's machine means backslashes, and from the example manifest as posix.
    Two spellings of the same folder would make "is this example a neighbour of
    the task" answer no for every file on Windows — the relevance reading
    silently dead on the only machine this runs on.
    """
    return posixpath.dirname(str(path).replace("\\", "/"))


class Weighing:
    """What each example is worth for one task, and the reading behind it."""

    def __init__(self, store=None, mistakes=None, now=None, blame=None) -> None:
        """Intention: keep the store, the mistakes record, the time weights are read at, and the part blame record."""
        # Intention: TWO RECORDS, BECAUSE THEY ANSWER TWO QUESTIONS. The store
        # says how often an example has been taught, which is a belief and
        # belongs in the fact lane. `Mistakes` says how often a file has been
        # refused, which is a count of events and CANNOT live in the fact lane
        # — the store refuses to record a restatement of something already
        # exactly true, so sixteen identical refusals are one row there. See
        # warp2/train/mistakes.py.
        self.store = store
        self.mistakes = mistakes if mistakes is not None else Mistakes(None)
        self.now = now or datetime.now(timezone.utc)
        # Intention: the part-level record (warp2/parts/blame.py); None reads 1.
        self.blame = blame

    # -- the four readings ---------------------------------------------------

    def by_mistake(self, example) -> float:
        """Lifted by how often this example's own files have been refused.

        Intention: SATURATING, NOT LINEAR. The file refused sixteen times is
        not sixteen times more important than the one refused once — it is the
        most important one, and so is the one refused four times. A linear
        count would hand one pathological file the entire corpus.
        """
        worst = 0
        for path in _paths(example):
            if path:
                worst = max(worst, self.mistakes.repeats(path))
        if worst <= 0:
            return 1.0
        return 1.0 + float(MISTAKE_LIFT) * (1.0 - 0.5 ** worst)

    def by_shape(self, example) -> float:
        """For one part of code: how surely parts of its shape are blamed, against the average shape.

        Intention: THE MISTAKE SETS THE WEIGHT, ONE PART AT A TIME (Andrew,
        2026-09-23: self-improvement "through refining of the smallest
        parts"). A shape the models keep getting wrong is taught more; one
        they never get wrong, less. Bounded like the mistake reading, and 1
        for anything that is not a part or has no record.
        """
        if self.blame is None or (example or {}).get("kind") != "part":
            return 1.0
        from warp2.parts.atoms import atoms
        text = str(example.get("response") or "")
        body = text.split("\n", 1)[1] if text.startswith("# path:") else text
        found = [a for a in atoms(body) if a.kind in ("FunctionDef", "AsyncFunctionDef") and a.depth == 0]
        if not found:
            return 1.0
        mean = self.blame.mean_rate()
        ratio = self.blame.rate(found[0].shape) / mean if mean > 0 else 1.0
        return max(1.0 / (1.0 + float(MISTAKE_LIFT)), min(1.0 + float(MISTAKE_LIFT), ratio))

    def by_value(self, example) -> float:
        """What the refinery measured this example's group to be worth a row (warp2/refine/), bounded like the others.

        Intention: 1 when no proven refinement weighed it.
        """
        found = (example or {}).get("refined_weight")
        if found is None:
            return 1.0
        return max(1.0 / (1.0 + float(MISTAKE_LIFT)), min(1.0 + float(MISTAKE_LIFT), float(found)))

    def by_own(self, example) -> float:
        """The weight the example came with — a KG block's weight, a vote, a grade — bounded like the product.

        Intention (2026-10-09, check A6): every weight set before this point
        was thrown away here, so a proven row at 5.0 and one at 0.05 came out
        the same. 1 for an example that carries none.
        """
        found = (example or {}).get("weight")
        try:
            value = float(found)
        except (TypeError, ValueError):
            return 1.0
        if value != value or value <= 0:
            return 1.0
        return max(float(LEAST), min(float(MOST), value))

    def by_temp(self, example) -> float:
        """How good or bad the other models judged this answer, as the record of everything gave it (warp2/train/outputs_rows.py), bounded like the others.

        Intention: THE TEMPERATURE (Andrew, 2026-09-25: "training with the
        previous confidence scores to give a sort of temp of how good or bad
        it has done according to all other models"). A pass teaches more the
        better it was judged; a fail, taught as judging it, teaches more the
        further it fell short. 1 for every example not from that record.
        """
        found = (example or {}).get("temp_weight")
        if found is None:
            return 1.0
        return max(1.0 / (1.0 + float(MISTAKE_LIFT)), min(1.0 + float(MISTAKE_LIFT), 2.0 * float(found)))

    def by_time(self, example) -> float:
        """Lowered by how long ago this was proven, never below `OLDEST_WORTH`."""
        stamp = _when((example or {}).get("verified_at"))
        if stamp is None:
            return 1.0
        hours = max(0.0, (self.now - stamp).total_seconds() / 3600.0)
        decayed = 0.5 ** (hours / float(HALF_LIFE_HOURS))
        return float(OLDEST_WORTH) + (1.0 - float(OLDEST_WORTH)) * decayed

    def by_task(self, example, task: str = "") -> float:
        """Lifted by how close this example is to the thing being worked on.

        Intention: "prioritizes what is needed for that task". The same file is
        the task; a neighbour in the same folder is the shape of the task; and
        everything else is context, which is worth keeping and worth less.
        """
        wanted = str(task or "").replace("\\", "/")
        if not wanted:
            return 1.0
        here = [path.replace("\\", "/") for path in _paths(example) if path]
        if wanted in here:
            return float(SAME_FILE)
        folder = _folder(wanted)
        if folder and any(_folder(path) == folder for path in here):
            return float(SAME_FOLDER)
        return float(ELSEWHERE)

    def by_teaching(self, example) -> float:
        """Lowered by how many rounds this example has already been taught.

        Intention: "based off of previous actions". An example that has been in
        every round so far and has not fixed the problem is not the example
        that is going to fix it, and leaving it at full weight is how a
        training loop spends a hundred rounds re-teaching what it already knows.
        """
        if self.store is None:
            return 1.0
        taught = 0
        for path in _paths(example):
            if not path:
                continue
            facts = self.store.current(subject=path, attr=TAUGHT)
            if facts:
                try:
                    taught = max(taught, int(float(facts[0]["value"])))
                except (TypeError, ValueError):
                    pass
        if taught <= 0:
            return 1.0
        return max(float(TAUGHT_FLOOR), 1.0 / (1.0 + float(TAUGHT_DECAY) * taught))

    # -- and the one number --------------------------------------------------

    def weigh(self, example, task: str = "") -> dict:
        """One example's weight, with every reading that made it.

        Intention: the readings are kept, not just the product. A weight
        nobody can take apart is a weight nobody can tell is wrong — and the
        control arm exists precisely to ask whether these readings mean
        anything at all.
        """
        because = {"mistake": round(self.by_mistake(example), 4),
                   "time": round(self.by_time(example), 4),
                   "task": round(self.by_task(example, task), 4),
                   "taught": round(self.by_teaching(example), 4),
                   "shape": round(self.by_shape(example), 4),
                   "value": round(self.by_value(example), 4),
                   "temp": round(self.by_temp(example), 4),
                   "own": round(self.by_own(example), 4)}
        product = 1.0
        for value in because.values():
            product *= float(value)
        return {"weight": round(min(float(MOST), max(float(LEAST), product)), 4),
                "because": because}

    def over(self, examples, task: str = "") -> list:
        """Every example's weight, averaging one.

        Intention: THE AVERAGE IS ONE, ALWAYS. See the header — a corpus whose
        weights average three trains at three times the learning rate, and the
        whole point of weighting is to change WHERE the learning goes, not how
        much of it there is.
        """
        weighed = [self.weigh(example, task) for example in (examples or ())]
        if not weighed:
            return []
        mean = sum(one["weight"] for one in weighed) / len(weighed)
        if mean <= 0:
            return [{**one, "weight": 1.0} for one in weighed]
        return [{**one, "weight": round(one["weight"] / mean, 4)} for one in weighed]
