# WARP3/warp2/work/side/tests/test_asked_images.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_asked_images.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py, warp2/work/side/{asked,turns}.py,
#              warp2/ask/{inbox,request_folder}.py, warp2/ask/media.py (stubbed).
#  Description:
#    A picture asked for in the window is made by the loop, first, through
#    the pathway; a click on a picture becomes feedback the loop learns from
#    later. Nothing is made or trained at the click.
#  User intention (Andrew, 2026-09-18):
#    "place that into something that adds to the work instead of acting like
#    a trigger."
# ============================================================================
from __future__ import annotations

import pytest

from warp2.ask.inbox import FEEDBACK, IMAGE, Inbox
from warp2.ask.request_folder import RequestFolder
from warp2.work.cadence import Cadence
from warp2.work.loop import Loop
from warp2.work.side.turns import SideTurns


@pytest.fixture(autouse=True)
def _inline(monkeypatch):
    """Intention: these tests check the asked step's own logic, in this process, with its parts
    replaced here; the child-process path is tested in test_asked_child.py (2026-10-08)."""
    monkeypatch.setenv("WARP3_ASKED_INLINE", "1")


def _machine(tmp_path, name):
    """Intention: a loop on a tiny tree, with the picture project's state folder present."""
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: x.\ndef hold(n):\n    return n\n",
                                           encoding="utf-8")
    state = tmp_path / "state"
    (state / "centering_image").mkdir(parents=True)
    machine = Loop(root, state, run_id=name)
    machine.projects.open("centering_image", intention="makes pictures", source="test")
    return machine, state


def _never_due() -> Cadence:
    """Intention: nothing is due, so only an urgent step can run."""
    cadence = Cadence(share=1.0)
    cadence.due = lambda verb: False
    return cadence


def test_an_asked_picture_is_made_by_the_loop_first(tmp_path, monkeypatch):
    """Intention: taken from the inbox, passed to the project, made through the pathway."""
    import warp2.ask.media as media
    made = []
    # Intention (2026-10-09, fix 6.4): the stand-in takes the parts' arguments
    # (one_part, on_part, resume, ...) — the step no longer retries with fewer.
    monkeypatch.setattr(media, "make_project_image", lambda root, state, subject, mistakes=None, **_parts:
                        made.append(subject) or {"image_path": str(tmp_path / "cat.png"),
                                                 "approved": True, "status": "approved"})
    machine, state = _machine(tmp_path, "asked")
    try:
        Inbox(state).put(IMAGE, said="cat", about="project:centering_image")
        machine.taking.take()
        folder = RequestFolder(machine.taking.where_requests_wait())
        assert [body["subject"] for _, body in folder.waiting("request")] == ["cat"]
        done = SideTurns(machine, score=200).take(_never_due())
        assert done["outcome"] == "ok" and made == ["cat"]
        assert folder.waiting("request") == []
        verbs = [row.get("verb") for row in machine.pathway.entries()]
        assert "make_asked_image" in verbs
    finally:
        machine.close()


def test_feedback_waits_for_the_loop_and_is_learned_once(tmp_path, monkeypatch):
    """Intention: a click writes feedback; the loop trains on it on its own turn, once."""
    import warp2.ask.media as media
    trained = []
    monkeypatch.setattr(media, "train_on_image", lambda root, state, path, score=1.0, subject="":
                        trained.append((path, score)) or {"trained": True})
    machine, state = _machine(tmp_path, "feedback")
    try:
        picture = tmp_path / "cat.png"
        picture.write_bytes(b"png")
        Inbox(state).put(FEEDBACK, said="cat", about="project:centering_image",
                         path=str(picture), score=-1.0)
        machine.taking.take()
        assert trained == []
        cadence = Cadence(share=1.0)
        cadence.due = lambda verb: verb == "learn_image_feedback"
        # Intention (BUILD_LOG 2412): THIS STEP IS A TRAINING STEP (ImageFeedbackStep.learning), so which turn it
        # gets is the worst-first pick's business, not this test's - and on a state this fresh that pick always
        # went to learn_true_image, so the feedback was never learned and the test failed on the queue rather than
        # on the feedback. The pick is said here, and what is asserted is what the step does with its turn: it
        # learns the click once, however many turns follow. (Worst-first itself has its own tests.)
        turns = SideTurns(machine, score=200)
        monkeypatch.setattr(type(turns), "_worst_first", lambda _self, _training: "learn_image_feedback")
        turns.take(cadence)
        assert trained == [(str(picture), -1.0)]
        for _each in range(3):
            turns.take(cadence)
        assert trained == [(str(picture), -1.0)]                    # learned once, however many turns go by
    finally:
        machine.close()


