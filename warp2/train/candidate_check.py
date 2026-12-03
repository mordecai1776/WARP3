# WARP3/warp2/train/candidate_check.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/candidate_check.py
#  Used by   : warp2/work/loop.py (Loop.prove_model, when a training round
#              hands it the adapter it just made), which warp2/train/runner.py
#              (TrainingRunner.graduated) calls after every finished round;
#              warp2/train/lost_rounds.py (a round the warp stopped in the
#              middle of, finished from the card its check kept).
#  Uses      : warp2/train/paired.py (the round's model against what it would
#              replace, job by job - BUILD_LOG 1488),
#              warp2/train/evaluator.py (BenchmarkEvaluator — the same three
#              jobs, the same worker prompt, the same gate), warp2/train/
#              held_out.py (HeldOutBench — the warp's own held-out work, two
#              points a job), warp2/gate/guard.py
#              (Gate), warp2/models/backends.py (direct_model), warp2/models/
#              still_here.py (beats while an answer is written), free_card.py
#              (the card to itself), warp2/train/
#              finetune.py (LoRATrainer._find_model_path — where the base
#              weights are), warp2/record/children.py (run_watched),
#              warp2/util.py, warp2/train/outputs.py (every answer under
#              check kept and graded); stdlib json, hashlib, sys, pathlib.
#  Description:
#    Checks the model a training round actually made: the base weights with
#    the new adapter attached, in a process of its own. Also checks the base
#    alone, once per benchmark, so every round can say whether it got better
#    than what it started from.
#  User intention (Andrew, 2026-09-23):
#    "How is the training even able to fail." Measured that morning: 26
#    training rounds, not one kept. The check after each round asked the
#    fleet for "qwen3-1.7b", which no roster entry is called, so every round
#    scored 0 of 3 with "no model named". A later alias pointed it at Ollama's
#    qwen3:1.7b — the untrained model — so no round could ever be judged on
#    what it had learned.
#    2026-09-25: "change it make it right". Measured: on 09-24 round 28's
#    check finished at 17:34 after the warp had stopped, and its card went
#    nowhere. The child now keeps its own card, so a stop cannot lose it.
# ============================================================================
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from warp2.record.swallowed import noted

MARK = "WARP2_CHECK="
BARE = "-"


class SingleModel:
    """The one model being checked, shaped like the part of a fleet the evaluator uses.

    Intention: the evaluator asks a fleet by name. Here there is exactly one
    model, so every name is that model, and nothing is recorded into the
    real fleet's standing — a candidate is not in the roster yet.
    """

    def __init__(self, name: str, ask, outputs=None) -> None:
        """Intention: keep the candidate's name, how to ask it, and where its answers are kept."""
        self.name, self._ask = str(name), ask
        # Intention: the check's answers are kept like every other model's
        # (warp2/train/outputs.py) — they were the ones thrown away.
        self.outputs = outputs

    def names(self, kind: str = "") -> list:
        """Intention: the only name there is."""
        return [self.name]

    def ask(self, name: str, prompt: str) -> str:
        """Intention: say that a job started and ended, so a silent child is a stuck one."""
        from warp2.train.held_out import the_answer
        print("WARP3_CHECK_ASK start", flush=True)
        # Intention: THE SAME READING FOR EVERY JOB. The held-out jobs dropped a
        # model's thinking before reading its file, and the three fixed jobs did
        # not — so one benchmark read two ways. Now both read the answer alone.
        said = the_answer(self._ask(prompt))
        print("WARP3_CHECK_ASK done", flush=True)
        if self.outputs is not None:
            try:
                self.outputs.keep(self.name, prompt, said, kind="check")
            except Exception as exc:
                noted("warp2/train/candidate_check.py:SingleModel.ask", exc)
        return said

    def record(self, *args, **kwargs) -> dict:
        """Intention: a candidate's attempts do not move the real fleet's scoreboard."""
        return {}

    def room_for_prompt(self, name: str) -> int:
        """Intention: nothing declared, nothing imposed — the same as an undeclared model."""
        return 0


def base_weights(state_dir, base_model: str) -> str:
    """Where the base model's weights are, from the trainer's own search."""
    from warp2.train.finetune import LoRATrainer
    found = LoRATrainer(state_dir, base_model)._find_model_path()
    return str(found) if found else ""


