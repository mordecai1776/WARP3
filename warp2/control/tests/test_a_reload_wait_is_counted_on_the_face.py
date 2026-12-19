# WARP3/warp2/control/tests/test_a_reload_wait_is_counted_on_the_face.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/control/tests/test_a_reload_wait_is_counted_on_the_face.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/control/reload_wait_count.py, warp2/run.py (_Reload).
#  Description:
#    A change waiting on settled source is counted while it waits: hours waited, pass ends passed, files waiting,
#    "no cap on this wait", and a flag (only a flag) when it is longer than any wait in the record; when the reload
#    is taken the whole line is kept in reload.waits.jsonl. Fails on the old code (no count existed). BUILD_LOG 3074.
#  User intention (Andrew, 2026-10-16): the warp reloads itself when its source changes.
# ============================================================================
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from warp2.control.reload_wait_count import NO_CAP, ReloadWaitCount, face, longest_before


def _write(root: Path, name: str, text: str, age_seconds: float = 0.0) -> None:
    """Intention: one source file, written as if `age_seconds` ago."""
    path = root / "warp2" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    when = time.time() - age_seconds
    os.utime(path, (when, when))


def test_the_count_rises_per_pass_end_and_is_kept_whole_when_taken(tmp_path):
    """Intention: two pass ends add two, a card-beat look adds none, taking it keeps the line and clears the face."""
    state = tmp_path / "state"
    count = ReloadWaitCount(state)
    loaded = (("a.py", 1, 1),)
    changed = (("a.py", 2, 1), ("b.py", 3, 1))
    first = time.time() - 3 * 3600
    count.seen(first, loaded, changed, pass_end=True)
    count.seen(first, loaded, changed, pass_end=False)
    line = count.seen(first, loaded, changed, pass_end=True)
    assert line["pass_ends_passed"] == 2 and line["files"] == ["a.py", "b.py"] and line["cap"] == NO_CAP
    said = face(state)
    assert said["waiting"] and 2.9 < said["hours_waited"] < 3.1 and said["cap"] == NO_CAP
    kept = count.taken("the source changed")
    assert kept["taken_because"] == "the source changed"
    assert face(state) == {"waiting": False}
    rows = (state / "locks" / "reload.waits.jsonl").read_text(encoding="utf-8").splitlines()
    assert json.loads(rows[0])["pass_ends_passed"] == 2


def test_a_wait_longer_than_any_before_is_flagged_not_forced(tmp_path):
    """Intention: the longest wait comes from the consumed flags' words; a longer one is flagged on the face."""
    state = tmp_path / "state"
    (state / "locks").mkdir(parents=True)
    (state / "locks" / "reload.20261218-202552.consumed").write_text(
        "the source changed and has been quiet for 127 minutes, first seen 15.2 hours ago\n", encoding="utf-8")
    assert longest_before(state) == 15.2
    ReloadWaitCount(state).seen(time.time() - 16 * 3600, (), (("a.py", 1, 1),), pass_end=True)
    assert "longer than any wait before" in face(state)["flag"]


def test_the_reload_door_counts_a_waiting_change_and_keeps_it_when_taken(tmp_path):
    """Intention: warp2/run.py _Reload writes the waiting line at a pass end and keeps it when the reload is taken."""
    from warp2.run import _Reload
    root, state = tmp_path, tmp_path / "state"
    _write(root, "a.py", "x = 1\n", age_seconds=5 * 3600)
    door = _Reload(root, state)
    _write(root, "a.py", "x = 2\n")
    assert door.asked() == ""
    waiting = json.loads((state / "locks" / "reload.waiting.json").read_text(encoding="utf-8"))
    assert waiting["pass_ends_passed"] == 1 and waiting["files"] == ["a.py"]
    assert door.asked() == "the source changed"
    assert not (state / "locks" / "reload.waiting.json").exists()
    assert (state / "locks" / "reload.waits.jsonl").is_file()


def test_why_it_waits_is_only_what_a_builder_tagged_fix(tmp_path):
    """Intention (BUILD_LOG 3075, Muse 4001): a file named by a "fix:"-tagged entry is said fix; a file named only by
    an untagged entry stays not said - never guessed. Fails on the old code (no "why" existed)."""
    root = tmp_path
    (root / "docs").mkdir()
    (root / "docs" / "BUILD_LOG.md").write_text(
        "## 10 — fix: the beat stops lying (2026-12-19, Claude)\nchanged warp2/work/card_beat.py\n\n"
        "## 11 — a new face (2026-12-19, Claude)\nchanged warp2/control/status.py\n\n"
        "## 9 — fix: very old (2026-11-01, Claude)\nchanged warp2/old.py\n", encoding="utf-8")
    line = ReloadWaitCount(root / "state").seen(
        time.time() - 3600, (), (("work/card_beat.py", 1, 1), ("control/status.py", 1, 1), ("old.py", 1, 1)),
        pass_end=True)
    assert line["why"]["said_fix"] == ["work/card_beat.py"]
    assert line["why"]["not_said"] == ["control/status.py", "old.py"]
    assert line["why"]["entries"] == ["10"]
    assert face(root / "state")["why"]["said_fix"] == ["work/card_beat.py"]
