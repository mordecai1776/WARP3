# WARP3/projects/behemoth_eye/eye/tests/test_every_written_save_logs_its_parts.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_every_written_save_logs_its_parts.py
#  Used by   : pytest (CHECK_FIXES.bat).
#  Uses      : projects/behemoth_eye/eye/warp_eye.py (WarpEye),
#              projects/behemoth_eye/eye/save_phases.py (SavePhaseLog, LOG_NAME),
#              projects/behemoth_eye/eye/save_pace.py (SavePace).
#  Description:
#    Every written Eye save adds one line to save_phases.jsonl beside the
#    Eye: each part's seconds (the 2201 marks included) and their total. A
#    save that was not due adds none. Fails on the old code: the seconds
#    were kept only in memory and shown only on a train_chat receipt.
#  User intention (Andrew, 2026-11-11 21:31): "It works in chunks of time and
#    not in the moment ... even if we need to breake things into smaller
#    parts" (BUILD_LOG 1948, 2201, 2206).
# ============================================================================
from __future__ import annotations

import json

import pytest

pytest.importorskip("torch")

from projects.behemoth_eye.eye.save_pace import SavePace  # noqa: E402
from projects.behemoth_eye.eye.warp_eye import WarpEye  # noqa: E402

PARTS = {"resting", "eye_pt", "actions_built", "actions_file", "books", "hierarchy_before", "hierarchy_summary", "hierarchy", "concept_web"}


class Clock:
    """Intention: a clock the test moves by hand."""

    def __init__(self) -> None:
        """Intention: time starts at zero."""
        self.now = 0.0

    def __call__(self) -> float:
        """Intention: the current made-up time."""
        return self.now


def _lines(home) -> list:
    """Intention: the log's lines, none when there is no log."""
    path = home / "save_phases.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_a_written_save_logs_one_line_and_a_held_save_none(tmp_path):
    """Intention (BUILD_LOG 2206): the written save leaves one line naming every part; the held one adds none."""
    WarpEye.forget(tmp_path)
    warp = WarpEye.for_state(tmp_path)
    clock = Clock()
    warp.pace = SavePace(clock)
    warp.save(force=True)
    lines = _lines(warp.home)
    assert len(lines) == 1, lines
    assert set(lines[0]["seconds"]) == PARTS
    assert lines[0]["seconds"] == warp.save_phases
    assert lines[0]["total"] == pytest.approx(sum(warp.save_phases.values()), abs=0.01)
    warp.pace.cost, warp.pace.last_end = 40.0, clock.now
    clock.now = 10.0
    warp.save()
    assert warp.unsaved and len(_lines(warp.home)) == 1
    WarpEye.forget(tmp_path)


def test_a_log_that_cannot_be_written_never_fails_the_save(tmp_path):
    """Intention: the log is a measure only; a folder it cannot write in gives the reason, not an error."""
    from projects.behemoth_eye.eye.save_phases import SavePhaseLog
    log = SavePhaseLog(tmp_path / "not_there")
    assert "not_there" in log.add({"eye_pt": 1.0})
    assert SavePhaseLog(tmp_path).add({"eye_pt": 1.0, "books": 0.5}) == ""
    assert _lines(tmp_path)[0]["total"] == 1.5


def test_the_line_names_how_the_carry_read(tmp_path):
    """Intention (BUILD_LOG 2219; Codex 583 via Muse 2273): each written save's line carries the hierarchy carry's
    "how" and its learned "clean"/"since" beside "hierarchy_before"; the second save on an untouched file is
    trusted by its stat. Fails on the old code: the line had no "carry"."""
    WarpEye.forget(tmp_path)
    warp = WarpEye.for_state(tmp_path)
    clock = Clock()
    warp.pace = SavePace(clock)
    warp.save(force=True)
    warp.save(force=True)
    lines = _lines(warp.home)
    assert len(lines) == 2, lines
    for line in lines:
        assert set(line["carry"]) == {"how", "clean", "since"}, line
        assert line["carry"]["how"] in {"no record", "trusted by stat", "checked clean", "hashed", "missed",
                                        "stale", "kept", "waited_delta"}
    assert lines[0]["carry"]["how"] == "no record"
    # BUILD_LOG 2978: since BUILD_LOG 2847 an untouched hierarchy is kept, not re-read; the line still says the
    # carry's standing (clean/since as the record holds them). Failed on the old code: the line had only "how".
    assert lines[1]["carry"] in ({"how": "trusted by stat", "clean": 0, "since": 1},
                                 {"how": "kept", "clean": 0, "since": 0})
    WarpEye.forget(tmp_path)


def test_a_line_without_a_carry_keeps_its_old_shape(tmp_path):
    """Intention (BUILD_LOG 2219): a caller that gives no carry writes the line as before, with no "carry"."""
    from projects.behemoth_eye.eye.save_phases import SavePhaseLog
    assert SavePhaseLog(tmp_path).add({"eye_pt": 1.0}) == ""
    assert "carry" not in _lines(tmp_path)[0]
    assert SavePhaseLog(tmp_path).add({"eye_pt": 1.0}, carry={"how": "hashed", "clean": 3, "since": 0}) == ""
    assert _lines(tmp_path)[1]["carry"] == {"how": "hashed", "clean": 3, "since": 0}


def test_a_kept_save_says_the_carry_standing_without_reading_it(tmp_path):
    """Intention (BUILD_LOG 2978): Carry.standing gives "how" with the record's clean/since, nought with no record,
    and does not touch the record. Fails on the old code: Carry had no standing."""
    from warp2.record.kept_file import write_kept
    from projects.behemoth_eye.eye.hierarchy.carry import Carry
    assert Carry(tmp_path).standing("kept") == {"how": "kept", "clean": 0, "since": 0}
    write_kept(tmp_path / "hierarchy_carry.json", {"sha256": "x", "stat": None, "clean": 3, "since": 2,
                                                   "before": {}})
    before = (tmp_path / "hierarchy_carry.json").read_bytes()
    assert Carry(tmp_path).standing("waited_delta") == {"how": "waited_delta", "clean": 3, "since": 2}
    assert (tmp_path / "hierarchy_carry.json").read_bytes() == before
