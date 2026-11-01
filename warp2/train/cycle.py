# WARP2/warp2/train/cycle.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/cycle.py
#  Used by   : warp2/train/runner.py (whether this round has anything to learn,
#              and what it starts from), warp2/work/loop.py (so a skipped round
#              frees the time instead of spending it), warp2/train/
#              lost_rounds.py (carry_on, for a round finished after a stop).
#  Uses      : the store, warp2/settings.py, warp2/util.py.
#  Description:
#    The round governor. Three questions, asked before a round is paid for:
#    is there anything new in the corpus, has this corpus already had its
#    rounds, and does this round start from the base model or from the adapter
#    the last round proved.
#  User intention (Andrew, 2026-09-12):
#    "we need to get this cycle continual."
#
#    WHAT WAS ACTUALLY WRONG. The 2026-09-12 run trained five times and got
#    1.1976, 1.1949, 1.1910, 1.1914, 1.1964 — five rounds, no movement, 153 of
#    170 minutes. That is not a training failure. Each round loaded the same
#    base, over the same verified corpus, for the same three epochs. The same
#    sum came out because the same sum went in. A cycle that repeats identical
#    work is not continual, it is stuck; the fix is to notice that nothing new
#    arrived and go do the work instead.
#
#    SO THE ROUND IS FINGERPRINTED IN TWO HALVES, and this is the delicate
#    part. Andrew's rule is that a MISTAKE buys a round: the corpus stays the
#    whole verified set and the mistake moves the WEIGHTS. So a round can be
#    genuinely new with byte-identical text. Blocking on the text alone would
#    delete that rule. Blocking on the weights alone is worse — they carry a
#    72-hour time reading (warp2/train/weights.py), so they drift a little
#    every hour on their own, and every round would look new for ever, which
#    is the failure being fixed.
#
#    So: the content print is what the model would read. The weight print is
#    the weights ROUNDED, coarsely enough that an hour of decay is not a new
#    round but a mistake landing on a file is. A round runs when either has
#    moved. When neither has, there is nothing to learn and the time goes to
#    the work queue instead.
#
#    WHERE THE ROUND STARTS FROM, AND WHY IT IS THE BASE BY DEFAULT. The
#    obvious repair — carry the trained adapter into the next round so it
#    compounds — is the one the two closest papers explicitly do NOT do:
#      * STaR (arXiv 2203.14465): "once we collect a new dataset, we train from
#        the original pre-trained model M instead of continually training one
#        model to avoid overfitting."
#      * ReST-EM (arXiv 2312.06585): "each Improve step fine-tunes the base
#        model instead of the model obtained from the previous ReST iteration."
#        They report most of the gain in the first iteration, and on their
#        smaller corpus (APPS, about a third of MATH) the SECOND iteration
#        regressed on both the target task and the held-out one.
#    Both of those loops still compound, because what compounds is the DATA,
#    not the weights: each round regenerates the corpus. This tree's corpus
#    grows the same way, out of what the gate accepted since.
#
#    THE ONE PAPER THAT DOES CARRY, AND WHAT IT CARRIES WITH. Think-Prune-Train
#    (arXiv 2504.18116) fine-tunes M(i-1), not the base, and Gemma-2B climbed
#    41.9 -> 52.5 -> 56.0 -> 57.6 and then stopped. It also prunes every round
#    against an external correctness signal. That is the difference: carrying
#    weights forward is safe when something outside the model is throwing the
#    bad rounds away. This tree has that — `BenchmarkEvaluator` puts three real
#    jobs through the real worker prompt and the real gate, and only a model
#    that passes is promoted.
#
#    So: from the base by default, and carried only when the last round was
#    PROMOTED — benchmark-proven, not merely finished — and only while the
#    lineage is under Think-Prune-Train's peak. A round that was not proved
#    starts over from the base, which is STaR's rule and costs nothing extra.
#
#    AND EVERY CORPUS GETS A FIXED NUMBER OF ROUNDS. arXiv 2607.04691 measured
#    95% of the achievable gain inside 4-7 iterations; Think-Prune-Train peaked
#    at 3. Four is the cap here, because past it the machine is paying full
#    price for the last few percent while the work queue waits.
# ============================================================================
from __future__ import annotations

