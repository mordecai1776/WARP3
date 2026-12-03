# Pathway: projects/behemoth_eye/eye/tests/test_carry_trusts_its_own_file_by_stat.py
# Used by: pytest, CHECK_FIXES.bat.
# Uses: eye/hierarchy/carry.py, eye/save_pace.py, warp2/record/kept_file.py.
# Description: The carry is trusted without hashing hierarchy.json while its stat is unchanged, cross-checked by an
#              earned gap, and never trusted once the file is rewritten (BUILD_LOG 2216).
# User intention: Andrew, 2026-11-11: save memory in the moment, in smaller parts.
import os

from projects.behemoth_eye.eye.hierarchy import carry as carry_module
from projects.behemoth_eye.eye.hierarchy.carry import Carry
from projects.behemoth_eye.eye.save_pace import ChangedFiles
from warp2.record.kept_file import write_kept

SIDE = {"mixes": {"a": 1}, "sets": 2, "relations": [[1, 2]]}


def _save(home):
    """Intention: write hierarchy.json and its carry the way warp_eye._write_all does."""
    data = {"concepts": dict(SIDE), "actions": dict(SIDE)}
    write_kept(home / "hierarchy.json", data)
    carry = Carry(home)
    carry.read(lambda: {})
    carry.write(data, ChangedFiles._digest_of_file(home / "hierarchy.json"))


def _count_hashes(monkeypatch):
    """Intention: count each full hash of the source file."""
    calls = []
    real = ChangedFiles._digest_of_file
    monkeypatch.setattr(carry_module.ChangedFiles, "_digest_of_file",
                        staticmethod(lambda path: calls.append(path) or real(path)))
    return calls


def test_unchanged_file_is_trusted_without_hashing(tmp_path, monkeypatch):
    _save(tmp_path)
    calls = _count_hashes(monkeypatch)
    carry = Carry(tmp_path)
    before = carry.read(lambda: (_ for _ in ()).throw(AssertionError("the carry must be used")))
    assert before["concepts"]["sets"] == 2
    assert carry.how == "trusted by stat" and calls == []


def test_cross_check_comes_after_the_earned_gap_and_spaces_out(tmp_path, monkeypatch):
    _save(tmp_path)
    calls = _count_hashes(monkeypatch)
    hows = []
    for _ in range(6):
        carry = Carry(tmp_path)
        carry.read(lambda: {})
        hows.append(carry.how)
        carry.write({"concepts": dict(SIDE), "actions": dict(SIDE)},
                    ChangedFiles._digest_of_file(tmp_path / "hierarchy.json"))
    # gap 1, then 2 after one clean check, then 4 after two
    assert hows == ["trusted by stat", "checked clean", "trusted by stat", "trusted by stat", "checked clean",
                    "trusted by stat"]


def test_a_rewritten_file_is_never_trusted(tmp_path):
    _save(tmp_path)
    source = tmp_path / "hierarchy.json"
    source.write_text('{"concepts": {}, "actions": {}}', encoding="utf-8")
    seen = os.stat(source)
    os.utime(source, ns=(seen.st_atime_ns, seen.st_mtime_ns + 1_000_000))
    carry = Carry(tmp_path)
    assert carry.read(lambda: "read the source") == "read the source"
    assert carry.how == "stale"


def test_old_record_without_stat_is_hashed_then_gains_one(tmp_path):
    data = {"concepts": dict(SIDE), "actions": dict(SIDE)}
    write_kept(tmp_path / "hierarchy.json", data)
    write_kept(tmp_path / "hierarchy_carry.json",
               {"sha256": ChangedFiles._digest_of_file(tmp_path / "hierarchy.json"), "before": {"concepts": {}}})
    carry = Carry(tmp_path)
    assert carry.read(lambda: "source") == {"concepts": {}}
    assert carry.how == "hashed"
    carry.write(data, ChangedFiles._digest_of_file(tmp_path / "hierarchy.json"))
    assert Carry(tmp_path).read(lambda: "source") is not None
