# WARP2/warp2/train/held_out.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/held_out.py
#  Used by   : warp2/train/candidate_check.py (run_here — every model a training
#              round is judged by goes through these jobs as well as the three
#              fixed ones).
#  Uses      : the held-out split warp2/train/skills.py writes
#              (state/datasets/<skill>/test.jsonl — one artifact in five, chosen
#              by a hash of its path, so it is never trained on), warp2/gate/
#              guard.py (Gate), warp2/models/worker.py (Worker.files),
#              warp2/train/outputs.py (each answer graded, every fault kept),
#              warp2/record/children.py (run_watched), warp2/record/bytecode.py
#              (honest_cache), warp2/gate/grandfather.py (judged by the rules
#              the proven answer meets), warp2/train/part_examples.py (the code
#              jobs), warp2/parts/part_check.py, warp2/work/patch.py,
#              warp2/train/reasoning_jobs.py (logic and maths jobs, checked
#              exactly — added 2026-10-08)
#              (splice_function); stdlib hashlib, json, shutil, sys, tempfile,
#              textwrap, pathlib.
#  Description:
#    The warp's own benchmark: jobs made from work the gate accepted and a
#    test proved, held out from training — each held-out test to write again,
#    and one function of each held-out file to write again, spliced in and
#    run by that file's test. Each job is scored twice — does the
#    gate accept what the model wrote, and does the test it wrote actually run
#    and pass against the real artifact. Two points a job, so a round can move
#    by a small amount and still be seen to move.
#  User intention (Andrew, 2026-09-23): find "what methods caused improvement
#    and not just what improved". Measured that morning: the fixed benchmark is
#    three jobs, so every round scored 0, 1, 2 or 3 of 3, and the live and
#    control rounds could not be told apart. Absolute Zero (arXiv 2505.03335)
#    checks every task by running code; this does the same with the warp's own
#    accepted work.
# ============================================================================
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from warp2.record.swallowed import noted

SKILL = "gate_compliance"

# Intention: the prompt shape the trainer taught (warp2/train/finetune.py),
# so a trained model is asked the way it learned and the base is asked the
# same way — the only difference between the two answers is the training.
CHAT = "<|im_start|>user\n{instruction}<|im_end|>\n<|im_start|>assistant\n"

# Intention: THINKING IS NOT THE ANSWER. Measured on the first run of this
# benchmark (2026-09-23): 9 of the base model's 11 answers were refused for
# "unterminated string literal at line 2" — the model thought out loud first
# ("Okay, let's ..."), and the apostrophes in its prose were read as Python.
# What a model thinks is dropped before its file is read, for every model the
# same, so the benchmark measures the code and not the chatter before it.
_THOUGHT = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def the_answer(said: str) -> str:
    """The answer with its thinking removed. An unclosed <think> keeps only what follows its first code fence."""
    text = _THOUGHT.sub("", str(said or ""))
    if "<think>" in text.lower():
        after = text[text.lower().index("<think>"):]
        fence = after.find("```")
        text = after[fence:] if fence >= 0 else ""
    return text.strip()


def answer_tokens(state_dir, skill: str = SKILL) -> int:
    """Room to write the longest held-out answer, measured from the answers the gate accepted.

    Intention: MEASURED, NOT PICKED. The model backend stops at 512 tokens by
    default, and the accepted tests these jobs come from run to 11,700
    characters — about 3,900 tokens at the tree's 3 characters a token. A cut
    that short would score every model on where it was stopped.
    """
    from warp2.models.fleet import CHARS_PER_TOKEN
    path = Path(state_dir) / "datasets" / skill / "test.jsonl"
    longest = 0
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line) if line.strip() else {}
            # Intention: measured on the held-out jobs only; the part examples
            # beside them (warp2/train/part_examples.py) are not asked here.
            if row and row.get("kind") not in ("part", "skill"):
                longest = max(longest, len(str(row.get("response") or "")))
    except (OSError, ValueError):
        pass
    return max(512, int(longest / int(CHARS_PER_TOKEN) * 1.25))


# Intention: how long one written test may run. A test that has not finished
# in this long is not one the warp would keep either.
TEST_SECONDS = 120.0