def tasks_print(state_dir=None) -> str:
    """Intention: which benchmark a cached base score belongs to — the fixed jobs and the
    held-out set together. A changed benchmark is a new score."""
    from warp2.train.evaluator import BENCHMARK_TASKS
    from warp2.util import canonical
    # Intention: the check's own version. v2: thinking stripped, answers given
    # room for the longest accepted file. v3: no ban on repeating tokens in
    # local models (warp2/models/backends.py), and thinking stripped on the
    # fixed jobs too. v4: each held-out job judged by the rules its proven
    # answer meets (grandfathered), and one held-out CODE part per artifact,
    # proven by its file's own test. v5 (2026-10-08): logic and maths jobs,
    # checked exactly (warp2/train/reasoning_jobs.py). A score from an older
    # version is not comparable.
    held = "v5"
    if state_dir is not None:
        from warp2.train.held_out import jobs_print
        held += jobs_print(state_dir)
    return hashlib.sha256((canonical(BENCHMARK_TASKS) + held).encode("utf-8")).hexdigest()[:16]


def run_here(state_dir: str, base_model: str, adapter: str) -> dict:
    """The child's body: load one model, put it through the benchmark, return the scorecard."""
    from warp2.gate.guard import Gate
    from warp2.models.backends import direct_model
    from warp2.train.evaluator import BenchmarkEvaluator
    path = base_weights(state_dir, base_model)
    if not path:
        return {"status": "error", "reason": f"no base weights found for {base_model}"}
    bare = adapter == BARE
    label = f"{base_model}{'' if bare else '+' + Path(adapter).name}"
    print("WARP3_CHECK_ASK loading", flush=True)
    from warp2.train.held_out import answer_tokens
    ask = direct_model(path, name=base_model, adapter_path="" if bare else adapter, bare=bare,
                       max_tokens=answer_tokens(state_dir), watched=True)
    # Intention: SAY "STILL HERE" WHILE A LONG ANSWER IS WRITTEN. The parent
    # ends this child only when it goes quiet, and one answer can take longer
    # than the quiet it allows; the beat is what lets it run to the end.
    from warp2.models.still_here import StillHere
    from warp2.record import heartbeat
    StillHere(float(heartbeat.BEAT_SECONDS), out=sys.stdout).start()
    from warp2.train.outputs import Outputs
    model = SingleModel(label, ask, outputs=Outputs.for_state(state_dir))
    gate = Gate()
    card = BenchmarkEvaluator(fleet=model, gate=gate, state_dir=state_dir).evaluate_model(label)
    # Intention: AND THE WARP'S OWN HELD-OUT WORK (warp2/train/held_out.py),
    # two points a job — the gate, and the test it wrote actually passing. The
    # three fixed jobs could only say 0-3 of 3, which is too coarse to tell one
    # training method from another.
    from warp2.train.held_out import HeldOutBench
    bench = HeldOutBench(Path(state_dir).parent, state_dir, gate=gate)
    bench.outputs, bench.model = model.outputs, label
    held = bench.run(lambda prompt: model.ask(label, prompt))
    fixed = {"pass_rate": card.get("pass_rate"), "passed_tasks": card.get("passed_tasks"),
             "total_tasks": card.get("total_tasks")}
    got = int(card.get("passed_tasks") or 0) + int(held["points"])
    most = int(card.get("total_tasks") or 0) + int(held["most"])
    return {**card, "fixed": fixed, "held_out": held,
            "points": got, "most": most,
            "pass_rate": round(got / most, 4) if most else 0.0,
            "adapter": "" if bare else adapter}


def kept_path(state_dir, base_model: str, adapter: str) -> Path:
    """Where one adapter's card on this benchmark is kept.

    Intention: ONE NAME, used by the child that writes it and by everyone who
    reads it, so the two can never look in different places.
    """
    return (Path(state_dir) / "evaluations"
            / f"check_{base_model}_{Path(adapter).name}_{tasks_print(state_dir)}.json")


def keep(state_dir, base_model: str, adapter: str, card: dict) -> None:
    """Keep a card with a pass rate; keep a failed one beside it, so why it failed can be read.

    Intention: a failed card is kept under its own name and never read back as
    a score — the next ask checks again. It is there so a person (or the next
    round) can see what went wrong, which until now was lost with the child.
    """
    if adapter == BARE:
        return
    kept = kept_path(state_dir, base_model, adapter)
    if "pass_rate" not in card:
        kept = kept.with_suffix(".failed.json")
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps(card, default=str), encoding="utf-8")


