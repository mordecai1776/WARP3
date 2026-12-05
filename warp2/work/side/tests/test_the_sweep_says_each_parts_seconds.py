# WARP3/warp2/work/side/tests/test_the_sweep_says_each_parts_seconds.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_the_sweep_says_each_parts_seconds.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/doctor.py (DoctorSweepStep), warp2/sweep/{work_sweep,kg_sweep}.py.
#  Description:
#    BUILD_LOG 2632 (Codex 785). sweep_out_slop's result says each part's own seconds - the code checks of the
#    work and the KG, the two model judgings and the ledger save - so the step's whole time divides into its
#    parts, and the judgings' model calls (their receipts) into house time and the rest. Fails on the archived
#    doctor.py (no "part_seconds").
#  User intention (Andrew, 2026-10-16): get everything in working order - measure first.
# ============================================================================
"""The doctor's sweep says each of its parts' seconds."""
from __future__ import annotations

from pathlib import Path

from warp2.work.side.doctor import DoctorSweepStep


class _Fleet:
    """Intention: a stand-in fleet with one judge and a small room."""

    def names(self):
        return ["a"]

    def room_for_prompt(self, name):
        return 300


class _Loop:
    """Intention: what the sweep reads of the loop."""

    store, queue, projects, fleet = object(), object(), object(), _Fleet()


class _Shared:
    """Intention: the runner's shared things the sweep reads; what it tells is dropped."""

    def __init__(self, state) -> None:
        self.state, self.root, self.loop = Path(state), Path(state).parent, _Loop()

    def tell(self, said, **fields) -> None:
        pass


def test_the_sweep_result_says_each_parts_seconds(tmp_path, monkeypatch):
    """Intention: five parts timed, none negative; the judgings' own results are kept as they were."""
    monkeypatch.setattr("warp2.sweep.work_sweep.by_code", lambda *a, **k: {"looked": 0, "slop": []})
    monkeypatch.setattr("warp2.sweep.kg_sweep.by_code", lambda *a, **k: {"echoes": [], "orphans": []})
    monkeypatch.setattr("warp2.sweep.work_sweep.by_models", lambda *a, **k: {"did": "nothing"})
    monkeypatch.setattr("warp2.sweep.kg_sweep.by_models", lambda *a, **k: {"did": "judged", "judged": 3,
                                                                         "batches": 1})
    monkeypatch.setattr(DoctorSweepStep, "_seconds", lambda self: 30.0)
    said = DoctorSweepStep(_Shared(tmp_path / "state")).body()
    parts = said["part_seconds"]
    assert sorted(parts) == ["kg_by_code", "kg_by_models", "ledger_save", "work_by_code", "work_by_models"]
    assert all(seconds >= 0.0 for seconds in parts.values())
    assert said["judged"] == {"did": "nothing"} and said["judged_kg"]["judged"] == 3
