# WARP3/projects/behemoth_eye/eye/tests/test_the_save_line_carries_its_peak_memory.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_save_line_carries_its_peak_memory.py
#  Used by   : CHECK_FIXES.bat (BUILD_LOG 2741).
#  Uses      : eye/save_phases.py (SaveMemory, SavePhaseLog); stdlib json.
#  Description:
#    Each save's line in save_phases.jsonl carries the saving process's peak
#    memory so far and the peak on the log's last line that had one, so a
#    save change's before/after is one line. On the old save_phases.py there
#    is no SaveMemory and the line has no "memory", so these fail there.
#  User intention (Andrew, 2026-11-11 21:31: "It works in chunks of time and
#    not in the moment ... even if we need to breake things into smaller
#    parts"); Muse 3257: the save's peak beside the old peak, in one line.
# ============================================================================
import json

from behemoth_eye.eye.save_phases import SaveMemory, SavePhaseLog


def _lines(log):
    """Intention: the log's lines, read back as written."""
    return [json.loads(t) for t in log.path.read_text(encoding="utf-8").splitlines()]


def test_the_line_holds_the_process_peak(tmp_path):
    """Intention: a save's line says the process's peak memory and its memory now, in MB."""
    log = SavePhaseLog(tmp_path)
    assert log.add({"eye_pt": 1.0}) == ""
    memory = _lines(log)[0]["memory"]
    assert memory["process_peak_mb"] > 0 and memory["now_mb"] > 0
    assert memory["previous_peak_mb"] is None


def test_the_next_line_holds_the_last_lines_peak(tmp_path):
    """Intention: the second save's line carries the first line's peak beside its own."""
    log = SavePhaseLog(tmp_path)
    log.add({"eye_pt": 1.0})
    log.add({"eye_pt": 2.0})
    first, second = _lines(log)
    assert second["memory"]["previous_peak_mb"] == first["memory"]["process_peak_mb"]


def test_lines_without_memory_are_passed_over(tmp_path):
    """Intention: older lines with no memory (written before 2741) are skipped back to one that has it."""
    path = tmp_path / "save_phases.jsonl"
    rows = [{"memory": {"process_peak_mb": 21823}}, {"seconds": {}}, {"seconds": {}}]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows) + "not json\n", encoding="utf-8")
    assert SaveMemory.last_peak(path) == 21823
    assert SaveMemory.last_peak(tmp_path / "missing.jsonl") is None
