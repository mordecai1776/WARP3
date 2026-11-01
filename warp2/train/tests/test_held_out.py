# WARP2/warp2/train/tests/test_held_out.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_held_out.py
#  Used by   : pytest.
#  Uses      : warp2/train/held_out.py.
#  Description:
#    The held-out jobs come from the held-out split in a fixed order, and a job
#    earns one point for the gate and one for a written test that really runs
#    and passes against the real artifact.
#  User intention (Andrew, 2026-09-23): find "what methods caused improvement".
# ============================================================================
from __future__ import annotations

import json

from warp2.train.held_out import CHAT, HeldOutBench, jobs, jobs_print

INSTRUCTION = "write the test that shows the artifact works: pkg/adder.py"


def _tree(tmp_path):
    """Intention: one artifact, and a held-out split with one job for it."""
    root = tmp_path / "WARP2"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (root / "pkg" / "adder.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    split = root / "state" / "datasets" / "gate_compliance"
    split.mkdir(parents=True)
    (split / "test.jsonl").write_text(json.dumps({
        "artifact": "pkg/adder.py", "test": "pkg/tests/test_adder.py", "kind": "test",
        "instruction": INSTRUCTION, "response": "..."}) + "\n", encoding="utf-8")
    return root


class Gate:
    """Intention: a gate that accepts anything, so these tests are about the scoring."""

    def judge(self, action):
        return {"decided": True, "accepted": True, "issues": []}


def test_the_jobs_come_from_the_held_out_split(tmp_path):
    root = _tree(tmp_path)
    found = jobs(root / "state")
    assert [job["id"] for job in found] == ["held:test:pkg/adder.py"]
    assert jobs_print(root / "state") == jobs_print(root / "state")


def test_a_passing_test_earns_both_points_and_a_failing_one_does_not(tmp_path):
    root = _tree(tmp_path)
    asked = []
    good = ("```python\n# pkg/tests/test_adder.py\nfrom pkg.adder import add\n\n\n"
            "def test_add():\n    assert add(2, 3) == 5\n```")
    bad = good.replace("== 5", "== 6")

    def model(answer):
        def ask(prompt):
            asked.append(prompt)
            return answer
        return ask
    bench = HeldOutBench(root, root / "state", gate=Gate())
    right = bench.run(model(good))
    assert asked[0] == CHAT.format(instruction=INSTRUCTION)
    assert (right["tests"]["points"], right["tests"]["most"]) == (2, 2), right
    wrong = bench.run(model(bad))
    assert wrong["tests"]["points"] == 1 and wrong["results"][0]["test_passed"] is False


def test_thinking_is_dropped_before_the_file_is_read():
    """Intention: prose before the code must not be judged as the code."""
    from warp2.train.held_out import the_answer
    said = "<think>Okay, let's see what's needed.</think>\n```python\nx = 1\n```"
    assert the_answer(said) == "```python\nx = 1\n```"
    unclosed = "<think>I'll write it now\n```python\ny = 2\n```"
    assert the_answer(unclosed) == "```python\ny = 2\n```"


def test_answers_get_room_for_the_longest_accepted_file(tmp_path):
    """Intention: the cut is measured from what the gate accepted, never under 512."""
    from warp2.train.held_out import answer_tokens
    root = _tree(tmp_path)
    assert answer_tokens(root / "state") == 512
    split = root / "state" / "datasets" / "gate_compliance" / "test.jsonl"
    split.write_text(json.dumps({"response": "x" * 12000}) + "\n", encoding="utf-8")
    assert answer_tokens(root / "state") == 5000


def test_a_held_out_part_is_spliced_in_and_run_by_its_files_test(tmp_path):
    """Intention: the code job (2026-09-23) — write one function of a held-out
    file; the answer is spliced into a copy of the file and the file's own
    proving test runs it. The real part earns both points; a wrong one does not."""
    from warp2.train.held_out import part_jobs
    root = _tree(tmp_path)
    (root / "pkg" / "tests").mkdir()
    (root / "pkg" / "tests" / "test_adder.py").write_text(
        "from pkg.adder import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n", encoding="utf-8")
    found = part_jobs(root / "state", root)
    assert [job["part"] for job in found] == ["add"]
    bench = HeldOutBench(root, root / "state", gate=Gate())

    def answering(body):
        return lambda prompt: f"```python\n# path: pkg/adder.py\ndef add(a, b):\n    return {body}\n```"
    right = bench.run_parts(answering("a + b"))
    assert right["points"] == 2, right
    wrong = bench.run_parts(answering("a - b"))
    assert wrong["results"][0]["test_passed"] is False
    assert (root / "pkg" / "adder.py").read_text(encoding="utf-8") == "def add(a, b):\n    return a + b\n"


def test_a_rule_the_proven_answer_breaks_is_not_held_against_the_model(tmp_path):
    """Intention: grandfathered — the proven test has no header, so a written test is not refused for lacking one."""
    root = _tree(tmp_path)
    bench = HeldOutBench(root, root / "state")
    job = jobs(root / "state")[0]
    job["reference"] = "from pkg.adder import add\n\n\ndef test_add():\n    assert add(1, 1) == 2\n"
    ok, issues = bench._gate_accepts(job, "from pkg.adder import add\n\n\ndef test_add():\n    assert add(2, 3) == 5\n")
    assert ok, issues
    bad, issues = bench._gate_accepts(job, "def test_add():\n    assert True\n")
    assert not bad and issues
