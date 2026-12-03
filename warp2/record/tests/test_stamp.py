# WARP3/warp2/record/tests/test_stamp.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_stamp.py
#  Used by   : pytest.
#  Uses      : warp2/record/stamp.py.
#  Description:
#    Holds the stamp to being cheap, being honest when it cannot identify the
#    code, and refusing to let two records taken under different conditions be
#    compared as if they were the same evidence.
#  User intention (Andrew):
#    WARP changed its acceptance clauses under live runs and nothing recorded
#    which set judged what. These tests are that gap, closed.
# ============================================================================
from __future__ import annotations

from warp2.record import stamp


def test_a_stamp_carries_what_was_in_force(tmp_path):
    stamps = stamp.Stamps(tmp_path, run_id="r1", model="qwen2.5-coder-7b", clauses="gate-v4")
    entry = stamps.of()
    assert entry["model"] == "qwen2.5-coder-7b"
    assert entry["clauses"] == "gate-v4"
    assert entry["run"] == "r1"
    assert entry["code"]


def test_an_action_may_say_which_model_it_actually_used(tmp_path):
    stamps = stamp.Stamps(tmp_path, run_id="r1", model="primary")
    assert stamps.of(model="fallback-9b")["model"] == "fallback-9b"
    # Intention: the override is per entry, never a mutation of the run.
    assert stamps.of()["model"] == "primary"


def test_records_from_different_clause_sets_are_not_comparable(tmp_path):
    monday = stamp.Stamps(tmp_path, run_id="r1", clauses="gate-v3").of()
    thursday = stamp.Stamps(tmp_path, run_id="r2", clauses="gate-v4").of()
    assert stamp.comparable(monday, thursday) is False
    assert stamp.differences(monday, thursday) == ["clauses"]


def test_the_difference_names_the_field_rather_than_saying_no(tmp_path):
    a = stamp.Stamps(tmp_path, run_id="r1", model="a", prompt="p1").of()
    b = stamp.Stamps(tmp_path, run_id="r2", model="b", prompt="p2").of()
    assert stamp.differences(a, b) == ["model", "prompt"]


def test_two_runs_of_the_same_code_and_settings_are_comparable(tmp_path):
    a = stamp.Stamps(tmp_path, run_id="r1", model="m", clauses="c").of()
    b = stamp.Stamps(tmp_path, run_id="r2", model="m", clauses="c").of()
    assert stamp.comparable(a, b) is True


def test_the_tree_digest_moves_when_the_code_moves(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    before = stamp.tree_digest(tmp_path)
    (tmp_path / "a.py").write_text("x = 1\ny = 2\n", encoding="utf-8")
    assert stamp.tree_digest(tmp_path) != before


def test_an_unidentifiable_revision_is_recorded_not_raised(tmp_path, monkeypatch):
    def _no_git(*_a, **_k):
        raise OSError("no git here")

    monkeypatch.setattr(stamp.subprocess, "run", _no_git)
    assert stamp.code_revision(tmp_path).startswith("tree:")