def test_the_same_ask_waiting_twice_is_made_once(tmp_path, monkeypatch):
    """Intention: eleven waiting cats were eleven sixteen-minute makes; now they are one."""
    import warp2.ask.media as media
    made = []
    monkeypatch.setattr(media, "make_project_image", lambda root, state, subject, mistakes=None, **_parts:
                        made.append(subject) or {"image_path": str(tmp_path / "cat.png"),
                                                 "approved": False, "status": "out_of_rounds"})
    machine, state = _machine(tmp_path, "fold")
    try:
        for said in ("cat", "a cat", "cat", "tiger"):
            Inbox(state).put(IMAGE, said=said, about="project:centering_image")
        machine.taking.take()
        folder = RequestFolder(machine.taking.where_requests_wait())
        turns = SideTurns(machine, score=200)
        # Intention (BUILD_LOG 2417): NO TRAINING TURN IN A TEST ABOUT THE ASKED WORK. A training step goes before
        # the machine's other work whatever the cadence says (BUILD_LOG 671), and with nothing due it still takes
        # the turn - so the last take below was not None but a real learn_true_image turn that trained for 657
        # seconds in a child. This test is about the asked pictures: one make for the same ask, and nothing left
        # after. The training queue has its own tests.
        monkeypatch.setattr(type(turns), "_untrained_first", lambda _self, _mine, _by_verb, _cadence: None)
        # Intention (BUILD_LOG 2825): NO UPKEEP TURN EITHER, for the same reason. A step that says it is behind may
        # take a slot whatever the cadence says (BUILD_LOG 2481), and on a fresh state write_the_warps_own_notes is
        # behind until its first turn says (kg_own_layers.KgOwnNotesStep.behind) - so the last take below was a real
        # notes turn, not None. The behind order has its own tests; this one is about the asked pictures.
        monkeypatch.setattr(type(turns), "_behind_first", lambda _self, _mine, _cadence=None: None)
        # Intention: each turn its own occurrence, as Loop.run gives them —
        # a mutating act with the same occurrence replays the first answer.
        got = [turns.take(_never_due(), occurrence=str(n)) for n in range(2)]
        folded = [g["value"]["folded"] for g in got]
        # Intention: asks made in the same second have no fixed order, so
        # which subject goes first is not asserted — only that each is made once.
        assert sorted(made) == ["cat", "tiger"] and sum(folded) == 2
        assert folder.waiting("request") == []
        assert turns.take(_never_due(), occurrence="2") is None
    finally:
        machine.close()


def test_feedback_on_a_subject_is_learned_before_it_is_made_again(tmp_path, monkeypatch):
    """Intention: a turned-down cat is trained on before the next cat is made, with its subject."""
    import warp2.ask.media as media
    order = []
    monkeypatch.setattr(media, "train_on_image", lambda root, state, path, score=1.0, subject="":
                        order.append(("train", subject)) or {"trained": True})
    monkeypatch.setattr(media, "make_project_image", lambda root, state, subject, mistakes=None, **_parts:
                        order.append(("make", subject)) or {"image_path": "", "status": "none"})
    machine, state = _machine(tmp_path, "first")
    try:
        picture = tmp_path / "old_cat.png"
        picture.write_bytes(b"png")
        Inbox(state).put(FEEDBACK, said="cat", about="project:centering_image",
                         path=str(picture), score=-1.0)
        Inbox(state).put(IMAGE, said="cat", about="project:centering_image")
        machine.taking.take()
        turns = SideTurns(machine, score=200)
        turns.take(_never_due())
        turns.take(_never_due())
        assert order == [("train", "cat"), ("make", "cat")]
    finally:
        machine.close()


