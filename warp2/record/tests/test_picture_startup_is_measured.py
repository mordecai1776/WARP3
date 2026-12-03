# WARP3/warp2/record/tests/test_picture_startup_is_measured.py
# Pathway   : warp2/record/tests/test_picture_startup_is_measured.py
# Used by   : pytest, CHECK_FIXES.bat.
# Uses      : warp2/record/child_startup.py, supervisor.py, warp2/ask/picture_round.py.
# Description: Check real spawn wiring, incomplete records and actual picture-call boundaries.
# User intention: Andrew asks that work's compute be measured; unknown stages are not durations.
"""Picture startup is measured at its boundaries, without loading a model for a test."""
import json
import os
import pickle
import pytest
from types import SimpleNamespace

from warp2.work.side.picture_child import PracticeInChild


def test_practice_returns_startup_even_when_no_picture_part_runs(tmp_path, monkeypatch):
    """Intention: actual practice wiring keeps entry, with unvisited stages unknown."""
    from warp2.work.side.images import ImagesStep
    monkeypatch.setattr(ImagesStep, "body", lambda self: {"why": "no subject"})
    value = PracticeInChild(tmp_path, tmp_path, 1)()
    startup = value["picture_startup"]
    assert startup["events"]["child_entry"]["pid"] == os.getpid()
    assert startup["events"]["parent_spawn"] is None
    assert startup["events"]["eye_ready"] is None
    assert startup["events"]["first_part"] is None
    assert json.loads((tmp_path / startup["relative_path"]).read_text()) == startup


def test_spawn_copy_keeps_parent_and_first_child_boundaries(tmp_path, monkeypatch):
    """Intention: parent marks immediately before start; a pickled child completes that same record."""
    from warp2.record import child_startup as mod
    parent = mod.ChildStartup(tmp_path)
    assert not parent.path.exists(), "construction is not process start"
    ticks = iter([10., 12., 15., 17.])
    monkeypatch.setattr(mod.time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(mod.os, "getpid", lambda: 100)
    parent.mark("parent_spawn")
    child = pickle.loads(pickle.dumps(parent))
    monkeypatch.setattr(mod.os, "getpid", lambda: 101)
    child.mark("child_entry")
    with child:
        mod.note_stage("eye_ready")
        mod.note_stage("first_part", "teach")
        mod.note_stage("first_part", "judge")
    mod.note_stage("first_part", "outside")
    kept = json.loads(child.path.read_text())
    assert kept["events"]["parent_spawn"]["pid"] == 100
    assert kept["events"]["child_entry"]["pid"] == 101
    assert kept["events"]["first_part"]["detail"] == "teach"
    assert kept["seconds"] == {"spawn_to_entry": 2., "entry_to_eye": 3.,
                                "entry_to_part": 5., "spawn_to_part": 7.}


def test_model_ready_is_after_loading_and_first_part_is_after_admission(tmp_path, monkeypatch):
    """Intention: timestamps follow real work boundaries; cached models are not loaded again."""
    from warp2.record.child_startup import ChildStartup
    from warp2.ask import picture_round as rounds
    from warp2.work import memory_floor, gpu_cache
    recording = ChildStartup(tmp_path)
    recording.mark("child_entry")
    calls = []
    def load():
        """Intention: check the ready mark does not precede the loader's return."""
        assert recording.kept()["events"]["eye_ready"] is None
        calls.append("load")
        return object()
    learning = SimpleNamespace(state=tmp_path, _model=load)
    monkeypatch.setattr(rounds, "_MODELS", {})
    monkeypatch.setattr(memory_floor, "above_floor", lambda why: calls.append("admit"))
    monkeypatch.setattr(rounds, "_private_mb", lambda: None)
    monkeypatch.setattr(gpu_cache, "release", lambda: None)
    def retire(learning, state):
        """Intention: setup may load the Eye before the named part is called."""
        assert recording.kept()["events"]["first_part"] is None
        rounds._model(learning)
    monkeypatch.setattr(rounds, "_retire_extras_once", retire)
    round_ = rounds.PictureRound(learning)
    def part(state):
        """Intention: observe the first-part boundary from inside its actual callable."""
        assert recording.kept()["events"]["first_part"]["detail"] == "concepts"
        assert recording.kept()["events"]["eye_ready"] is not None
        return {"why": "stand-in"}
    monkeypatch.setattr(round_, "_concepts", part)
    with recording:
        round_.step(rounds.start("cat", 1))
        rounds._model(learning)
    assert calls == ["admit", "load"]


def test_refused_part_and_failed_load_never_claim_to_have_started(tmp_path, monkeypatch):
    """Intention: admission/load failures leave missing stages and reset the observation context."""
    from warp2.record.child_startup import ChildStartup, note_stage
    from warp2.ask import picture_round as rounds
    from warp2.work import memory_floor
    recording = ChildStartup(tmp_path)
    recording.mark("child_entry")
    def refused(why):
        """Intention: a real admission exception prevents the named part from running."""
        raise RuntimeError("no room")
    monkeypatch.setattr(memory_floor, "above_floor", refused)
    with pytest.raises(RuntimeError, match="no room"), recording:
        rounds.PictureRound(SimpleNamespace()).step(rounds.start("cat", 1))
    note_stage("first_part", "outside failed context")
    assert recording.kept()["events"]["first_part"] is None
    def failed_load():
        """Intention: a failed loader is not an Eye-ready observation."""
        raise OSError("load failed")
    monkeypatch.setattr(rounds, "_MODELS", {})
    with pytest.raises(OSError, match="load failed"), recording:
        rounds._model(SimpleNamespace(state=tmp_path, _model=failed_load))
    assert recording.kept()["events"]["eye_ready"] is None
    assert json.loads(recording.path.read_text())["seconds"]["entry_to_eye"] is None


class _TinyChild:
    """Intention: exercise the actual spawn route without any model imports in the child body."""
    def __init__(self, state):
        """Intention: only a pickleable recorder crosses the boundary."""
        from warp2.record.child_startup import ChildStartup
        self.child_startup = ChildStartup(state)

    def __call__(self):
        """Intention: the supervisor, not this body, must have marked entry."""
        with self.child_startup:
            return self.child_startup.kept()


@pytest.mark.parametrize("clocked", [False, True])
def test_real_supervisor_spawn_marks_parent_and_child(tmp_path, monkeypatch, clocked):
    """Intention: prove the two supervisor hooks execute across a real Windows spawn boundary."""
    from warp2.record.tests.test_supervisor import _supervisor
    sup, _, _ = _supervisor(tmp_path, monkeypatch, late=30)
    sup.start_method = "spawn"
    child = _TinyChild(tmp_path)
    if clocked:
        from warp2.work.side.clocked_child import ClockedChild
        child = ClockedChild(child, 30.0)
    got = sup.run("startup_measure", child, isolate=True)
    assert got["outcome"] == "ok", got
    events = got["value"]["events"]
    assert events["parent_spawn"]["pid"] == os.getpid()
    assert events["child_entry"]["pid"] == got["child_pid"] != os.getpid()
    assert got["value"]["seconds"]["spawn_to_entry"] >= 0