import hashlib

from warp2.settings import number
from warp2.util import canonical, now_iso

# How many rounds one unchanged corpus is allowed before it is finished with.
ROUNDS_PER_CORPUS = number("WARP2_ROUNDS_PER_CORPUS", 4, minimum=1)

# How far a proved adapter may be carried before the next round starts over
# from the base. Think-Prune-Train's peak.
CARRY_ROUNDS = number("WARP2_CARRY_ROUNDS", 3, minimum=0)

# What the record calls these. One spelling, here.
PRINT_AT = "corpus_print"
WEIGHTS_AT = "weight_print"
ROUNDS_AT = "corpus_rounds"
CARRY_AT = "carry_from"
CARRIED_AT = "carried_rounds"
CARRY_RATE_AT = "carry_pass_rate"
# Intention: WHICH BENCHMARK THAT RATE WAS MEASURED ON. A rate from another
# version of the benchmark is not a bar a new round can be held to.
CARRY_BENCH_AT = "carry_benchmark"


# How coarsely a weight is read when deciding whether it moved. The weights
# are mean-normalised to 1.0, so two decimal places is a hundredth of an
# average example: far below what a mistake does to a file (it multiplies by
# up to four), and far above what 72-hour decay does in an hour.
WEIGHT_PLACES = number("WARP2_CYCLE_WEIGHT_PLACES", 2, minimum=0)


def _digest(said) -> str:
    """One short name for a list of strings.

    Intention: SHARED BY BOTH PRINTS, so the corpus half and the weight half
    can never drift into two different notions of "the same round".
    """
    return hashlib.sha256("\n".join(said).encode("utf-8")).hexdigest()[:16]


def fingerprint(examples) -> str:
    """One short name for what this corpus SAYS.

    Intention: CONTENT ONLY. Weights, timestamps and ordering are all left out
    — the first two drift on their own and the third is the batcher's business,
    and any of the three would make an unchanged corpus look new every hour.
    """
    said = sorted(canonical({key: one.get(key) for key in
                             ("kind", "instruction", "response")})
                  for one in (examples or []))
    return _digest(said)


def weight_print(weights) -> str:
    """One short name for where the WEIGHT sits in this corpus.

    Intention: ROUNDED, and that rounding is the whole mechanism. Andrew's
    rule is that a mistake buys a round by moving the weights; the 72-hour
    time reading moves them too, by a thousandth an hour, and calling that a
    new round is how five identical rounds happened.
    """
    return _digest(f"{float(one):.{int(WEIGHT_PLACES)}f}"
                   for one in sorted(weights or []))


