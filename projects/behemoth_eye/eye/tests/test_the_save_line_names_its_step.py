# WARP3/projects/behemoth_eye/eye/tests/test_the_save_line_names_its_step.py
#
# ============================================================================
#  Pathway   : WARP3/projects/behemoth_eye/eye/tests/test_the_save_line_names_its_step.py
#  Used by   : CHECK_FIXES.bat (BUILD_LOG 2975).
#  Uses      : eye/save_phases.py (SavePhaseLog, ReadsSinceSave, STEP_ENV);
#              warp2/record/supervisor.py (STEP_ENV); stdlib json, os.
#  Description:
#    Each save line names the step that saved (the supervisor's child verb,
#    or "runner"), and says which read numbers count since the last save and
#    which are levels. On the old save_phases.py the line has no "step" or
#    "reads_are" and there is no STEP_ENV, so these tests fail there.
#  User intention (Andrew, 2026-11-11 21:31: "It works in chunks of time and
#    not in the moment ... even if we need to breake things into smaller
#    parts"); Muse 3815: teach vs task trial readable from the line itself.
# ============================================================================
import json

from behemoth_eye.eye import save_phases
from behemoth_eye.eye.save_phases import ReadsSinceSave, SavePhaseLog
from warp2.record import supervisor


def _last(log):
    """Intention: the newest line of the log, as written."""
    return json.loads(log.path.read_text(encoding="utf-8").splitlines()[-1])


def test_a_child_save_names_its_step(tmp_path, monkeypatch):
    """Intention: a save inside a supervised child carries the verb it was handed."""
    monkeypatch.setenv(save_phases.STEP_ENV, "teach_eye_what_was_made")
    log = SavePhaseLog(tmp_path)
    assert log.add({"eye_pt": 1.0}) == ""
    assert _last(log)["step"] == "teach_eye_what_was_made"


def test_the_runner_save_says_runner(tmp_path, monkeypatch):
    """Intention: with no child step handed, the line says the runner saved."""
    monkeypatch.delenv(save_phases.STEP_ENV, raising=False)
    log = SavePhaseLog(tmp_path)
    log.add({"eye_pt": 1.0})
    assert _last(log)["step"] == "runner"


def test_the_reads_say_which_numbers_are_levels(tmp_path):
    """Intention: since-last-save counts and process levels are named apart on the line."""
    log = SavePhaseLog(tmp_path)
    log.add({"eye_pt": 1.0}, reads=ReadsSinceSave().take({"read_back": 2}, 1))
    are = _last(log)["reads_are"]
    assert "read_again" in are["since_last_save"] and "pairs_written" in are["since_last_save"]
    assert "read_again_by_kind" in are["level_for_process"] and "resident_when_full" in are["level_for_process"]


def test_the_supervisor_hands_the_same_setting():
    """Intention: the name the supervisor sets is the one the save line reads."""
    assert supervisor.STEP_ENV == save_phases.STEP_ENV