def jobs(state_dir, skill: str = SKILL) -> list:
    """The held-out jobs: one per held-out verified example, in a fixed order."""
    path = Path(state_dir) / "datasets" / skill / "test.jsonl"
    out = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        if not line.strip():
            continue
        row = json.loads(line)
        if not row.get("instruction") or not row.get("test") or not row.get("artifact"):
            continue
        out.append({"id": f"held:{row['kind']}:{row['artifact']}", "kind": str(row["kind"]),
                    "artifact": str(row["artifact"]), "target": str(row["test"]),
                    "instruction": str(row["instruction"]),
                    # Intention: the proven answer — the rules IT meets are the
                    # rules the job is judged by (`HeldOutBench._gate_accepts`).
                    "reference": str(row.get("response") or "")})
    return sorted(out, key=lambda job: job["id"])


def part_jobs(state_dir, root, skill: str = SKILL) -> list:
    """One held-out CODE job per held-out artifact: write one of its functions, which its proving test then runs.

    Intention: THE BENCHMARK ASKS FOR CODE TOO (2026-09-23). Training now
    teaches the proven code part by part (warp2/train/part_examples.py), so
    the held-out artifacts give one part each to be written back: asked the
    same way, and proven by splicing the answer into the real file and
    running the test that proves that file. Which part is fixed by a hash of
    its place — no choosing the easy ones.
    """
    import hashlib
    from warp2.train.part_examples import PartExamples
    out = []
    for job in jobs(state_dir, skill):
        try:
            source = (Path(root) / job["artifact"]).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rows = PartExamples().of(job["artifact"], source, {"test": job["target"]})
        if not rows:
            continue
        row = min(rows, key=lambda r: hashlib.sha256(f"{job['artifact']}::{r['part']}".encode()).hexdigest())
        out.append({"id": f"held:part:{job['artifact']}::{row['part']}", "kind": "part",
                    "artifact": job["artifact"], "target": job["artifact"], "test": job["target"],
                    "part": row["part"], "instruction": row["instruction"],
                    "reference": row["response"].split("\n", 1)[1]})
    return sorted(out, key=lambda job: job["id"])


def jobs_print(state_dir, skill: str = SKILL) -> str:
    """Intention: which held-out set a score belongs to. A new set is a new score."""
    names = [job["id"] for job in jobs(state_dir, skill)]
    names += [job["id"] for job in part_jobs(state_dir, Path(state_dir).parent, skill)]
    from warp2.train.reasoning_jobs import names as reasoning_names
    names += reasoning_names()
    return hashlib.sha256("\n".join(names).encode("utf-8")).hexdigest()[:16]


