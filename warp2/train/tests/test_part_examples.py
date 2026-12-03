# WARP3/warp2/train/tests/test_part_examples.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/train/tests/test_part_examples.py
#  Used by   : pytest.
#  Uses      : warp2/train/part_examples.py, warp2/train/held_out.py.
#  Description:
#    The proven code held to being taught part by part: one example per
#    function and method, asked in the worker's shape with its purpose and
#    connections, answered with that part alone, carrying the same proof as
#    the test, and never mistaken for a held-out job.
#  User intention (Andrew, 2026-09-23): training only on tests "is wrong".
# ============================================================================
from __future__ import annotations

import json

from warp2.train.part_examples import PartExamples

SOURCE = ('"""A holder."""\n\nLIMIT = 1\n\n\n'
          'class Holder:\n    def hold(self, n):\n        """Intention: keep the count at one or more."""\n'
          '        return max(LIMIT, n)\n\n\n'
          'def release(n):\n    """Let the count go down by one."""\n    return Holder().hold(n) - 1\n')
PROOF = {"test": "projects/a/tests/test_hold.py", "verification": "hash_bound",
         "verified_bytes": "abc:def", "verified_at": "2026-09-23"}


def test_each_part_of_proven_code_is_one_example():
    rows = PartExamples().of("projects/a/hold.py", SOURCE, PROOF)
    assert [r["part"] for r in rows] == ["Holder.hold", "release"]
    hold = rows[0]
    assert "write the part `Holder.hold` of: projects/a/hold.py" in hold["instruction"]
    assert "what it is for: keep the count at one or more." in hold["instruction"]
    assert "its first line: def hold(self, n):" in hold["instruction"]
    assert "header" not in hold["instruction"]
    assert hold["response"] == ("# path: projects/a/hold.py\ndef hold(self, n):\n"
                                '    """Intention: keep the count at one or more."""\n    return max(LIMIT, n)\n')
    assert hold["proved_by"] == PROOF["test"] and hold["verified_bytes"] == "abc:def"
    assert "used in this file by: release" not in rows[1]["instruction"]


def test_parts_are_never_read_as_held_out_jobs(tmp_path):
    """Intention: the benchmark's jobs stay the proven tests; parts sit beside them untouched."""
    from warp2.train.held_out import answer_tokens, jobs
    rows = PartExamples().of("projects/a/hold.py", SOURCE, PROOF)
    home = tmp_path / "datasets" / "gate_compliance"
    home.mkdir(parents=True)
    job = {"instruction": "write the test", "test": "projects/a/tests/test_hold.py", "kind": "test",
           "artifact": "projects/a/hold.py", "response": "x" * 30}
    rows[0]["response"] = "y" * 90000
    (home / "test.jsonl").write_text("\n".join(json.dumps(r) for r in [job] + rows) + "\n", encoding="utf-8")
    assert len(jobs(tmp_path)) == 1 and answer_tokens(tmp_path) == 512