class Cycle:
    """Whether a round is worth paying for, and where it starts."""

    def __init__(self, store, cap: int = 0, carry_cap: int = -1) -> None:
        """Intention: keep the store and the two round limits, using the file defaults when none are given."""
        self.store = store
        self.cap = int(cap or ROUNDS_PER_CORPUS)
        self.carry_cap = int(CARRY_ROUNDS if carry_cap < 0 else carry_cap)

    # -- what the record holds ----------------------------------------------

    def _subject(self, skill_name: str) -> str:
        """Intention: the one store subject a skill's cycle facts are kept under, so reads and writes agree."""
        return f"cycle:{skill_name}"

    def _read(self, skill_name: str, attr: str, fallback: str = "") -> str:
        """Intention: read one cycle fact for a skill, or the fallback when there is no store, name or value."""
        if self.store is None or not skill_name:
            return fallback
        facts = self.store.current(subject=self._subject(skill_name), attr=attr)
        # Intention: AN EMPTY VALUE COMES BACK AS None, NOT AS "". The store
        # keeps `value=""` as SQL NULL, so the obvious `str(facts[0]["value"])`
        # reads back the four characters "None" — a truthy path that would be
        # handed to the trainer as an adapter to carry. Caught by the test that
        # an unproved round breaks the lineage.
        if not facts or facts[0]["value"] is None:
            return fallback
        return str(facts[0]["value"])

    def _write(self, skill_name: str, attr: str, value: str) -> None:
        """Intention: write one cycle fact for a skill; does nothing without a store or a name."""
        if self.store is None or not skill_name:
            return
        self.store.assert_fact(self._subject(skill_name), "has",
                               attr=attr, value=str(value))

    def _count(self, skill_name: str, attr: str) -> int:
        """Intention: read a cycle fact as a whole number that is never below zero; bad values read as 0."""
        try:
            return max(0, int(float(self._read(skill_name, attr, "0"))))
        except (TypeError, ValueError):
            return 0

    # -- the three questions -------------------------------------------------

    def last_print(self, skill_name: str) -> str:
        """The corpus the last round was trained on."""
        return self._read(skill_name, PRINT_AT)

    def last_weights(self, skill_name: str) -> str:
        """Where the weight sat in the last round."""
        return self._read(skill_name, WEIGHTS_AT)

    def rounds_on(self, skill_name: str) -> int:
        """How many rounds the CURRENT corpus has already had."""
        return self._count(skill_name, ROUNDS_AT)

    def carried(self, skill_name: str) -> int:
        """How far the current adapter lineage has been carried."""
        return self._count(skill_name, CARRIED_AT)

    def worth_it(self, skill_name: str, examples, weights=None) -> dict:
        """Whether this round has anything to learn, in plain words.

        Intention: THIS IS THE WHOLE POINT OF THE FILE. Called before the
        dataset is written and long before a trainer is started, so a round
        with nothing new in it costs two hashes instead of half an hour.

        Three endings. Nothing to train on. Nothing has moved since the last
        round — neither the text nor, past the rounding, the weights — so
        there is nothing to learn and the time belongs to the work queue. Or
        the corpus has had its rounds, which is the bound on how long one body
        of material may be chewed before new material has to arrive.
        """
        now = fingerprint(examples)
        marks = weight_print(weights if weights is not None else [])
        was, marked = self.last_print(skill_name), self.last_weights(skill_name)
        fresh = now != was
        been = 0 if fresh else self.rounds_on(skill_name)
        standing = {"print": now, "weight_print": marks, "new_corpus": fresh,
                    "new_weights": marks != marked}
        if not examples:
            return {**standing, "train": False, "round": 0,
                    "why": "there is nothing to train on"}
        if not fresh and marks == marked:
            return {**standing, "train": False, "round": been,
                    "why": ("nothing has changed since the last round — same "
                            "examples, same weights; there is nothing here to "
                            "learn")}
        if not fresh and been >= self.cap:
            return {**standing, "train": False, "round": been,
                    "why": (f"this corpus has had its {self.cap} rounds; it "
                            f"needs new material, not another pass")}
        return {**standing, "train": True, "round": been + 1,
                "why": ("new material to learn" if fresh else
                        f"the weight moved — round {been + 1} of {self.cap} "
                        f"on this corpus")}

    def start_from(self, skill_name: str, base_model: str) -> dict:
        """The base, or the adapter the last round proved.

        Intention: A PROMOTED ADAPTER IS THE ONLY ONE WORTH CARRYING. Promotion
        here means the benchmark passed, not that the trainer finished — that
        is the external signal Think-Prune-Train carries weights against, and
        without it this would be the unguarded loop arXiv 2607.07663 says
        collapses by default.
        """
        carry = self._read(skill_name, CARRY_AT)
        been = self.carried(skill_name)
        if not carry:
            return {"carry_from": "", "why": "no proved adapter to carry",
                    "carried": 0, "base_model": str(base_model)}
        if been >= self.carry_cap:
            return {"carry_from": "",
                    "why": (f"carried {been} rounds already; starting over from "
                            f"the base, which is what STaR does to avoid "
                            f"overfitting"),
                    "carried": 0, "base_model": str(base_model)}
        rate = self._read(skill_name, CARRY_RATE_AT)
        try:
            rate = float(rate) if rate != "" else None
        except ValueError:
            rate = None
        return {"carry_from": carry,
                "why": f"the last round beat what it started from; carrying it (round {been + 1})",
                "carried": been, "base_model": str(base_model), "carried_rate": rate,
                "carried_bench": self._read(skill_name, CARRY_BENCH_AT)}

    # -- what the round leaves behind ---------------------------------------

    def note(self, skill_name: str, print_: str, promotion: str,
             adapter_path: str = "", weight_print_: str = "",
             improved: bool = False, rate=None, bench: str = "") -> dict:
        """Write down what this round did, so the next one can ask.

        Intention: COUNTED WHATEVER HAPPENED. A round that crashed still spent
        the corpus's chance; not counting it is how the same failing round runs
        four hundred times.

        Intention (Andrew, 2026-09-23): IT SHOULD NOT STOP UNTIL IT PASSES.
        Only a fully passed benchmark used to be carried, and nothing had ever
        fully passed, so every round started again from the base and nothing
        learned was kept. A round that passed MORE jobs than the model it
        started from is now carried too — Think-Prune-Train's rule (carry
        against an outside correctness signal), with the benchmark and gate as
        that signal. A round that did not beat it still breaks the lineage.
        """
        if self.store is None or not skill_name:
            return {"round": 0, "carried": 0}
        was = self.last_print(skill_name)
        been = (self.rounds_on(skill_name) + 1) if print_ == was else 1
        self._write(skill_name, PRINT_AT, print_)
        self._write(skill_name, WEIGHTS_AT, str(weight_print_))
        self._write(skill_name, ROUNDS_AT, str(been))
        proved = (str(promotion) == "promoted" or bool(improved)) and bool(adapter_path)
        if proved:
            self.carry_on(skill_name, adapter_path, rate, bench)
        else:
            # Intention: AN UNPROVED ROUND BREAKS THE LINEAGE. Carrying weights
            # the benchmark would not pass is the collapse dynamic itself.
            self._write(skill_name, CARRY_AT, "")
            self._write(skill_name, CARRIED_AT, "0")
            self._write(skill_name, CARRY_RATE_AT, "")
        return {"round": been, "carried": self.carried(skill_name),
                "print": str(print_), "at": now_iso()}

    def carry_on(self, skill_name: str, adapter_path: str, rate=None, bench: str = "") -> None:
        """Carry a proved adapter into the next round.

        Intention: ONE PLACE THAT CARRIES. Used by `note` for a round that
        ended, and by warp2/train/lost_rounds.py for a round the warp stopped
        in the middle of, whose kept check showed it beat where training stood.
        """
        if self.store is None or not skill_name:
            return
        carried = self.carried(skill_name) + 1
        if carried > self.carry_cap:
            carried, adapter_path = 0, ""
        self._write(skill_name, CARRY_AT, str(adapter_path))
        self._write(skill_name, CARRIED_AT, str(carried))
        self._write(skill_name, CARRY_RATE_AT, "" if rate is None or not adapter_path else str(rate))
        self._write(skill_name, CARRY_BENCH_AT, str(bench or ""))

    def says(self, skill_name: str) -> dict:
        """Where this skill's cycle stands, in the words a person would use."""
        been = self.rounds_on(skill_name)
        return {"skill": str(skill_name), "print": self.last_print(skill_name),
                "weight_print": self.last_weights(skill_name),
                "rounds": been, "cap": self.cap,
                "rounds_left": max(0, self.cap - been),
                "carrying": self._read(skill_name, CARRY_AT),
                "carried": self.carried(skill_name), "carry_cap": self.carry_cap}