class CandidateCheck:
    """The check a training round is judged by: the trained model, against the base."""

    def __init__(self, state_dir, seconds: float = 0.0, quiet_seconds: float = 0.0) -> None:
        """Intention: keep the state folder and the time limits the check runs under."""
        self.state_dir = Path(state_dir)
        self.seconds = float(seconds)
        self.quiet_seconds = float(quiet_seconds)

    def _child(self, base_model: str, adapter: str) -> dict:
        """Intention: IN ITS OWN PROCESS. Loading a model into the loop's own
        process would hold the card for as long as the loop runs, and an out of
        memory there would take the loop down with it."""
        from warp2.models.free_card import free_the_card
        from warp2.record.children import run_watched
        from warp2.train.runner import TRAIN_QUIET_SECONDS
        # Intention: the card to itself, as for a training round (models/free_card.py).
        free_the_card()
        seconds = self.seconds
        if not seconds:
            from warp2.train.runner import TrainingRunner
            seconds = TrainingRunner(self.state_dir)._bound()
        done = run_watched([sys.executable, "-m", "warp2.train.candidate_check",
                            str(self.state_dir.resolve()), str(base_model), str(adapter)],
                           seconds=seconds,
                           quiet_seconds=float(self.quiet_seconds or TRAIN_QUIET_SECONDS),
                           # Intention (BUILD_LOG 1490): a check that is working is left to it.
                           while_working=True)
        for line in reversed(str(done.get("said") or "").splitlines()):
            if line.startswith(MARK):
                return json.loads(line[len(MARK):])
        tail = str(done.get("said") or "").strip().splitlines()[-3:]
        return {"status": "error", "reason": f"the check child ended: {done.get('how')}",
                "said": tail}

    def base(self, base_model: str) -> dict:
        """The base model's own scorecard on this benchmark, measured once and kept.

        Intention: the base does not change between rounds (training is LoRA
        only, and original_form checks that), so measuring it every round
        would be three model calls spent to learn the same thing.
        """
        home = self.state_dir / "evaluations"
        benchmark = tasks_print(self.state_dir)
        kept = home / f"base_{base_model}_{benchmark}.json"
        if kept.is_file():
            try:
                return json.loads(kept.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
        card = self._child(base_model, BARE)
        if "pass_rate" in card:
            home.mkdir(parents=True, exist_ok=True)
            kept.write_text(json.dumps(card), encoding="utf-8")
        return card

    def measured(self, base_model: str, adapter: str) -> dict:
        """One adapter's scorecard on this benchmark, measured once and kept.

        Intention: the same keeping as `base` — an adapter's weights do not
        change once saved, so its score on one benchmark is measured once.
        """
        kept = kept_path(self.state_dir, base_model, adapter)
        if kept.is_file():
            try:
                return json.loads(kept.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
        card = self._child(base_model, adapter)
        keep(self.state_dir, base_model, adapter, card)
        return card

    def __call__(self, base_model: str, adapter: str, against: float | None = None, rival: str = "") -> dict:
        """The trained model's scorecard, with how it compares.

        Intention: `against` is the pass rate of the model this round started
        from — the carried adapter's, when one was carried. With none, it is
        the base's. `better` is only true when the new model passed MORE
        benchmark jobs; a tie is not an improvement.
        """
        # Intention: MEASURED, SO A CARD THE CHILD ALREADY KEPT IS NOT PAID FOR
        # TWICE. An adapter's weights do not change once saved.
        card = dict(self.measured(base_model, adapter))
        told = against is not None
        if against is None:
            base = self.base(base_model)
            against = base.get("pass_rate")
            card["base"] = {k: base.get(k) for k in ("pass_rate", "passed_tasks", "total_tasks", "reason")}
        card["against"] = against
        try:
            card["better"] = float(card.get("pass_rate")) > float(against)
        except (TypeError, ValueError):
            card["better"] = False
        # Intention (BUILD_LOG 1488): AND JOB BY JOB, against what it would replace - the carried adapter (`rival`)
        # when there is one, else the base - on the same jobs (warp2/train/paired.py). Both cards are kept ones, so
        # this costs nothing more. `better` is then the paired answer: above nought by more than its own error.
        # A rate handed in with no adapter behind it names nothing to pair with, so the rates decide as before.
        from warp2.train.paired import paired
        other = self.measured(base_model, rival) if rival else ({} if told else self.base(base_model))
        found = paired(card, other)
        if found:
            card["paired"] = dict(found, rival=Path(rival).name if rival else "base")
            card["better"] = bool(found["better"])
        return card


def main(argv=None) -> int:
    """Intention: the child. The answer is one marked line, so the parent can find it among any output."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 3:
        print("usage: python -m warp2.train.candidate_check <state> <base_model> <adapter|->")
        return 2
    try:
        card = run_here(argv[0], argv[1], argv[2])
    except Exception as exc:
        card = {"status": "error", "reason": f"{type(exc).__name__}: {exc}"}
    # Intention: THE CHILD KEEPS ITS OWN CARD before it says it. If the warp
    # stopped while this ran, nobody is reading the line below; the kept card
    # is what the next round finds (warp2/train/lost_rounds.py).
    try:
        keep(argv[0], argv[1], argv[2], card)
    except OSError:
        pass
    print(MARK + json.dumps(card, default=str), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
