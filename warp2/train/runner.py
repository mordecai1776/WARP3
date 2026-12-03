# WARP3/warp2/train/runner.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/runner.py
#  Used by   : warp2/run.py (train commands), warp2/train/__init__.py, callers.
#  Uses      : warp2.models.harvest (Harvest), warp2.util, warp2/models/free_card.py
#              (Ollama puts its models down before a round),
#              warp2/train/original_form.py (base weights kept and checked),
#              warp2/refine/ (block.py — what a proven refinement kept, removed
#              and weighed; recipe.py — each run weighted by the runs before;
#              combine.py — other skills' rows from an accepted combination),
#              warp2/train/candidate_check.py (tasks_print, measured),
#              warp2/train/paired.py (through the check: job by job - BUILD_LOG 1488),
#              warp2/train/lost_rounds.py (a round the warp stopped in, finished),
#              warp2/train/outputs_rows.py (every graded answer as an example),
#              warp2/train/held_out_guard.py (no held-out jobs, no round).
#  Description:
#    Gated training runner. Training execution is strictly gated behind the
#    Harvest readiness verdict (proven positive share, sample counts, train/serve
#    length alignment). Execution refuses until skill dataset bytes are bound
#    to that evidence. Plans are readiness reports, not proof of training.
#  User intention (Andrew 2026-07-17):
#    "Are all of the models training?" — report missing evidence honestly;
#    never substitute simulated losses or placeholder weights for training.
#    2026-11-09 21:46 (BUILD_LOG 1488): "let's get all that in there" - a
#    round is promoted on its job-by-job gain over what it replaces, when
#    that gain is clear of its own error.
#    2026-11-09 22:49 (BUILD_LOG 1490): a round that is working is not ended
#    by the clock.
# ============================================================================
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from warp2.models.harvest import Harvest
from warp2.settings import fraction
from warp2.util import canonical, now_iso
from warp2.record.swallowed import noted

DEFAULT_BASE = "qwen3-1.7b"

# Intention: DEFECT 38 — THROUGH THE ONE DOOR, like every other number in this
# tree. Read straight from the environment with a bare `float()`, this had no
# floor and, being module level, a non-numeric value raised ValueError AT
# IMPORT — taking down everything that imports this module, the loop's own
# `run()` among them. That is precisely what settings.py was built after: a
# reader used for the wrong kind of number, silently.
NEGATIVE_LOSS_CEILING = fraction("WARP3_NEGATIVE_LOSS_CEILING", 4.0, minimum=0.0)

# Intention: TRAINING IS THE LONGEST THING THIS MACHINE DOES, AND IT IS NOT
# BOUNDED BY A CLOCK. This was `TRAIN_SECONDS = 600`, a fixed timeout in a tree
# whose deadline file opens with "No fixed timeouts" — and on 2026-09-11 it
# killed a run at exactly 602 s with a complete 76-example dataset and nothing
# promoted, then would have done it again every twenty passes for ever.
#
# Andrew: training is the thing that takes the longest, and what it learns has
# to hold across changes. So the total comes from `Deadlines`, which learns
# what training actually costs and keeps it in `state/deadlines.json` — durable
# state that survives a code change, which is the "holds after changes" half.
# Until three runs have been measured that is `UNMEASURED_SECONDS` times the
# cancel multiple, and Andrew's one hard limit, `CEILING_SECONDS`, still caps it.
#
# The only constant left bounds SILENCE, not work. A trainer that is still
# printing steps is alive however long it takes; one that has printed nothing
# for this long is stuck. That is a bound that cannot cut an honest run short,
# which is the difference between a limit and a design.
TRAIN_QUIET_SECONDS = fraction("WARP3_TRAIN_QUIET_SECONDS", 300.0, minimum=30.0)

# How much of the benchmark a model must actually pass before it is let into
# the roster.
#
# Intention: ANDREW, 2026-09-12 — "It should only graduate when it can do the
# work." Until this, graduation asked one question: was the FINAL TRAINING LOSS
# under 4.0. That is the loss on the very examples it had just been fitted to,
# and 4.0 is a number almost anything clears — the run watched on 2026-09-12
# came in at 1.1976 and was promoted, but so would a run at 3.9 that could not
# write a working line.
#
# Meanwhile this tree already had the honest question and never asked it.
# `BenchmarkEvaluator` puts three real jobs through the actual worker prompt
# and the actual gate — write a test for a pure function, build a class,
# test a class's methods — and counts how many the gate ACCEPTS. That is doing
# the work, and it is what decides now.
#
# All of them, by default. A model that cannot pass a benchmark it was not
# trained on has not shown anything, and promoting it puts a model into the
# roster that will spend the next hours producing refused writes — which costs
# far more than leaving it out.
#
# Intention (Andrew, 2026-10-18, build log 327): NO LONGER THE RULE. Andrew:
# "we switched from a schema where it was proving them all to a schema where
# it just used the best ones that it had." graduated() now promotes a round
# that beat what it replaces; this is kept only so old settings still read.
GRADUATE_AT = fraction("WARP3_GRADUATE_PASS_RATE", 1.0, minimum=0.0)



def same_model(one, other) -> bool:
    """Whether two names are the same model, however each tool spells it.

    Intention (2026-10-09, check A7): the trainer calls it "qwen3-1.7b" and the
    roster "qwen3:1.7b", so a graduated model never reached the roster and
    "if it promotes something it should use it" never happened. Case, ':',
    '-', '_' and '/' are the spelling, not the model.
    """
    import re
    def plain(name):
        """Intention: a model name lowercased with everything but letters, digits and dots taken out, for comparing."""
        return re.sub(r"[^a-z0-9.]", "", str(name or "").lower())
    return bool(plain(one)) and plain(one) == plain(other)


