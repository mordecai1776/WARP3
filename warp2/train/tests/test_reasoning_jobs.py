# WARP2/warp2/train/tests/test_reasoning_jobs.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_reasoning_jobs.py
#  Used by   : pytest.
#  Uses      : warp2/train/reasoning_jobs.py, warp2/train/held_out.py.
#  Description:
#    Every logic and maths job can be passed (a right answer earns both
#    points), a wrong answer loses the second point, no file loses both, and
#    the jobs are part of the held-out bench and its print.
#  User intention (Andrew, 2026-10-08): logic and maths jobs in the check.
# ============================================================================
from __future__ import annotations

from warp2.train.held_out import HeldOutBench, jobs_print
from warp2.train.reasoning_jobs import REASONING_JOBS, ReasoningBench, names

RIGHT = {
    "gcd": "import math\ndef gcd(a, b):\n    return math.gcd(a, b)\n",
    "is_prime": "def is_prime(n):\n    return n > 1 and all(n % d for d in range(2, int(n ** 0.5) + 1))\n",
    "primes_up_to": "def primes_up_to(n):\n    return [p for p in range(2, n + 1) if all(p % d for d in range(2, int(p ** 0.5) + 1))]\n",
    "factorize": ("def factorize(n):\n    out, d = [], 2\n    while d * d <= n:\n        while n % d == 0:\n"
                  "            out.append(d)\n            n //= d\n        d += 1\n    return out + ([n] if n > 1 else [])\n"),
    "power_mod": "def power_mod(b, e, m):\n    return pow(b, e, m)\n",
    "binomial": "import math\ndef binomial(n, k):\n    return math.comb(n, k) if 0 <= k <= n else 0\n",
    "isqrt": "import math\ndef isqrt(n):\n    return math.isqrt(n)\n",
    "crt": ("import math\ndef crt(rs, ms):\n    m = math.prod(ms)\n"
            "    return sum(r * (m // q) * pow(m // q, -1, q) for r, q in zip(rs, ms)) % m\n"),
    "solve_linear": ("from fractions import Fraction\ndef solve_linear(a, b):\n    n = len(a)\n"
                     "    rows = [[Fraction(x) for x in r] + [Fraction(v)] for r, v in zip(a, b)]\n"
                     "    for c in range(n):\n        p = next(r for r in range(c, n) if rows[r][c] != 0)\n"
                     "        rows[c], rows[p] = rows[p], rows[c]\n        for r in range(n):\n"
                     "            if r != c and rows[r][c]:\n                f = rows[r][c] / rows[c][c]\n"
                     "                rows[r] = [x - f * y for x, y in zip(rows[r], rows[c])]\n"
                     "    return [rows[i][n] / rows[i][i] for i in range(n)]\n"),
    "satisfiable": ("import itertools\ndef satisfiable(clauses):\n    vs = sorted({abs(l) for c in clauses for l in c})\n"
                    "    for bits in itertools.product([True, False], repeat=len(vs)):\n        s = dict(zip(vs, bits))\n"
                    "        if all(any(s[abs(l)] == (l > 0) for l in c) for c in clauses):\n            return s\n    return None\n"),
    "is_tautology": ("import itertools\ndef is_tautology(f, names):\n"
                     "    return all(f(dict(zip(names, bits))) for bits in itertools.product([True, False], repeat=len(names)))\n"),
    "forward_chain": ("def forward_chain(facts, rules):\n    known = set(facts)\n    changed = True\n    while changed:\n"
                      "        changed = False\n        for ps, c in rules:\n            if set(ps) <= known and c not in known:\n"
                      "                known.add(c)\n                changed = True\n    return known\n"),
    "color_graph": ("def color_graph(nb, colors):\n    nodes = list(nb)\n    def go(i, got):\n        if i == len(nodes):\n"
                    "            return dict(got)\n        for c in colors:\n            if all(got.get(m) != c for m in nb[nodes[i]]):\n"
                    "                got[nodes[i]] = c\n                r = go(i + 1, got)\n                if r:\n                    return r\n"
                    "                del got[nodes[i]]\n        return None\n    return go(0, {})\n"),
}


def _bench(tmp_path):
    """Intention: a held-out bench on an empty tree, so only the reasoning jobs matter."""
    return HeldOutBench(tmp_path, tmp_path / "state")


def _asker(code_for):
    """Intention: a model that answers every job with the code chosen for its function."""
    def ask(prompt):
        job = next(j for j in REASONING_JOBS if j["ask"] in prompt)
        return f"# path: answer.py\n{code_for(job['function'])}"
    return ask


def test_every_job_can_be_passed(tmp_path):
    """Intention: a right answer earns both points on every job — no job is impossible."""
    assert set(RIGHT) == {job["function"] for job in REASONING_JOBS}
    got = ReasoningBench(_bench(tmp_path)).run(_asker(RIGHT.get))
    failed = [r for r in got["results"] if not r["test_passed"]]
    assert not failed, failed
    assert got["points"] == got["most"] == 2 * len(REASONING_JOBS)


def test_a_wrong_answer_loads_but_is_not_right(tmp_path):
    """Intention: the first point for a file that loads, the second only for the known results."""
    wrong = lambda name: f"def {name}(*args, **kwargs):\n    return 0\n"
    got = ReasoningBench(_bench(tmp_path)).run(_asker(wrong))
    assert all(r["gate_passed"] and not r["test_passed"] for r in got["results"])


def test_no_file_scores_nothing(tmp_path):
    """Intention: an empty answer earns no point."""
    got = ReasoningBench(_bench(tmp_path)).run(lambda prompt: "")
    assert got["points"] == 0


def test_the_jobs_are_in_the_bench_and_its_print(tmp_path):
    """Intention: the bench runs them, and a changed set of jobs is a new benchmark."""
    got = _bench(tmp_path).run(_asker(RIGHT.get))
    assert got["reasoning"]["points"] == got["reasoning"]["most"] == 2 * len(REASONING_JOBS)
    assert got["jobs"] == len(REASONING_JOBS)
    assert jobs_print(tmp_path / "state") != ""
    assert len(names()) == len(REASONING_JOBS)
