# WARP3/warp2/record/tests/test_a_kept_file_is_on_disk_before_it_is_moved_in.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/record/tests/test_a_kept_file_is_on_disk_before_it_is_moved_in.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/record/kept_file.py.
#  Description:
#    BUILD_LOG 2946. A kept file's bytes are forced to the disk (fsync) before the temporary file is moved over
#    the real one. On 2026-12-14 09:56Z the machine stopped hard just after such a move, and
#    state/vault/mined/frontier.json came back as 69 zero bytes; the mining and the pieces book then stopped on it
#    at every turn. These tests watch the order of the calls: write, fsync of that same file, then the move.
#  User intention (Andrew, 2026-11-06 00:06): "Clean is nothing left behind."
# ============================================================================
from __future__ import annotations

import json
import os

from warp2.record import kept_file


def _watch(monkeypatch):
    """Intention: record every fsync and move write_kept makes, in order, and still do them."""
    calls = []
    real_fsync, real_replace = os.fsync, os.replace

    # Intention: note each flush to disk, then flush for real.
    def fsync(fd):
        calls.append(("fsync", fd))
        return real_fsync(fd)

    # Intention: note each move-in, then move for real, so the order flush-then-move can be checked.
    def replace(src, dst):
        calls.append(("replace", str(src), str(dst)))
        return real_replace(src, dst)

    monkeypatch.setattr(kept_file.os, "fsync", fsync)
    monkeypatch.setattr(kept_file.os, "replace", replace)
    return calls


def test_the_bytes_are_forced_to_disk_before_the_move(tmp_path, monkeypatch):
    """Intention: an fsync comes before the move - the old code moved without one."""
    calls = _watch(monkeypatch)
    kept_file.write_kept(tmp_path / "frontier.json", {"level": 0, "digits": 1})
    kinds = [c[0] for c in calls]
    assert "fsync" in kinds, "the bytes were never forced to the disk"
    assert kinds.index("fsync") < kinds.index("replace")


def test_the_file_is_whole_and_no_temporary_is_left(tmp_path, monkeypatch):
    """Intention: the written file reads back as what was given, and nothing is left beside it."""
    _watch(monkeypatch)
    target = tmp_path / "kept.json"
    kept_file.write_kept(target, {"a": [1, 2, 3]}, indent=1)
    assert json.loads(target.read_text(encoding="utf-8")) == {"a": [1, 2, 3]}
    assert sorted(p.name for p in tmp_path.iterdir()) == ["kept.json"]


def test_a_failed_fsync_leaves_the_old_file_untouched(tmp_path, monkeypatch):
    """Intention: when the bytes cannot be forced to disk, the move does not happen and the old file stands."""
    target = tmp_path / "kept.json"
    kept_file.write_kept(target, {"old": True})

    # Intention: a flush that fails as a lost disk would.
    def broken(fd):
        raise OSError("disk gone")

    monkeypatch.setattr(kept_file.os, "fsync", broken)
    try:
        kept_file.write_kept(target, {"new": True})
    except OSError:
        pass
    else:
        raise AssertionError("a failed fsync was not raised")
    assert json.loads(target.read_text(encoding="utf-8")) == {"old": True}
