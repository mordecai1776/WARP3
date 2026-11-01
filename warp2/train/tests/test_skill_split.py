# WARP2/warp2/train/tests/test_skill_split.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/train/tests/test_skill_split.py
#  Used by   : pytest.
#  Uses      : warp2/train/skills.py (prepare_skill_dataset),
#              warp2/train/held_out.py (jobs).
#  Description:
#    The held-out split stays a split by artifact when some rows carry no
#    artifact, so the held-out bench always has the proven tests it judges by.
#  User intention (Andrew, 2026-10-08): "lets just get it to a self improving
#    state." A round can only be kept when it beats the base on held-out
#    work; with no held-out work, nothing is ever kept (build log 272).
# ============================================================================
from __future__ import annotations

import hashlib
import json

from warp2.train.held_out import jobs
from warp2.train.skills import prepare_skill_dataset


def _held(artifact: str) -> bool:
    """Intention: the same rule skills.py uses, so the test names the rows it expects held."""
    return int(hashlib.sha256(artifact.encode()).hexdigest()[:8], 16) % 5 == 0


def _work_rows(count: int) -> list:
    """Intention: proven test rows, each one with its own artifact and its test."""
    return [{"kind": "test", "artifact": f"pkg/mod_{i}.py", "test": f"pkg/tests/test_mod_{i}.py",
             "instruction": f"write the test for pkg/mod_{i}.py", "response": "..."}
            for i in range(count)]


def _rows(path) -> list:
    """Intention: read one written split back."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_rows_with_no_artifact_do_not_break_the_split(tmp_path):
    """Intention: the 2026-09-27 break — tag rows with no artifact sent the split to a plain cut."""
    work = _work_rows(40)
    tags = [{"kind": "tag_form", "instruction": f"tag {i}", "response": "t"} for i in range(60)]
    skills = [{"kind": "skill", "artifact": f"skill:x:{i}", "instruction": f"s {i}", "response": "r"}
              for i in range(60)]
    prepare_skill_dataset(tmp_path, "gate_compliance", work + tags + skills)
    test = _rows(tmp_path / "gate_compliance" / "test.jsonl")
    train = _rows(tmp_path / "gate_compliance" / "train.jsonl")
    expected = {row["artifact"] for row in work if _held(row["artifact"])}
    assert expected, "the fixture must hold at least one work row"
    assert {row["artifact"] for row in test if row["kind"] == "test"} == expected
    assert not any(row["kind"] == "tag_form" for row in test)
    assert sum(row["kind"] == "tag_form" for row in train) == 60
    held_artifacts = {row["artifact"] for row in test}
    assert not any(row.get("artifact") in held_artifacts for row in train)


def test_the_held_out_bench_finds_its_jobs_in_a_mixed_corpus(tmp_path):
    """Intention: what matters is that the bench has jobs to judge by, not just that a file exists."""
    state = tmp_path / "state"
    work = _work_rows(40)
    tags = [{"kind": "tag_form", "instruction": f"tag {i}", "response": "t"} for i in range(60)]
    prepare_skill_dataset(state / "datasets", "gate_compliance", work + tags)
    found = jobs(state)
    assert len(found) == sum(_held(row["artifact"]) for row in work) > 0


def test_a_corpus_with_no_artifacts_keeps_the_plain_cut(tmp_path):
    """Intention: the old behaviour for corpora that never had artifacts is unchanged."""
    examples = [{"input": f"ctx {i}", "output": f"tok {i}"} for i in range(10)]
    manifest = prepare_skill_dataset(tmp_path, "net_tokens", examples, split_ratio=0.8)
    assert (manifest["train_count"], manifest["test_count"]) == (8, 2)


def test_a_row_nothing_can_judge_is_never_held_out(tmp_path):
    """Intention: found 2026-10-09 (check A10). Rows with an artifact but no
    test that hashed into the held-out fifth were neither trained nor judged;
    about one logic or maths proof in five went nowhere. Every row of an
    artifact the bench judges still stays out together."""
    import json
    from warp2.train.skills import prepare_skill_dataset
    rows = [{"instruction": f"prove {i}", "response": "ok", "artifact": f"proof:{i}", "kind": "kg_logic"}
            for i in range(40)]
    judged = [{"instruction": f"test {i}", "response": "t", "artifact": f"mod{i}.py", "test": f"test_mod{i}.py"}
              for i in range(40)]
    parts = [{"instruction": f"part {i}", "response": "p", "artifact": f"mod{i}.py", "kind": "part"}
             for i in range(40)]
    prepare_skill_dataset(tmp_path, "s", rows + judged + parts)
    test = [json.loads(l) for l in (tmp_path / "s" / "test.jsonl").read_text().splitlines() if l.strip()]
    assert not any(r.get("kind") == "kg_logic" for r in test)
    held = {r["artifact"] for r in test if r.get("test")}
    assert held and {r["artifact"] for r in test if r.get("kind") == "part"} == held
