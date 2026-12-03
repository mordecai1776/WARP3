# WARP3/warp2/work/tests/test_user_tasks.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/tests/test_user_tasks.py
#  Used by   : pytest.
#  Uses      : warp2/work/user_tasks.py.
#  Description:
#    Tests for user tasks lifecycle, right sidebar presence, verification,
#    user ratings, and redo statements.
#  User intention (Andrew, 2026-09-27):
#    "lets work on the workflow and user tasked work system it should show up
#    on the right until it is done and should not be able to stop until it passes
#    what it has done and allow the user to rate the job if the user thinks it
#    is not done with a statement and redo it."
# ============================================================================
from __future__ import annotations

import json
from pathlib import Path

from warp2.work.user_tasks import get_user_tasks, rate_user_task, redo_user_task


def test_user_tasks_lifecycle(tmp_path: Path) -> None:
    # 1. Setup state folder structure
    state = tmp_path / "state"
    asked = state / "asked"
    asked.mkdir(parents=True)

    # 2. Put a mock task in asked
    task_body = {
        "id": "20260927-task01",
        "kind": "image",
        "said": "draw a red dragon flying over a mountain",
        "about": "project:centering_image",
        "asked_at": "2026-09-27T12:00:00Z",
    }
    (asked / "20260927-task01.json").write_text(json.dumps(task_body), encoding="utf-8")

    # 3. Initially, it should appear in active tasks
    tasks = get_user_tasks(state)
    assert len(tasks["active"]) == 1
    assert tasks["active"][0]["id"] == "20260927-task01"
    assert tasks["active"][0]["until_it_passes"] is True
    assert tasks["active"][0]["status"] == "in_progress"
    assert len(tasks["completed"]) == 0

    # 4. Now answer it (it completes and passes)
    ans_body = {
        "id": "20260927-task01",
        "how": "generated",
        "made": "state/images/red_dragon.png",
        "approved": True,
        "at": "2026-09-27T12:05:00Z",
    }
    (asked / "20260927-task01.answer").write_text(json.dumps(ans_body), encoding="utf-8")

    tasks_after = get_user_tasks(state)
    assert len(tasks_after["active"]) == 0
    assert len(tasks_after["completed"]) == 1
    assert tasks_after["completed"][0]["id"] == "20260927-task01"
    assert tasks_after["completed"][0]["status"] == "passed"

    # 5. User rates the task
    rated = rate_user_task(state, "20260927-task01", rating=4, statement="Good shape, but wings need more detail")
    assert rated["status"] == "rated"
    assert rated["rating"] == 4

    tasks_rated = get_user_tasks(state)
    assert tasks_rated["completed"][0]["rating"] == 4
    assert tasks_rated["completed"][0]["statement"] == "Good shape, but wings need more detail"

    # 6. User decides it is not done and clicks Redo with a statement
    redone = redo_user_task(state, "20260927-task01", statement="Wings are too small, redo with bigger wings")
    # Intention (2026-10-09, check G5): the window asks; the runner reopens.
    assert redone["status"] == "asked"
    assert redone["until_it_passes"] is True
    redo = json.loads((asked / f"{redone['asked']}.json").read_text())
    assert redo["kind"] == "redo" and redo["about"] == "20260927-task01"

    # 7. It should now be back in active tasks!
    tasks_redone = get_user_tasks(state)
    assert len(tasks_redone["active"]) == 1
    assert tasks_redone["active"][0]["id"] == "20260927-task01"
    assert tasks_redone["active"][0]["until_it_passes"] is True
    # The answer file was removed so it's active again
    assert not (asked / "20260927-task01.answer").exists()


def test_user_tasks_filters_training_and_feedback(tmp_path: Path) -> None:
    """Verify get_user_tasks only includes user-asked items, strictly excluding feedback and training."""
    state = tmp_path / "state"
    asked = state / "asked"
    asked.mkdir(parents=True)

    # 1. Genuine user ask
    (asked / "ask_user.json").write_text(json.dumps({
        "id": "ask_user",
        "kind": "image",
        "said": "sunset over ocean",
        "asked_at": "2026-09-27T10:00:00Z"
    }), encoding="utf-8")

    # 2. Internal feedback item (e.g. image confirmation/downvote)
    (asked / "feedback_01.json").write_text(json.dumps({
        "id": "feedback_01",
        "kind": "feedback",
        "said": "cube",
        "path": "path/to/cube.png",
        "score": 1.0,
        "asked_at": "2026-09-27T10:01:00Z"
    }), encoding="utf-8")

    # 3. Synthetic training item
    (asked / "training_01.json").write_text(json.dumps({
        "id": "training_01",
        "kind": "image",
        "said": "cube",
        "source": "training",
        "asked_at": "2026-09-27T10:02:00Z"
    }), encoding="utf-8")

    tasks = get_user_tasks(state)
    active_ids = [t["id"] for t in tasks["active"]]
    assert "ask_user" in active_ids
    assert "feedback_01" not in active_ids
    assert "training_01" not in active_ids
