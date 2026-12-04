# WARP3/warp2/room/tests/test_every_odd_job_look_has_its_reason.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/room/tests/test_every_odd_job_look_has_its_reason.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/room/odd_jobs.py.
#  Description:
#    Each odd-job look writes down why it did what it did, from the reading it already took.
#  User intention (Andrew, project standard):
#    "Each file will also have a header that will have all files that are
#    using said file and what files it uses."
# ============================================================================
"""Decision evidence uses the values already read, without changing the decision."""
from types import SimpleNamespace

from warp2.room import odd_jobs


class Budget:
    """Intention: one counted reading, not the production machine."""
    def __init__(self, known=True, spare=100):
        self.calls = 0
        self.value = {"free_known": known, "free_from": "fixture", "new": spare,
                      "free": spare, "owed": 0}

    def reading(self, held=False):
        """Intention: count reads so telemetry cannot secretly read again."""
        self.calls += 1
        return dict(self.value)


def test_unknown_and_a_turn_taken_are_explained_without_a_second_read(tmp_path):
    """Intention: staged unknown and turn-taken outcomes are not natural-runtime proof. (BUILD_LOG 2459: the
    reason a running job is stopped for another is now that other's TURN, not its place on a list.)"""
    rows = []
    budget = Budget(known=False)
    got = odd_jobs.look(tmp_path, budget=budget, jobs=[], record=rows.append)
    assert got == {"did": "nothing", "job": None, "spare": 0, "short": 0}
    assert budget.calls == 1 and rows[-1]["free_known"] is False
    assert rows[-1]["free"] is None and rows[-1]["reason"] == "unread memory"
    assert rows[-1]["spare"] is None and rows[-1]["short"] is None
    assert rows[-1]["decision_result"] == got
    odd_jobs.Slot(tmp_path).take("lower", 123)
    # (BUILD_LOG 2585) the running job is past starting: it has said a line of its own since it took the slot
    (tmp_path / "room" / "odd_job_lower.log").write_text("odd job lower: started in spare memory\nkept a piece\n")
    calls = []
    higher = SimpleNamespace(name="transfer", adapts=True,
                             waits=lambda state: calls.append("transfer") or True)
    lower = SimpleNamespace(name="lower")
    budget = Budget()
    got = odd_jobs.look(tmp_path, budget=budget, jobs=[higher, lower], alive=lambda pid: True,
                        taken=lambda pid: 0, record=rows.append)
    assert got["did"] == "asked to stop" and got["short"] == 0
    assert rows[-1]["higher_job"] == "transfer" and rows[-1]["stop_reason"] == "its turn"
    assert budget.calls == 1 and calls == ["transfer"]


def test_waiting_and_recording_failure_do_not_change_the_choice(tmp_path, monkeypatch):
    """Intention: an append error is said and does not substitute a lower job."""
    odd_jobs.Needs(tmp_path).saw("first", 200)
    rows, errors = [], []
    job = SimpleNamespace(name="first", adapts=False, waits=lambda state: True)
    got = odd_jobs.look(tmp_path, budget=Budget(), jobs=[job], record=rows.append)
    assert got["did"] == "waiting for room"
    assert rows[-1]["first_waiting_job"] == "first" and rows[-1]["need"] == 200
    assert rows[-1]["adapts"] is False
    monkeypatch.setattr(odd_jobs, "noted", lambda where, error: errors.append(str(error)))
    def broken(row):
        """Intention: simulate a full/unwritable diagnostic disk."""
        raise OSError("cannot append fixture")
    again = odd_jobs.look(tmp_path, budget=Budget(), jobs=[job], record=broken)
    assert again == got and errors == ["cannot append fixture"]


def test_started_running_and_empty_are_recorded(tmp_path):
    """Intention: every normal outcome is observed without extra job probes."""
    rows = []
    job = SimpleNamespace(name="transfer", adapts=True, waits=lambda state: True)
    odd_jobs.look(tmp_path, budget=Budget(), jobs=[job], alive=lambda pid: False,
                  start=lambda state, selected: 123, record=rows.append)
    assert rows[-1]["did"] == "started" and rows[-1]["adapts"] is True
    assert rows[-1]["running_pid"] == 123 and rows[-1]["job_order"] == ["transfer"]
    odd_jobs.look(tmp_path, budget=Budget(), jobs=[job], alive=lambda pid: True,
                  taken=lambda pid: 1, record=rows.append)
    assert rows[-1]["did"] == "running" and rows[-1]["running_pid"] == 123
    odd_jobs.look(tmp_path, budget=Budget(), jobs=[], alive=lambda pid: False, record=rows.append)
    assert rows[-1]["did"] == "nothing" and rows[-1]["reason"] == "no waiting job"


def test_trace_is_chained_and_labels_fixture_and_loaded_code(tmp_path):
    """Intention: staged rows cannot be mistaken for natural evidence; implementation is recorded once."""
    import hashlib
    import marshal
    from warp2.room.odd_job_trace import Trace
    trace = Trace(tmp_path, odd_jobs.look, origin="isolated-fixture")
    trace({"did": "nothing", "free_known": False, "free": None})
    trace({"did": "running"})
    entries = list(trace.lane.entries())
    assert [row["kind"] for row in entries] == ["implementation", "look", "look"]
    assert all(row["origin"] == "isolated-fixture" for row in entries)
    assert entries[0]["look_code_sha256"] == hashlib.sha256(marshal.dumps(odd_jobs.look.__code__)).hexdigest()
    assert entries[1]["decision"]["free"] is None
    assert entries[1]["implementation_seq"] == entries[0]["seq"]
    assert trace.lane.verify()["ok"]


def test_background_hook_records_even_a_nothing_result(tmp_path, monkeypatch):
    """Intention: the actual background hook wires the recorder for quiet outcomes too."""
    from warp2.work.card_beat import _odd_jobs
    from warp2.room import odd_job_trace
    observed = []
    def quiet(state, record=None):
        """Intention: a deterministic no-work scheduler result."""
        row = {"did": "nothing", "job": None, "spare": 0, "short": 0}
        record(row)
        return row
    monkeypatch.setattr(odd_jobs, "look", quiet)
    monkeypatch.setattr(odd_job_trace, "write_look", lambda state, look, row: observed.append(row))
    _odd_jobs(tmp_path)
    assert len(observed) == 1 and observed[0]["did"] == "nothing"