def test_a_failed_feedback_training_is_not_called_trained(tmp_path, monkeypatch):
    """Intention: train_on_image says a failure as {"error": ...}; that is not trained."""
    import warp2.ask.media as media
    monkeypatch.setattr(media, "train_on_image", lambda root, state, path, score=1.0, subject="":
                        {"error": "no model"})
    machine, state = _machine(tmp_path, "failed")
    try:
        picture = tmp_path / "cat.png"
        picture.write_bytes(b"png")
        Inbox(state).put(FEEDBACK, said="cat", about="project:centering_image",
                         path=str(picture), score=1.0)
        machine.taking.take()
        cadence = Cadence(share=1.0)
        cadence.due = lambda verb: verb == "learn_image_feedback"
        # Intention (BUILD_LOG 2417): this step is a training step, so which turn it gets is the worst-first
        # pick's business, not this test's - said out loud here, as in the feedback test above. What is asserted
        # is what the step does with its turn when the training says it failed.
        turns = SideTurns(machine, score=200)
        monkeypatch.setattr(type(turns), "_worst_first", lambda _self, _training: "learn_image_feedback")
        done = turns.take(cadence)
        assert done["value"]["learned"][0]["trained"] is False
    finally:
        machine.close()


def _parts_then(tmp_path, rounds_left: list, calls: list, after_first=None):
    """Intention: a stand-in picture maker that is mid-round while `rounds_left` has parts, then approves."""
    def make(root, state, subject, mistakes=None, until_it_passes=False, resume=None,
             on_progress=None, one_part=False, on_part=None):
        calls.append((resume or {}).get("part_state"))
        if len(calls) == 1 and after_first:
            after_first(state)
        if rounds_left:
            part = rounds_left.pop(0)
            return {"image_path": "", "approved": False, "status": "more_to_do",
                    "resume": {"round": 0, "wanted": [], "part_state": {"part": part}}}
        return {"image_path": str(tmp_path / "cat.png"), "approved": True, "status": "approved"}
    return make


def test_the_parts_of_a_round_run_back_to_back(tmp_path, monkeypatch):
    """Intention (2026-10-02): a person is waiting, so one turn runs a round's parts one after another, each picking up where the last saved it."""
    import warp2.ask.media as media
    calls = []
    monkeypatch.setattr(media, "make_project_image", _parts_then(tmp_path, ["teach", "side"], calls))
    machine, state = _machine(tmp_path, "back_to_back")
    try:
        Inbox(state).put(IMAGE, said="cat", about="project:centering_image")
        machine.taking.take()
        folder = RequestFolder(machine.taking.where_requests_wait())
        done = SideTurns(machine, score=200).take(_never_due())
        assert done["outcome"] == "ok"
        assert calls == [None, {"part": "teach"}, {"part": "side"}]
        assert folder.waiting("request") == []
    finally:
        machine.close()


def test_all_stop_ends_the_parts_at_once(tmp_path, monkeypatch):
    """Intention: raised mid-round, no further part is taken; where it got to stays saved."""
    import warp2.ask.media as media
    from warp2.record.stop import Halt
    monkeypatch.setenv("WARP3_RUNTIME_DIR", str(tmp_path / "runtime"))
    calls = []
    raise_it = lambda state: Halt(state).raise_stop("test")
    monkeypatch.setattr(media, "make_project_image", _parts_then(tmp_path, ["teach", "side"], calls, raise_it))
    machine, state = _machine(tmp_path, "stopped")
    try:
        Inbox(state).put(IMAGE, said="cat", about="project:centering_image")
        machine.taking.take()
        folder = RequestFolder(machine.taking.where_requests_wait())
        SideTurns(machine, score=200).take(_never_due())
        assert len(calls) == 1
        [(_, body)] = folder.waiting("request")
        assert body["resume"]["part_state"] == {"part": "teach"}
    finally:
        Halt(state).clear()
        machine.close()
