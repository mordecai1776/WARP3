# WARP3/warp2/train/tests/test_image_focus.py
# Pathway   : warp2/train/tests/test_image_focus.py
# Used by   : pytest.
# Uses      : training focus, TrainingRunner, Step; stdlib.
# Description: human pause stops external training before heavy work; images remain available.
# User intention (Andrew, 2026-10-20): pause small/specialist training, focus Eye/images.
import json
from types import SimpleNamespace

from warp2.train.focus import external_paused, step_paused
from warp2.work.side.step import Step


def test_graph_self_play_respects_eye_only_focus_before_training(tmp_path):
    """Intention (Andrew, BUILD_LOG 936): evolve_on_graph trains unless named in paused_steps."""
    control = tmp_path / "control" / "training_focus.json"
    control.parent.mkdir()
    control.write_text(json.dumps({"mode": "eye_images"}))
    assert not step_paused(tmp_path, "evolve_on_graph"), "eye_images focus alone does not pause graph self-play"

    class GraphPlay(Step):
        """Intention: isolate the dispatch boundary without graph/model/network side effects."""
        verb = "evolve_on_graph"
        def body(self):
            """Intention: any graph/training side effect here would violate the active focus."""
            raise AssertionError("graph training ran during paused focus")

    control.write_text(json.dumps({"mode": "eye_images", "paused_steps": ["evolve_on_graph"]}))
    assert step_paused(tmp_path, "evolve_on_graph")
    assert GraphPlay(SimpleNamespace(state=tmp_path))()["did"] == "paused"
    control.write_text("{}")
    assert not step_paused(tmp_path, "evolve_on_graph"), "changing human focus can re-enable it"


def test_pause_is_live_and_reversible_and_does_not_pause_images(tmp_path):
    control = tmp_path / "control" / "training_focus.json"
    control.parent.mkdir()
    control.write_text(json.dumps({"mode": "eye_images", "pause_external_training": True}))
    assert external_paused(tmp_path)
    assert step_paused(tmp_path, "learn_code")
    for verb in ("make_asked_image", "practice_centering", "learn_image_feedback", "measure_picture_concepts"):
        assert not step_paused(tmp_path, verb)
    class Trainer(Step):
        verb = "learn_code"
        def body(self):
            raise AssertionError("paused training body ran")
    assert Trainer(SimpleNamespace(state=tmp_path))()["did"] == "paused"
    control.write_text("{}")
    assert not external_paused(tmp_path)
    control.write_text("corrupt")
    assert external_paused(tmp_path)


def test_external_runner_returns_before_loading_trainer_or_touching_store(tmp_path):
    from warp2.train.runner import TrainingRunner
    control = tmp_path / "control" / "training_focus.json"
    control.parent.mkdir()
    control.write_text('{"pause_specialization": true}')
    runner = TrainingRunner(tmp_path)
    runner.finish_lost = lambda: (_ for _ in ()).throw(AssertionError("entered trainer"))
    assert runner.run_training("example")["status"] == "paused"


def test_dispatch_pause_does_not_consume_cadence_or_record_progress(tmp_path):
    from warp2.work.side.turns import SideTurns
    control = tmp_path / "control" / "training_focus.json"
    control.parent.mkdir()
    control.write_text('{"mode": "eye_images"}')
    turns = object.__new__(SideTurns)
    turns.shared = SimpleNamespace(state=tmp_path)
    # No cadence, book, pathway, or progress writer is available: touching
    # any would fail. A paused step must return before those operations.
    assert turns._run(SimpleNamespace(verb="learn_code"), None, "test")["did"] == "paused"


def test_a_step_named_in_the_focus_file_is_paused(tmp_path):
    """Intention (Andrew, 2026-10-26; BUILD_LOG 685): "paused_steps" in the focus file pauses that step, and only that one."""
    import json
    from warp2.train.focus import step_paused
    control = tmp_path / "control"
    control.mkdir(parents=True)
    (control / "training_focus.json").write_text(json.dumps({"mode": "eye_images", "paused_steps": ["learn_depth"]}))
    assert step_paused(tmp_path, "learn_depth")
    assert not step_paused(tmp_path, "make_asked_image")
    (control / "training_focus.json").write_text(json.dumps({"mode": "eye_images"}))
    assert not step_paused(tmp_path, "learn_depth")