class HeldOutBench:
    """Puts one model through the held-out jobs."""

    def __init__(self, root, state_dir, gate=None, skill: str = SKILL) -> None:
        """Intention: set up the root, state folder, gate and a fleet-less worker the held-out jobs are run with."""
        from warp2.gate.guard import Gate
        from warp2.models.worker import Worker
        self.root = Path(root)
        self.state_dir = Path(state_dir)
        self.gate = gate or Gate()
        self.worker = Worker(fleet=None, gate=self.gate)
        self.skill = skill
        # Intention: where each answer's grade is kept (warp2/train/outputs.py)
        # and whose answers they are; None keeps the bench as it was.
        self.outputs, self.model = None, ""

    def _grade(self, row: dict, issues: list) -> None:
        """Every answer this job drew, graded: how far it got (0, one or both points) and every fault, all of them.

        Intention: the card keeps three faults; the record keeps them all.
        """
        if self.outputs is None:
            return
        faults = list(issues or []) + ([str(row.get("test_said"))] if row.get("test_said") and not row.get("test_passed") else [])
        try:
            self.outputs.graded_pending(self.model, passed=bool(row.get("gate_passed") and row.get("test_passed")),
                                        score=(int(bool(row.get("gate_passed"))) + int(bool(row.get("test_passed")))) / 2.0,
                                        faults=faults, how="held-out check", kind=str(row.get("kind") or ""),
                                        about=str(row.get("target") or ""))
        except Exception as exc:
            noted("warp2/train/held_out.py:HeldOutBench._grade", exc)

    def _gate_accepts(self, job: dict, content: str) -> tuple:
        """The same judgement every write in the warp gets — GRANDFATHERED to its proven answer.

        Intention: A JOB IS JUDGED BY THE RULES ITS PROVEN ANSWER MEETS (Andrew,
        2026-09-23: "things should be grandfathered in"). Measured on the
        method check that day: 9 of the base model's 11 held-out misses were
        the header rule alone, which the proven answers were written before.
        A rule the reference answer breaks too is not held against the model;
        anything else still is.
        """
        from warp2.gate.contracts import contract_for
        from warp2.gate.grandfather import inherited, split
        context = {"target": job["target"], "artifact_module": Path(job["artifact"]).stem}
        contract = contract_for(job["kind"])
        if contract is None:
            return False, [f"no contract for {job['kind']}"]
        said, _let = split(contract.complaints(content, context),
                           inherited(contract, job.get("reference", ""), context))
        issues = [complaint for _name, complaint in said if complaint]
        return not issues, issues

    def _test_passes(self, job: dict, content: str) -> tuple:
        """Run the written test against the real artifact, in a folder of its own.

        Intention: THE EXECUTOR IS THE STRONG CHECK. A small model cannot judge
        its own work (arXiv 2404.17140); running it can. The test runs from a
        temporary folder with the tree importable, so it reads the real
        artifact and anything it writes lands in the temporary folder.
        """
        from warp2.record import bytecode
        from warp2.record.children import FINISHED, run_watched
        with tempfile.TemporaryDirectory(prefix="warp2_held_") as home:
            test = Path(home) / Path(job["target"]).name
            test.write_text(content, encoding="utf-8")
            roots = [str(self.root), str(self.root / Path(job["artifact"]).parent)]
            # Intention: and the project's own folder, where its packages
            # import from — measured 2026-09-23: the `spot` project's proven
            # test could never be collected here without it.
            where = Path(job["artifact"]).parts
            if where and where[0] == "projects" and len(where) > 2:
                roots.append(str(self.root / where[0] / where[1]))
            for extra in ("projects/centering_image", "projects/behemoth_eye"):
                roots.append(str(self.root / extra))
            with bytecode.honest_cache(dict(os.environ)) as env:
                env["PYTHONPATH"] = os.pathsep.join(roots + [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p])
                done = run_watched([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(test)],
                                   TEST_SECONDS, cwd=home, env=env)
        if done.get("how") != FINISHED:
            return False, f"the test did not finish: {done.get('how')}"
        code = done.get("code")
        return code == 0, "" if code == 0 else str(done.get("said") or "")[-300:]

    def _part_accepts(self, job: dict, part: str) -> tuple:
        """The rules one part can meet, on the part alone, grandfathered to the real part.

        Intention: the rules the part example was told (warp2/train/
        part_examples.py `PART_RULES`), less the one a part alone cannot
        answer — where its names come from is the file's business.
        """
        import textwrap
        from warp2.gate.contracts import contract_for
        from warp2.gate.grandfather import split
        from warp2.train.part_examples import PART_RULES
        rules = [c for c in contract_for("build").clauses
                 if c.name in PART_RULES and c.name != "names_come_from_somewhere"]
        text, reference = textwrap.dedent(part), textwrap.dedent(job.get("reference", ""))
        said = [(c.name, c.failure(text, {})) for c in rules]
        before = {c.name: c.failure(reference, {}) for c in rules}
        stand, _let = split(said, {name: why for name, why in before.items() if why})
        issues = [complaint for _name, complaint in stand if complaint]
        return not issues, issues

    def _part_test(self, job: dict, part: str) -> tuple:
        """Splice the part into a copy of its file and run the test that proves that file.

        Intention: THE EXECUTOR JUDGES THE CODE. The copy is of the file's own
        package (warp2/) or project (projects/<name>/), put first on the path,
        so the proving test imports the spliced file and everything else is the
        real tree.
        """
        import shutil
        import textwrap
        from warp2.record import bytecode
        from warp2.record.children import FINISHED, run_watched
        from warp2.work.patch import splice_function
        source = (self.root / job["artifact"]).read_text(encoding="utf-8", errors="replace")
        try:
            spliced = splice_function(source, job["part"], textwrap.dedent(part))
        except (KeyError, ValueError) as exc:
            return False, f"the part would not fit its file: {exc}"
        parts = Path(job["artifact"]).parts
        home = "/".join(parts[:2]) if parts[0] == "projects" else parts[0]
        with tempfile.TemporaryDirectory(prefix="warp2_part_") as copy:
            shutil.copytree(self.root / home, Path(copy) / home,
                            ignore=shutil.ignore_patterns("__pycache__", "tests"))
            (Path(copy) / job["artifact"]).write_text(spliced, encoding="utf-8")
            test = Path(copy) / "_run" / Path(job["test"]).name
            test.parent.mkdir()
            test.write_text((self.root / job["test"]).read_text(encoding="utf-8", errors="replace"),
                            encoding="utf-8")
            roots = [copy, str(Path(copy) / Path(job["artifact"]).parent), str(self.root),
                     str(self.root / Path(job["artifact"]).parent)]
            # Intention: a project's own folder is where its packages import
            # from (`from spot import reform`), the copy's first.
            if home.startswith("projects/"):
                roots[1:1] = [str(Path(copy) / home)]
                roots.append(str(self.root / home))
            for extra in ("projects/centering_image", "projects/behemoth_eye"):
                roots.append(str(self.root / extra))
            with bytecode.honest_cache(dict(os.environ)) as env:
                env["PYTHONPATH"] = os.pathsep.join(roots + [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p])
                done = run_watched([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(test)],
                                   TEST_SECONDS, cwd=str(test.parent), env=env)
        if done.get("how") != FINISHED:
            return False, f"the test did not finish: {done.get('how')}"
        code = done.get("code")
        return code == 0, "" if code == 0 else str(done.get("said") or "")[-300:]

    def run_parts(self, ask) -> dict:
        """Every held-out part job, scored: a point for the part's rules, a point for its file's test passing with it."""
        from warp2.parts.part_check import PartCheck
        results, points = [], 0
        for job in part_jobs(self.state_dir, self.root, self.skill):
            row = {"task_id": job["id"], "kind": "part", "target": job["artifact"]}
            try:
                answer = the_answer(ask(CHAT.format(instruction=job["instruction"])))
                row["said"] = answer[:300]
                # Intention: read the answer the way the worker reads any answer
                # (fences, a path line), then take the one part asked for.
                files = self.worker.files(answer, expected_path=job["artifact"])
                written = files.get(job["artifact"]) or (next(iter(files.values())) if files else answer)
                part = PartCheck().taken(job["part"], written)
                accepted, issues = self._part_accepts(job, part) if part else (False, ["no such part in the answer"])
                passed, why = self._part_test(job, part) if part else (False, "")
                row.update(gate_passed=accepted, test_passed=passed, issues=issues[:3], test_said=why)
            except Exception as exc:
                issues = [f"{type(exc).__name__}: {exc}"]
                row.update(gate_passed=False, test_passed=False, issues=issues)
            self._grade(row, issues)
            points += int(row["gate_passed"]) + int(row["test_passed"])
            results.append(row)
        return {"points": points, "most": 2 * len(results), "jobs": len(results), "results": results}

    def run(self, ask) -> dict:
        """Every job, scored: a point for the gate, a point for a passing test — the tests, then the code."""
        results, points = [], 0
        for job in jobs(self.state_dir, self.skill):
            row = {"task_id": job["id"], "kind": job["kind"], "target": job["target"]}
            try:
                answer = the_answer(ask(CHAT.format(instruction=job["instruction"])))
                row["said"] = answer[:300]
                files = self.worker.files(answer, expected_path=job["target"])
                content = files.get(job["target"]) or (next(iter(files.values())) if files else "")
                accepted, issues = self._gate_accepts(job, content) if content else (False, ["no file in the answer"])
                passed, why = self._test_passes(job, content) if content else (False, "")
                row.update(gate_passed=accepted, test_passed=passed, issues=issues[:3], test_said=why)
            except Exception as exc:
                issues = [f"{type(exc).__name__}: {exc}"]
                row.update(gate_passed=False, test_passed=False, issues=issues)
            self._grade(row, issues)
            points += int(row["gate_passed"]) + int(row["test_passed"])
            results.append(row)
        parts = self.run_parts(ask)
        results += parts["results"]
        points += parts["points"]
        # Intention: AND LOGIC AND MATHS, CHECKED EXACTLY (Andrew, 2026-10-08).
        # Known results never move, so a round that reasons better shows it
        # here even when the warp's own held-out work is thin.
        from warp2.train.reasoning_jobs import ReasoningBench
        reasoning = ReasoningBench(self).run(ask)
        results += reasoning["results"]
        points += reasoning["points"]
        most = 2 * len(results)
        return {"points": points, "most": most, "rate": round(points / most, 4) if most else 0.0,
                "jobs": len(results), "results": results,
                "tests": {"points": points - parts["points"] - reasoning["points"],
                          "most": most - parts["most"] - reasoning["most"]},
                "parts": {"points": parts["points"], "most": parts["most"]},
                "reasoning": {"points": reasoning["points"], "most": reasoning["most"]}}