def said_tail(said: str, lines: int = 12) -> list[str]:
    """Intention: the last few non-empty lines a child said, each cut short, for the record."""
    kept = [line.strip()[:300] for line in str(said or "").splitlines() if line.strip()]
    return kept[-int(lines):]

class TrainingRunner:
    """The gated training execution engine."""

    def __init__(self, state_dir: Path | str, store: Any = None,
                 deadlines: Any = None) -> None:
        """Intention: keep the state folder, store, harvest and the timing record training is measured in."""
        self.state_dir = Path(state_dir)
        self.store = store
        self.harvest = Harvest(store) if store is not None else None
        # Intention: ONE WRITER OF THE TIMING HISTORY. The loop hands over the
        # pathway's own `Deadlines`, so what training cost is folded into the
        # same file everything else is measured in. A caller that hands none —
        # a person running a command — gets a fresh reader for the budget and
        # NOTHING IS WRITTEN, because a second writer on that file would
        # overwrite the running loop's view of every other verb.
        self.deadlines = deadlines
        self._own = deadlines is None

    def _bound(self) -> float:
        """The outer edge for a training child: the master deadline, and no more.

        Intention: THE SAME OUTER EDGE AS EVERYTHING ELSE. Training used to
        carry its own number, then a number derived from its measured cost —
        both predictions, and a prediction cut it off twice in one run with a
        complete dataset. What bounds it now is what bounds every other body:
        silence says it has frozen, and this says it has run off the rails.
        """
        from warp2.record.supervisor import MASTER_SECONDS
        return float(MASTER_SECONDS)

    def plan_training(
        self,
        skill_name: str,
        base_model: str = DEFAULT_BASE,
        dataset_path: Optional[Path | str] = None,
    ) -> dict[str, Any]:
        """Generate a complete training plan without executing mutations."""
        check = self.check_gate()
        examples, blocker = self._examples() if check["enough"] else ([], check["says"])
        from warp2.util import canonical, sha256_hex
        # Intention: AND HOW MANY ANSWERS HAVE BEEN GRADED. Every graded answer
        # is training now (warp2/train/outputs_rows.py); without this, answers
        # graded since the last round could never buy another one, because the
        # loop only starts a round when this fingerprint has moved.
        from warp2.train.outputs import Outputs
        graded = Outputs.for_state(self.state_dir).graded_count()
        fingerprint = sha256_hex((canonical(examples) + f"|graded:{graded}").encode("utf-8"))
        return {
            "dataset_fingerprint": fingerprint,
            "graded_answers": graded,
            "skill_name": skill_name,
            "base_model": base_model,
            "negative_loss_ceiling": NEGATIVE_LOSS_CEILING,
            "dataset_path": str(dataset_path) if dataset_path else None,
            "execution_ready": bool(check["enough"] and not blocker),
            "execution_blocker": blocker or ("" if check["enough"] else check["says"]),
            "verified_examples": len(examples),
            "gate_passed": check["enough"],
            "gate_verdict": check["says"],
            "gate_reasons": check["because"],
            "planned_at": now_iso(),
        }

    def check_gate(self) -> dict[str, Any]:
        """Check whether the harvest gate licenses a training run."""
        if self.harvest is None:
            return {
                "enough": False,
                "because": ["no store supplied to verify ground truth examples"],
                "says": "REFUSED: no store supplied",
            }
        return self.harvest.weigh()

    def run_training(
        self,
        skill_name: str,
        base_model: str = DEFAULT_BASE,
        dataset_dir: Optional[Path | str] = None,
        force_unverified: bool = False,
        task: str = "",
        prove=None,
    ) -> dict[str, Any]:
        """Execute a training pass, strictly checking the harvest gate first.

        Intention: `task` is WHAT THIS ROUND IS FOR — the path the machine just
        got refused on. Andrew: the weighting should "prioritize what is needed
        for that task". With no task named this is the same broad round it
        always was, and every example is weighed on the mistake, the time and
        how often it has been taught already; with one, the files that ARE the
        task are worth four ordinary examples.
        """
        from warp2.train.focus import external_paused
        if external_paused(self.state_dir):
            return {"status": "paused", "skill": str(skill_name), "base_model": str(base_model),
                    "why": "Andrew paused external/specialization training for Eye/images"}
        # Intention: A ROUND THE WARP STOPPED IN THE MIDDLE OF IS FINISHED
        # FIRST (Andrew, 2026-09-25: "change it make it right"). What it made
        # is checked and, if it beat where training stood, carried — so the
        # round below starts from it instead of throwing it away.
        from warp2.train.lora import _safe_name as _named
        lost = self.finish_lost(_named(skill_name), base_model, prove) if prove is not None else {}
        gate = self.check_gate()
        if not gate["enough"]:
            return {
                "status": "refused",
                "skill_name": skill_name,
                "reason": "Harvest gate refused: " + gate["says"],
                "details": gate,
                "at": now_iso(),
            }

        examples, blocker = self._examples()
        if blocker:
            return {"status": "refused", "skill_name": skill_name,
                    "reason": blocker, "at": now_iso()}
        # The export is constructed from rechecked proof bytes, never from a
        # caller-supplied JSONL file that merely happens to exist.
        from warp2.train.skills import prepare_skill_dataset
        import json
        import sys
        from warp2.record.children import run_watched
        from warp2.train.lora import _safe_name
        skill_name = _safe_name(skill_name)
        # Use the Master's real admission and specialty balancing machinery.
        from projects.master.batches import Batches
        from projects.master.selection import Example
        from warp2.util import canonical
        batches = Batches()
        for example in examples:
            refusal = batches.add(Example(specialty=example["kind"],
                body=canonical(example), passed=True))
            # Intention (2026-10-09, check A8): the same example twice is one
            # example, not a reason to refuse the whole round.
            if refusal and refusal != "already here":
                return {"status": "refused", "reason": refusal}
        # Intention (check A8): EVERY VERIFIED EXAMPLE IS KEPT. An even share
        # per kind cut 100 tests + 10 logic + 5 math down to 53, chosen by
        # hash. Each kind's share is now its own size, so the master batch
        # takes everything and the weights decide what matters.
        sizes = {name: len(kept) for name, kept in batches.sets.items()}
        total = sum(sizes.values()) or 1
        examples = [json.loads(example.body) for example in
                    batches.master(quota={name: size / total for name, size in sizes.items()})]
        # Intention: THE CORPUS IS EVERYTHING KNOWN; THE WEIGHT IS WHERE THE
        # MISTAKE IS. Andrew: "The training should be everything that is known
        # with the added mistake but each thing should have its own weighting."
        # So nothing is dropped and nothing wrong is added — the same verified
        # examples, each carrying what it is worth for this task. See
        # warp2/train/weights.py for the four readings behind one number.
        round_no = self.rounds_so_far(skill_name) + 1
        # Intention: AND EVERY GRADED ANSWER ANY MODEL HAS GIVEN (Andrew,
        # 2026-09-25: "Everything every model does should be kept as
        # training") — passes as answers, fails as judging them, never as
        # something to copy (warp2/train/outputs_rows.py). The refinement
        # below weighs them with the rest and thins what teaches least.
        from warp2.train.outputs_rows import OutputsRows
        examples = self.refined(skill_name, examples + OutputsRows(self.state_dir).examples(), base_model)
        # Intention: AND THE SKILLS COMBINED WITH IT (Andrew, 2026-09-23:
        # "work up to combining skills in one model"). Only a combination the
        # refinery accepted — no skill in it hurt another — adds its other
        # skills' rows, each at its skill's weight (warp2/refine/combine.py).
        from warp2.refine.combine import Combiner
        examples = examples + Combiner(self.state_dir).rows_for_training(f"work:{skill_name}", len(examples))
        weighed = self.weighing().over(examples, task)
        # Intention: AND ONE READING FROM A TRAINED MODEL. Andrew, 2026-09-13:
        # "THE WEIGHTING MUST BE A TRAINED MODEL". The weigher is taught from
        # every finished round, reads this model's own flaws and how its work
        # is going, and multiplies in. Untaught, it is one for every example,
        # so nothing moves until a round has finished. See learned_weight.py.
        weighed, learned = self.learned_weighing(examples, weighed, base_model)
        # Intention: ANDREW, 2026-09-12 — "we need to get this cycle
        # continual." Asked here, once the corpus and its weights are both
        # known and before a single dataset byte is written: has anything
        # moved since the last round. Five rounds on 2026-09-12 produced
        # 1.1976, 1.1949, 1.1910, 1.1914, 1.1964 and ate 153 of 170 minutes,
        # because the same examples at the same weights went in every time. A
        # round with nothing new in it now costs two hashes. Both halves are
        # asked, because Andrew's rule is that a MISTAKE buys a round by
        # moving the weights, not by changing the text. See train/cycle.py.
        from warp2.train.cycle import Cycle
        cycle = Cycle(self.store)
        worth = cycle.worth_it(skill_name, examples,
                               [one["weight"] for one in weighed])
        if not worth["train"]:
            return {"status": "skipped", "skill_name": skill_name,
                    "reason": worth["why"], "cycle": worth, "at": now_iso()}
        start = cycle.start_from(skill_name, base_model)
        seed = f"{skill_name}:{base_model}:{round_no}:{canonical([one['weight'] for one in weighed])}"
        # Intention: AND A QUARTER OF ROUNDS ARE PLACEBOS. The same weights,
        # moved so no example keeps its own — because a preregistered,
        # placebo-controlled study of this exact idea (arXiv 2607.12962) found
        # an eight-eight tie with baseline on small models, and there is no way
        # to tell from outside whether Andrew's 4B and 9B are on that side of
        # the line or FGit's. See warp2/train/arm.py.
        from warp2.train.arm import Arm
        chosen = Arm().apply([one["weight"] for one in weighed], seed)
        examples = [{**example, "weight": weight}
                    for example, weight in zip(examples, chosen["weights"])]
        from warp2.train.round_ledger import RoundLedger
        RoundLedger(self.state_dir).started(skill_name, round_no, base_model, chosen["arm"],
                                            learned["items"], chosen["weights"])

        # User intention (Andrew, 2026-09-27):
        # "also make sure all eye networks are always trying to murge into one. but always keep networks for each concept"
        # "it should also do this each training round."
        try:
            from projects.behemoth_eye.eye.warp_eye import WarpEye
            WarpEye.for_state(self.state_dir).eye.grow(seconds=0.5)
        except Exception as exc:
            # Intention (2026-10-24, build log 565): each stepped-past call is
            # named by its own place, so the record says WHICH one failed —
            # rounds of 10-18 stepped past a ValueError here or below, and the
            # shared name could not tell the Eye's grow from centroid training.
            noted("warp2/train/runner.py:TrainingRunner.run_training.eye_grow", exc)

        # User intention (Andrew, 2026-09-27):
        # "ok we need to add in a different kind of training system... it should also do this each training round."
        try:
            from warp2.train.centroid_cluster_training import CentroidClusterTrainingEngine
            CentroidClusterTrainingEngine(state_dir=self.state_dir).process_dataset(label=skill_name, dataset=examples)
        except Exception as exc:
            # Intention: named apart from the Eye's grow above (build log 565).
            noted("warp2/train/runner.py:TrainingRunner.run_training.centroid_training", exc)

        manifest = prepare_skill_dataset(self.state_dir / "datasets", skill_name, examples)
        if not manifest["train_count"] or not manifest["test_count"]:
            return {"status": "refused", "reason": "Independent training and held-out artifact groups are required"}
        # Intention: NO HELD-OUT JOBS, NO ROUND (Andrew, 2026-10-08: build the
        # prevention in). See warp2/train/held_out_guard.py and build log 272.
        # A person forcing an unverified round by hand (`force_unverified`)
        # has said they know; the loop never does that.
        from warp2.train.held_out_guard import HeldOutGuard
        blocked = "" if force_unverified else HeldOutGuard(self.state_dir, self.store).check(skill_name, manifest)
        if blocked:
            return {"status": "refused", "skill_name": skill_name, "reason": blocked, "at": now_iso()}
        # Intention: THE BASE IS RECORDED BEFORE IT IS TRAINED. Andrew,
        # 2026-07-17: "They should have a back up of their original form."
        # Training is LoRA only, so the base must come out exactly as it went
        # in; the record is what lets the check after the round say so.
        from warp2.train.original_form import OriginalForm
        original = OriginalForm(self.state_dir, base_model)
        kept = original.keep()
        import time as _time
        # Intention: THE WHOLE CARD FOR THE ROUND. Ollama keeps the last model
        # loaded for minutes; found 2026-09-24, a round began right after a
        # 9B had answered and died with CUDA out of memory seven steps in.
        from warp2.models.free_card import free_the_card
        free_the_card()
        began = _time.monotonic()
        done = run_watched([sys.executable, "-m", "warp2.train.finetune",
            str(self.state_dir.resolve()), base_model,
            str((self.state_dir / "datasets" / skill_name).resolve()),
            str(start["carry_from"])],
            seconds=self._bound(), quiet_seconds=float(TRAIN_QUIET_SECONDS),
            # Intention (BUILD_LOG 1490): a round that is working is left to it; only a still one is ended.
            while_working=True)
        # Intention: AND WHAT IT COST IS KEPT. A bound learned from measurement
        # only learns if somebody records the measurement — and only a run that
        # FINISHED says anything true about how long training takes. A
        # cancelled one measures the bound, not the work.
        if done.get("how") == "finished" and not self._own and self.deadlines is not None:
            self.deadlines.observe("train", _time.monotonic() - began)
            self.deadlines.save()
        result = {"status": "error", "reason": f"training child: {done['how']}"}
        # Intention (2026-10-17, BUILD_LOG 305): a round that did not finish
        # keeps the last lines its child said, so the record shows where it
        # stopped (round 39 died silent and nothing said why).
        if done.get("how") != "finished" or done.get("code") != 0:
            result["said_tail"] = said_tail(done.get("said", ""))
        if done.get("code") == 0:
            for line in reversed(done.get("said", "").splitlines()):
                if line.startswith("WARP2_TRAIN="):
                    result = json.loads(line.split("=", 1)[1])
                    break
        # Intention (2026-10-09, check A12): A CARRY THAT FAILED IS NOT A
        # CARRY. The trainer fell back to a fresh adapter while the record
        # said it had carried; the round is now written down, and judged, as
        # the fresh start it was.
        if start.get("carry_from") and result.get("status") == "completed" and not result.get("carried"):
            start = {**start, "carry_from": "", "carried_rate": None,
                     "why": f"carry failed: {result.get('carry_reason', '')}"}
        ckpt_path = result.get("checkpoint", {}).get("path", "")
        adapter_path = result.get("adapter_path") or ckpt_path
        final_loss = result.get("metrics", {}).get("final_train_loss")
        promotion, shown = self.graduated(base_model, final_loss, result, prove,
                                          against=self.bar_for(start, base_model),
                                          rival=str(start.get("carry_from") or ""))
        # Intention: A ROUND THAT CHANGED THE BASE IS BROKEN, whatever its
        # benchmark said. It is not promoted, and the reason is the drift.
        form = original.check()
        if form.get("drifted") and kept.get("status") == "kept":
            promotion, shown = "not_promoted", {
                "why": "the base model's own weights changed during the round",
                "original_form": form}

        if promotion == "promoted":
            self.promote(skill_name, base_model, adapter_path)

        # Intention: THE ROUND IS WRITTEN DOWN WHATEVER HAPPENED TO IT. A
        # control arm that only records the rounds that finished is a control
        # arm that compares the live arm's failures against nothing.
        self.note_round(skill_name, base_model, round_no, chosen, examples,
                        final_loss, promotion, task)
        # Intention: WHAT THE ROUND DID, BESIDE HOW IT WAS MADE. Andrew,
        # 2026-09-23: find "what methods caused improvement and not just what
        # improved". The round's subject already carries its method — the arm
        # (weighted or shuffled control), the task, the examples, the loss. The
        # check's result goes on the same subject, and on the ledger line, so
        # method against result is one query and not a reconstruction.
        checked = (shown or {}).get("scorecard") or {}
        if self.store is not None and checked:
            subject = f"training_round:{skill_name}:{round_no}"
            for attr in ("pass_rate", "passed_tasks", "total_tasks", "against", "better"):
                if checked.get(attr) is not None:
                    self.store.assert_fact(subject, "has", attr=attr, value=str(checked[attr]))
            self.store.assert_fact(subject, "has", attr="started_from",
                                   value=str(start.get("carry_from") or "base"))
        RoundLedger(self.state_dir).ended(skill_name, round_no, promotion,
                                          checked={k: checked.get(k) for k in
                                                   ("pass_rate", "against", "better")} if checked else None)
        # Intention: AND THE CYCLE IS TOLD WHAT HAPPENED, whatever happened —
        # so the same corpus is not handed back four hundred times, and so an
        # adapter the benchmark did not pass never becomes the next round's
        # starting weights.
        # Intention: AND WHETHER IT GOT BETTER. A round that passed more of the
        # benchmark than the model it started from is carried into the next
        # round, even before it passes all of it — so training builds on what
        # worked instead of starting over every time. See warp2/train/cycle.py.
        card = (shown or {}).get("scorecard") or {}
        # Intention: THE RECIPE HEARS WHAT THIS RUN REACHED, job by job, so the
        # next run is weighted in response (warp2/refine/recipe.py).
        planned = getattr(self, "_recipe_run", None)
        if planned and card.get("held_out"):
            from warp2.refine.recipe import Recipe
            recipe = Recipe(self.state_dir, planned["skill"])
            ran = recipe.record(planned["model"], planned["weights"], card, planned["rows"])
            if self.store is not None:
                subject = f"recipe:{planned['skill']}:{planned['model']}"
                self.store.assert_fact(subject, "has", attr="runs", value=int(ran["run"]))
                self.store.assert_fact(subject, "has", attr="reached", value=float(ran["reached"]))
                self.store.assert_fact(subject, "has", attr="rows_taken", value=int(ran["took"]["rows"]))
        from warp2.train.candidate_check import tasks_print
        stood = cycle.note(skill_name, worth["print"], promotion, adapter_path,
                           worth["weight_print"], improved=bool(card.get("better")),
                           rate=card.get("pass_rate"), bench=tasks_print(self.state_dir))
        return {**result, "skill_name": skill_name,
                "checkpoint_path": ckpt_path,
                "promotion": promotion, "shown": shown,
                "cycle": {**worth, **stood, "started_from": start},
                "finished_lost": lost,
                "arm": chosen["arm"], "round": round_no, "task": str(task),
                "original_form": {"kept": kept, "check": form.get("status")},
                "learned_weight": {"taught": learned.get("taught", 0), "said": learned.get("said", "")},
                "weights": {"most": max(chosen["weights"] or [0.0]),
                            "least": min(chosen["weights"] or [0.0]),
                            "examples": len(chosen["weights"])}}

    # -- the weighting, the round, and the record of both --------------------

    def weighing(self):
        """The thing that says what each example is worth.

        Intention: made here rather than held, because it reads the clock. A
        `Weighing` kept on the runner would age every example against the
        moment the loop started rather than the moment the round did.
        """
        from warp2.parts.blame import PartBlame
        from warp2.train.mistakes import Mistakes
        from warp2.train.weights import Weighing
        return Weighing(self.store, mistakes=Mistakes(self.store), blame=PartBlame(self.state_dir))

    def learned_weighing(self, examples: list, weighed: list, base_model: str) -> tuple:
        """Multiply the trained weigher's reading into each weight, averaging one again.

        Intention: THE AVERAGE STAYS ONE, for the same reason `Weighing.over`
        keeps it there — the weights change where learning goes, never how
        much. If the weigher cannot be built, the weights are left exactly as
        they were and the reason is returned with them.
        """
        from warp2.train.learned_weight import LearnedWeight
        from warp2.train.mistakes import Mistakes
        try:
            learned = LearnedWeight(self.state_dir, self.store, Mistakes(self.store)).over(
                examples, base_model)
        except Exception as exc:
            return weighed, {"items": [{} for _ in examples], "taught": 0,
                             "said": f"the weigher could not be built: {type(exc).__name__}: {exc}"}
        moved = [{**one, "weight": float(one["weight"]) * float(w), "learned": round(float(w), 4)}
                 for one, w in zip(weighed, learned["weights"])]
        mean = sum(one["weight"] for one in moved) / len(moved) if moved else 0.0
        if mean > 0:
            moved = [{**one, "weight": round(one["weight"] / mean, 4)} for one in moved]
        return moved, learned

    def rounds_so_far(self, skill_name: str) -> int:
        """How many training rounds this skill has had."""
        if self.store is None:
            return 0
        facts = self.store.current(subject=f"training:{skill_name}", attr="rounds")
        if not facts:
            return 0
        try:
            return max(0, int(float(facts[0]["value"])))
        except (TypeError, ValueError):
            return 0

    def note_round(self, skill_name: str, base_model: str, round_no: int,
                   chosen: dict, examples: list, final_loss, promotion: str,
                   task: str = "") -> dict:
        """Write down what this round was, so the two arms can be compared.

        Intention: ONE SUBJECT PER ROUND. The arm, the loss and whether it was
        promoted have to sit on the same thing or the comparison is a join
        nobody can do — and the whole reason for a control arm is that somebody
        will one day ask whether the weighting ever did anything.
        """
        said = {"round": int(round_no), "arm": str(chosen.get("arm") or ""),
                "skill": str(skill_name), "model": str(base_model),
                "task": str(task), "examples": len(chosen.get("weights") or ()),
                "loss": "" if final_loss is None else str(final_loss),
                "promotion": str(promotion), "at": now_iso()}
        if self.store is None:
            return said
        subject = f"training_round:{skill_name}:{round_no}"
        for attr, value in said.items():
            self.store.assert_fact(subject, "has", attr=attr, value=str(value))
        self.store.assert_fact(f"training:{skill_name}", "has", attr="rounds",
                               value=str(int(round_no)))
        self.store.assert_fact(f"training:{skill_name}", "has", attr="arm",
                               value=str(chosen.get("arm") or ""))
        # Intention: AND EVERY EXAMPLE REMEMBERS IT WAS TAUGHT. This is what
        # `Weighing.by_teaching` reads: an example that has been in every round
        # so far and has not fixed the problem is not the one that is going to,
        # and leaving it at full weight is how a loop spends a hundred rounds
        # re-teaching what it already knows.
        self.note_taught(examples)
        return said

    def note_taught(self, examples: list) -> int:
        """Count one more round of teaching against each example's files.

        Intention: THE EXAMPLES, NOT THE WEIGHTS. `Weighing.over` hands back
        what each example is worth and the readings behind it — it does not
        hand back the example, so counting teaching off that list would count
        nothing at all, silently, for ever, and `by_teaching` would be a factor
        that is always exactly one.
        """
        from warp2.train.weights import TAUGHT
        if self.store is None:
            return 0
        seen = set()
        for one in (examples or ()):
            for path in (str((one or {}).get("artifact") or ""),
                         str((one or {}).get("test") or "")):
                if path:
                    seen.add(path)
        for path in sorted(seen):
            facts = self.store.current(subject=path, attr=TAUGHT)
            try:
                been = int(float(facts[0]["value"])) if facts else 0
            except (TypeError, ValueError):
                been = 0
            self.store.assert_fact(path, "has", attr=TAUGHT, value=str(been + 1))
        return len(seen)

    def refined(self, skill_name: str, examples: list, base_model: str = "") -> list:
        """The examples as the last refinement of this skill's data left them (warp2/refine/).

        Intention: ONLY A REFINEMENT THAT PROVED ITSELF IS USED (Andrew,
        2026-09-23: train on the weighted groups, compress the rest, get rid of
        what trains the wrong way). A refinement whose block beat a random
        block of the same size on held-out rows decides: rows in groups that
        trained the wrong way are dropped, rows that made no difference are
        left out (they are kept compressed), and each kept row carries its
        group's weight as `refined_weight` (read by warp2/train/weights.py).
        Rows that made no difference are left out only when the block alone
        reaches the level all the rows do (`block_is_enough`). One that did
        not beat chance changes nothing.
        """
        from warp2.refine.block import BlockFiles
        from warp2.refine.rows import row_id
        self._recipe_run = None
        block = BlockFiles(self.state_dir, f"work:{skill_name}")
        if float(block.manifest().get("gain") or 0.0) <= 0.0:
            return examples
        weights, removed = block.weights(), block.removed()
        enough = bool(block.manifest().get("block_is_enough"))
        # Intention: AND THE RECIPE'S WEIGHTS FOR THIS RUN (warp2/refine/recipe.py):
        # run one follows the refinery's groups; every run after is weighted by
        # what the runs before it reached, group by group, until the recipe's
        # runs are made or its target reached.
        from warp2.refine.recipe import Recipe
        recipe, where = Recipe(self.state_dir, skill_name), block.groups()
        planned = {}
        if base_model and not recipe.done(base_model):
            first: dict = {}
            for key, weight in weights.items():
                first.setdefault(where.get(key, ""), []).append(weight)
            first = {g: sum(v) / len(v) for g, v in first.items()}
            for key, group in where.items():
                first.setdefault(group, 1.0)
            planned = recipe.weights(base_model, first)
        out = []
        for example in examples:
            key = row_id(str(example.get("instruction") or example.get("response") or ""))
            if key in removed:
                continue
            group = where.get(key, "")
            if planned and group in planned and (key in weights or not enough):
                out.append(dict(example, refined_weight=planned[group], refined_group=group))
            elif key in weights:
                out.append(dict(example, refined_weight=weights[key], refined_group=group))
            elif not enough:
                # Intention: the block alone teaches less than everything, so
                # the rows that made no difference still train, at weight one.
                out.append(example)
        self._recipe_run = {"skill": skill_name, "model": base_model, "weights": planned,
                            "rows": len(out)} if planned else None
        # Intention: a refinement that would leave nothing to train on is not
        # followed — it was made on other rows than these.
        return out or examples

    def bar_for(self, start: dict, base_model: str):
        """The pass rate a new round must beat: the carried adapter's, on THIS benchmark.

        Intention: A BAR FROM ANOTHER BENCHMARK IS NO BAR. When the carried
        rate was measured on an older version of the benchmark (or its version
        was never kept — the method check of 2026-09-23 carried round 19 at
        0.36 on v3), the carried adapter is measured again on this one, once;
        CandidateCheck.measured keeps it. None (no carry) means "beat the base".
        """
        if not start.get("carry_from"):
            return start.get("carried_rate")
        from warp2.train.candidate_check import CandidateCheck, tasks_print
        if start.get("carried_bench") == tasks_print(self.state_dir) and start.get("carried_rate") is not None:
            return start.get("carried_rate")
        return CandidateCheck(self.state_dir).measured(base_model, start["carry_from"]).get("pass_rate")

    def graduated(self, base_model: str, final_loss, result, prove, against=None, rival: str = "") -> tuple:
        """Whether this model has shown it can do the work.

        Intention: Andrew, 2026-09-12 — "It should only graduate when it can do
        the work." Loss is a precondition and never the answer: a run that
        diverged is not worth benchmarking, and a run that converged has proved
        only that it can fit what it was shown. What earns the roster is doing
        jobs it was not trained on, judged by the same gate that judges
        everything else.

        NOTHING TO CHECK WITH IS A NO. It would be easy to read "no prover" as
        "carry on as before", and that is exactly the reading that let sixteen
        rounds promote on a training loss. A model nobody could test has not
        shown anything.
        """
        if str(result.get("status")) != "completed":
            return "not_promoted", {"why": "the training run did not complete"}
        if final_loss is None:
            return "not_promoted", {"why": "the run reported no training loss"}
        if float(final_loss) > float(NEGATIVE_LOSS_CEILING):
            return "not_promoted", {"why": f"training loss {final_loss} is over the "
                                           f"{float(NEGATIVE_LOSS_CEILING)} ceiling, "
                                           f"so the run is not worth testing"}
        if prove is None:
            return "not_promoted", {"why": "nothing here could check whether it can "
                                           "do the work, so it has not shown that it can"}
        # Intention: THE MODEL THIS ROUND MADE, NOT ONE WITH A SIMILAR NAME.
        # Measured 2026-09-23: 26 rounds were each judged by asking the fleet
        # for "qwen3-1.7b" — no such roster name, so every round scored 0 —
        # and then by an alias that reached Ollama's untrained qwen3:1.7b. The
        # adapter the round wrote is handed to the check, which loads it on
        # the base weights in a process of its own (warp2/train/candidate_check.py).
        adapter = str(result.get("adapter_path") or "")
        try:
            try:
                card = prove(base_model, adapter=adapter, against=against, rival=rival)
            except TypeError:
                try:
                    card = prove(base_model, adapter=adapter, against=against)
                except TypeError:
                    card = prove(base_model)
        except Exception as exc:
            return "not_promoted", {"why": f"the check could not be run: "
                                           f"{type(exc).__name__}: {exc}"}
        card = card if isinstance(card, dict) else {}
        try:
            rate = float(card.get("pass_rate"))
        except (TypeError, ValueError):
            return "not_promoted", {"why": "the check came back without a pass rate",
                                    "scorecard": card}
        passed, total = card.get("passed_tasks"), card.get("total_tasks")
        # Intention (Andrew, 2026-10-18, build log 327): THE BEST SO FAR IS
        # USED. "We switched from a schema where it was proving them all to a
        # schema where it just used the best ones that it had." The fixed bar
        # (GRADUATE_AT, all of the benchmark) promoted nothing in 45 rounds,
        # while round 2 did 0.53 against the 0.47 of what it would replace.
        # So a round is promoted when it did more benchmark jobs than the
        # model it replaces (the carried adapter, measured on this benchmark,
        # or the base) — the same comparison that decides what is carried. A
        # later round that does better replaces it the same way.
        # Intention (Andrew, 2026-11-09 21:46: "let's get all that in there"; BUILD_LOG 1488): JUDGED JOB BY JOB WHEN
        # IT CAN BE. Measured that day: 47 rounds, none promoted, each judged by two whole-benchmark rates on 53
        # points where chance alone moves a rate about 7 points. With both models' answers to the same jobs on
        # record, the round is promoted when its mean per-job gain stands above nought by more than its own standard
        # error (warp2/train/paired.py), and not otherwise - whatever the two rates say.
        found = card.get("paired") or {}
        if found.get("se") is not None:
            words = (f"job by job against {found.get('rival', 'what it replaces')}: {found['mean']:+.3f} points a job "
                     f"over {found['jobs']} jobs, give or take {found['se']:.3f} "
                     f"({found.get('wins', 0)} better, {found.get('losses', 0)} worse)")
            shown = {"pass_rate": rate, "against": card.get("against", against), "paired": found, "scorecard": card}
            if found.get("better"):
                return "promoted", {"why": f"it did {passed} of {total} benchmark jobs; {words} - the best so far",
                                    **shown}
            # Intention: AND HOW MANY JOBS WOULD TELL. A gain this size, with the spread these jobs showed, stands
            # clear of its error on that many jobs - so a benchmark too small to judge says so, in jobs.
            from warp2.train.paired import jobs_needed
            more = jobs_needed(found, abs(float(found["mean"])))
            tell = f"; a gain this size would take about {more} jobs to tell" if more else ""
            return "not_promoted", {"why": f"it did {passed} of {total} benchmark jobs; {words} - not clear of "
                                           f"chance{tell}", "jobs_to_tell": more, **shown}
        against = card.get("against", against)
        try:
            beaten = float(against)
        except (TypeError, ValueError):
            return "not_promoted", {"why": f"it did {passed} of {total} benchmark jobs, but "
                                           "nothing measured what it would replace, so it "
                                           "has not shown it is the best so far",
                                    "pass_rate": rate, "scorecard": card}
        if rate <= beaten:
            return "not_promoted", {"why": f"it did {passed} of {total} benchmark jobs "
                                           f"({rate:.0%}); what it would replace did {beaten:.0%}",
                                    "pass_rate": rate, "against": beaten, "scorecard": card}
        return "promoted", {"why": f"it did {passed} of {total} benchmark jobs ({rate:.0%}), more "
                                   f"than the {beaten:.0%} of what it replaces — the best so far",
                            "pass_rate": rate, "against": beaten, "scorecard": card}

    def promote(self, skill_name: str, base_model: str, adapter_path: str) -> None:
        """Graduate a model: the store says so, and the roster uses it.

        Intention: lifted out of `run_training` whole, so a round finished
        after a stop (`finish_lost`) graduates exactly the same way. Andrew,
        2026-09-12: "if it promotes something it should use it."
        """
        if self.store is not None:
            model_subj = f"model:{base_model}"
            self.store.assert_fact(model_subj, "has", attr="status", value="graduated")
            self.store.assert_fact(model_subj, "has", attr="adapter_path", value=str(adapter_path))
            self.store.assert_fact(model_subj, "has", attr="graduated_at", value=now_iso())
            self.store.assert_fact(model_subj, "supports", f"skill:{skill_name}")
            self.store.assert_fact(model_subj, "supports", "capability:local_inference")
            self.store.assert_fact(model_subj, "derives", f"training:{skill_name}")
        # Promote model in models.json so it is immediately active.
        # Intention (2026-10-09, check A7): and say when it could not be — a
        # graduation nothing uses is written down as that, not as a success.
        used = self._promote_in_roster(base_model, adapter_path, skill_name)
        if self.store is not None:
            self.store.assert_fact(f"model:{base_model}", "has", attr="in_roster",
                                   value="yes" if used else "no: no roster entry is this model")

    def finish_lost(self, skill_name: str, base_model: str, prove) -> dict:
        """Finish the newest round the warp stopped in the middle of, from the adapter it saved.

        Intention: MEASURED 2026-09-24 — round 28 trained, its check ran, and
        the warp stopped before the round was written down, so what it made
        was never used and the next start began again from the old weights.
        Here that round is judged exactly as a round that ended is (the same
        `graduated`, against where training stands now), written down as
        ended, and carried if it beat that. Every other unfinished start is
        written down as lost (warp2/train/lost_rounds.py). {} when there is
        nothing to finish.
        """
        from warp2.train.candidate_check import tasks_print
        from warp2.train.cycle import Cycle
        from warp2.train.lost_rounds import LostRounds
        from warp2.train.round_ledger import RoundLedger
        found = LostRounds(self.state_dir).next_to_finish(skill_name)
        if not found:
            return {}
        row, adapter = found["row"], found["adapter"]
        model = str(row.get("model") or base_model)
        round_no = int(row.get("round") or 0)
        cycle = Cycle(self.store)
        start = cycle.start_from(skill_name, model)
        promotion, shown = self.graduated(model, found["loss"],
                                          {"status": "completed", "adapter_path": adapter},
                                          prove, against=self.bar_for(start, model),
                                          rival=str(start.get("carry_from") or ""))
        card = (shown or {}).get("scorecard") or {}
        if promotion == "promoted":
            self.promote(skill_name, model, adapter)
        carried = (promotion == "promoted" or bool(card.get("better")))
        if carried:
            cycle.carry_on(skill_name, adapter, card.get("pass_rate"), tasks_print(self.state_dir))
        said = ("the warp stopped before this round ended; finished from the adapter "
                "it saved" + ("; carried" if carried else ""))
        checked = {k: card.get(k) for k in ("pass_rate", "against", "better")} if card else None
        RoundLedger(self.state_dir).ended(skill_name, round_no, promotion, checked=checked,
                                          started_at=str(row.get("at") or ""), said=said)
        if self.store is not None:
            subject = f"training_round:{skill_name}:{round_no}"
            for attr, value in (("arm", row.get("arm")), ("promotion", promotion),
                                ("adapter_path", adapter), ("finished_after_stop", "yes"),
                                ("started_from", start.get("carry_from") or "base"),
                                *((k, card.get(k)) for k in ("pass_rate", "against", "better"))):
                if value is not None:
                    self.store.assert_fact(subject, "has", attr=attr, value=str(value))
            # Intention: AND THE ROUND IS COUNTED, so the next one has a number
            # of its own instead of reusing this one's.
            if round_no > self.rounds_so_far(skill_name):
                self.store.assert_fact(f"training:{skill_name}", "has", attr="rounds",
                                       value=str(round_no))
        return {"round": round_no, "adapter": adapter, "promotion": promotion,
                "checked": checked, "carried": carried, "why": (shown or {}).get("why", "")}

    def _promote_in_roster(self, base_model: str, ckpt_path: str, skill_name: str) -> bool:
        """Promote a graduated local model in models.json so it is enlisted in Fleet."""
        import json
        roots = []
        if self.store is not None:
            roots = self.store.current(subject="warp2:root", attr="path")
        root_path = Path(roots[0]["value"]) if roots else self.state_dir.parent
        roster_path = root_path / "models.json"
        if not roster_path.is_file():
            return False

        try:
            with open(roster_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            models = data.get("models", [])
            modified = False
            for m in models:
                if same_model(m.get("name"), base_model) or (
                        m.get("trainable") and same_model(m.get("base_model"), base_model)):
                    m["enabled"] = True
                    m["adapter_path"] = str(ckpt_path)
                    m.pop("disabled_reason", None)
                    m["status"] = "graduated"
                    m["graduated_at"] = now_iso()
                    modified = True

            if modified:
                from warp2.util import atomic_write_bytes
                atomic_write_bytes(roster_path, json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8"))
                return True
        except Exception as exc:
            noted("warp2/train/runner.py:TrainingRunner._promote_in_roster", exc)
        return False

    def _examples(self):
        """Intention: the verified examples a training round would use, and why it cannot run.

        Returns (examples, reason); the reason is empty only when there is a store,
        a workspace root and enough proven prompt/proof pairs.
        """
        from warp2.models.harvest import LEAST_PROVEN
        from warp2.train.dataset import GroundTruthSynthesizer
        if self.store is None:
            return [], "Verified skill dataset binding requires a store"
        roots = self.store.current(subject="warp2:root", attr="path")
        if not roots:
            return [], "Verified skill dataset binding requires the workspace root"
        examples = GroundTruthSynthesizer(roots[0]["value"], self.state_dir,
                                           store=self.store).extract_examples()
        if len(examples) < max(2, int(LEAST_PROVEN)):
            return examples, (f"Verified skill dataset binding has {len(examples)} current "
                              f"prompt/proof pairs; requires {max(2, int(LEAST_PROVEN))}")
        return examples, ""
