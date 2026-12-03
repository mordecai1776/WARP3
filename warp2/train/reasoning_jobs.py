# WARP3/warp2/train/reasoning_jobs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/reasoning_jobs.py
#  Used by   : warp2/train/held_out.py (HeldOutBench.run adds these jobs;
#              jobs_print names them), warp2/train/tests/test_reasoning_jobs.py.
#  Uses      : warp2/record/children.py (run_watched — the written code runs in
#              a child of its own), warp2/record/bytecode.py (honest_cache);
#              stdlib json, os, sys, tempfile, textwrap, pathlib.
#  Description:
#    Logic and maths jobs for the training check, each checked exactly. A job
#    asks for one small function (gcd, a prime test, a SAT solver, forward
#    chaining ...). The answer is written to answer.py in a folder of its own
#    and run against a fixed set of known results in a child process. Two
#    points a job, like the others: one when the file loads and has the
#    function, one when every known result comes out right. Known results
#    never move, so a round that gets better at reasoning shows it here.
#  User intention (Andrew, 2026-10-08): "the training in logic math and known
#    results will dig it out of them and not allow it to be too wrong for too
#    long" — and "the rest seem fine go ahead", on adding logic and maths jobs
#    to the check so it has more points to see small gains with.
# ============================================================================
from __future__ import annotations

import os
import sys
import tempfile
import textwrap
from pathlib import Path

# Intention: how long one job's checks may run. Every check here is small; a
# function that has not answered in this long has a loop that does not end.
CHECK_SECONDS = 60.0

# Intention: what every job says about how to write the answer.
RULES = ("Write the whole file answer.py in Python. Use the standard library only; "
         "no input, no printing, no files, no network.")

# Intention: THE JOBS. Each one: an id, what is asked, the function's name, and
# the checks — Python run against `answer` (the model's module) that must all
# hold. The checks compare against a second, independent way of getting each
# answer, or against fixed known results.
REASONING_JOBS: list = [
    {"id": "math:gcd", "function": "gcd",
     "ask": "Write gcd(a, b): the greatest common divisor of two non-negative whole numbers (gcd(0, 0) is 0).",
     "check": """
import math
for a in range(0, 60):
    for b in range(0, 60):
        assert answer.gcd(a, b) == math.gcd(a, b), (a, b)
"""},
    {"id": "math:is_prime", "function": "is_prime",
     "ask": "Write is_prime(n): True when the whole number n is prime, else False (0, 1 and negatives are not prime).",
     "check": """
def slow(n):
    return n > 1 and all(n % d for d in range(2, n))
for n in range(-5, 400):
    assert answer.is_prime(n) == slow(n), n
"""},
    {"id": "math:primes_up_to", "function": "primes_up_to",
     "ask": "Write primes_up_to(n): the list of all primes p with 2 <= p <= n, smallest first.",
     "check": """
def slow(n):
    return [p for p in range(2, n + 1) if all(p % d for d in range(2, p))]
for n in (0, 1, 2, 3, 10, 97, 100, 500):
    assert list(answer.primes_up_to(n)) == slow(n), n
"""},
    {"id": "math:factorize", "function": "factorize",
     "ask": "Write factorize(n): the prime factors of the whole number n >= 2 as a list, smallest first, with repeats (12 gives [2, 2, 3]).",
     "check": """
import math
for n in range(2, 1500):
    got = list(answer.factorize(n))
    assert got == sorted(got) and math.prod(got) == n, n
    assert all(p > 1 and all(p % d for d in range(2, p)) for p in got), n
"""},
    {"id": "math:power_mod", "function": "power_mod",
     "ask": "Write power_mod(base, exponent, modulus): base to the power exponent, modulo modulus, for whole numbers with exponent >= 0 and modulus >= 1.",
     "check": """
for b in range(0, 15):
    for e in range(0, 40):
        for m in range(1, 20):
            assert answer.power_mod(b, e, m) == pow(b, e, m), (b, e, m)
assert answer.power_mod(7, 10**18, 1000000007) == pow(7, 10**18, 1000000007)
"""},
    {"id": "math:binomial", "function": "binomial",
     "ask": "Write binomial(n, k): the number of ways to choose k things from n (0 when k < 0 or k > n).",
     "check": """
import math
for n in range(0, 40):
    for k in range(-2, 42):
        want = math.comb(n, k) if 0 <= k <= n else 0
        assert answer.binomial(n, k) == want, (n, k)
"""},
    {"id": "math:isqrt", "function": "isqrt",
     "ask": "Write isqrt(n): the largest whole number r with r*r <= n, for whole numbers n >= 0, exactly (no rounding errors for big n).",
     "check": """
import math
for n in list(range(0, 3000)) + [10**30, 10**30 + 1, (10**20 + 7) ** 2 - 1]:
    assert answer.isqrt(n) == math.isqrt(n), n
"""},
    {"id": "math:crt", "function": "crt",
     "ask": "Write crt(remainders, moduli): the smallest x >= 0 with x % m == r for every pair, where the moduli are pairwise coprime.",
     "check": """
import math
mods = (3, 5, 7)
for x in range(0, 105):
    assert answer.crt([x % m for m in mods], list(mods)) == x, x
assert answer.crt([1, 2, 3, 4], [5, 7, 9, 11]) == 1731
"""},
    {"id": "math:solve_linear", "function": "solve_linear",
     "ask": "Write solve_linear(a, b): the solution x of the square system a x = b (a is a list of rows, b a list), as a list of numbers. The system always has one solution.",
     "check": """
cases = [([[2, 1, -1], [-3, -1, 2], [-2, 1, 2]], [8, -11, -3], [2, 3, -1]),
         ([[1, 2], [3, 4]], [5, 6], [-4, 4.5]),
         ([[0, 1], [1, 0]], [7, 9], [9, 7])]
for a, b, want in cases:
    got = [float(v) for v in answer.solve_linear([row[:] for row in a], b[:])]
    assert all(abs(g - w) < 1e-9 for g, w in zip(got, want)) and len(got) == len(want), (a, got)
"""},
    {"id": "logic:satisfiable", "function": "satisfiable",
     "ask": ("Write satisfiable(clauses): clauses are lists of non-zero whole numbers in CNF (3 means x3, -3 means not x3). "
             "Return a dict {variable: True/False} that makes every clause true, or None when no such assignment exists."),
     "check": """
def holds(clauses, got):
    return all(any(got.get(abs(l), False) == (l > 0) for l in c) for c in clauses)
sat = [[[1, 2], [-1, 3], [-2, -3], [1, -3]], [[1], [-2], [2, 3]], [[1, 2, 3]]]
for clauses in sat:
    got = answer.satisfiable(clauses)
    assert got is not None and holds(clauses, got), clauses
unsat = [[[1], [-1]], [[1, 2], [-1, 2], [1, -2], [-1, -2]]]
for clauses in unsat:
    assert answer.satisfiable(clauses) is None, clauses
"""},
    {"id": "logic:is_tautology", "function": "is_tautology",
     "ask": ("Write is_tautology(formula, variables): formula is a function taking a dict {name: True/False}; "
             "return True when it is true for every assignment of the named variables, else False."),
     "check": """
v = ["p", "q"]
assert answer.is_tautology(lambda s: s["p"] or not s["p"], ["p"]) is True
assert answer.is_tautology(lambda s: (not (s["p"] and s["q"])) == ((not s["p"]) or (not s["q"])), v) is True
assert answer.is_tautology(lambda s: (not s["p"] or s["q"]) == (not s["q"] or not s["p"]), v) is False
assert answer.is_tautology(lambda s: s["p"] and s["q"], v) is False
assert answer.is_tautology(lambda s: (not s["p"] or s["q"]) == (s["q"] or not s["p"]), v) is True
"""},
    {"id": "logic:forward_chain", "function": "forward_chain",
     "ask": ("Write forward_chain(facts, rules): facts is a set of names; rules is a list of (premises, conclusion), "
             "premises a list of names. Return the set of every name that follows."),
     "check": """
rules = [(["A", "B"], "C"), (["C", "D"], "E"), (["C"], "F"), (["F"], "G")]
assert set(answer.forward_chain({"A", "B"}, rules)) == {"A", "B", "C", "F", "G"}
assert set(answer.forward_chain({"A"}, rules)) == {"A"}
assert set(answer.forward_chain({"A", "B", "D"}, rules)) == {"A", "B", "C", "D", "E", "F", "G"}
"""},
    {"id": "logic:color_graph", "function": "color_graph",
     "ask": ("Write color_graph(neighbors, colors): neighbors maps each node to the list of nodes it touches; "
             "return a dict giving every node one of the colors so that no two touching nodes share one, or None when that cannot be done."),
     "check": """
au = {"WA": ["NT", "SA"], "NT": ["WA", "SA", "Q"], "SA": ["WA", "NT", "Q", "NSW", "V"],
      "Q": ["NT", "SA", "NSW"], "NSW": ["Q", "SA", "V"], "V": ["SA", "NSW"]}
got = answer.color_graph(au, ["r", "g", "b"])
assert got is not None and set(got) == set(au)
assert all(got[a] != got[b] for a in au for b in au[a]) and set(got.values()) <= {"r", "g", "b"}
k4 = {n: [m for m in "abcd" if m != n] for n in "abcd"}
assert answer.color_graph(k4, ["r", "g", "b"]) is None
"""},
]


def instruction_of(job: dict) -> str:
    """Intention: what the model is asked — the job, the rules, and the file to give back."""
    return f"{job['ask']}\n\n{RULES}\nGive the file as:\n# path: answer.py\n<the code>"


class ReasoningBench:
    """The logic and maths jobs, each run against its known results in a child of its own."""

    def __init__(self, bench) -> None:
        """Intention: the held-out bench it belongs to — its worker reads answers, its grader keeps every fault."""
        self.bench = bench

    def _run(self, job: dict, content: str) -> tuple:
        """(loads, right, what it said): the file loads with the function; every check holds.

        Intention: the child writes LOADED once the module and its function are
        there, so a file that loads but gets answers wrong still earns its
        first point.
        """
        from warp2.record import bytecode
        from warp2.record.children import FINISHED, run_watched
        with tempfile.TemporaryDirectory(prefix="warp2_reason_") as home:
            (Path(home) / "answer.py").write_text(content, encoding="utf-8")
            script = ("import answer\n"
                      f"assert callable(getattr(answer, {job['function']!r}, None)), 'no function {job['function']}'\n"
                      "print('LOADED', flush=True)\n" + textwrap.dedent(job["check"]) + "\nprint('RIGHT', flush=True)\n")
            (Path(home) / "check.py").write_text(script, encoding="utf-8")
            with bytecode.honest_cache(dict(os.environ)) as env:
                env["PYTHONPATH"] = home
                done = run_watched([sys.executable, "check.py"], CHECK_SECONDS, cwd=home, env=env)
        said = str(done.get("said") or "")
        if done.get("how") != FINISHED:
            return "LOADED" in said, False, f"the check did not finish: {done.get('how')}"
        right = done.get("code") == 0 and "RIGHT" in said
        return "LOADED" in said, right, "" if right else said[-300:]

    def run(self, ask) -> dict:
        """Every job, scored: a point for loading with the function, a point for every known result right."""
        from warp2.train.held_out import CHAT, the_answer
        results, points = [], 0
        for job in REASONING_JOBS:
            row = {"task_id": f"reason:{job['id']}", "kind": "reasoning", "target": "answer.py"}
            issues: list = []
            try:
                answer = the_answer(ask(CHAT.format(instruction=instruction_of(job))))
                row["said"] = answer[:300]
                files = self.bench.worker.files(answer, expected_path="answer.py")
                content = files.get("answer.py") or (next(iter(files.values())) if files else "")
                loads, right, why = self._run(job, content) if content else (False, False, "no file in the answer")
                issues = [] if right else [why or "a known result came out wrong"]
                row.update(gate_passed=loads, test_passed=right, issues=issues[:3], test_said=why)
            except Exception as exc:
                issues = [f"{type(exc).__name__}: {exc}"]
                row.update(gate_passed=False, test_passed=False, issues=issues)
            self.bench._grade(row, issues)
            points += int(row["gate_passed"]) + int(row["test_passed"])
            results.append(row)
        return {"points": points, "most": 2 * len(results), "jobs": len(results), "results": results}


def names() -> list:
    """Intention: the jobs' ids, so a changed set of jobs makes a new benchmark print."""
    return [f"reason:{job['id']}" for job in REASONING_JOBS]
