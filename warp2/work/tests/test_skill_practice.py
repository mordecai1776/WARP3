# WARP2/warp2/work/tests/test_skill_practice.py
#
# ============================================================================
#  Pathway   : WARP2/warp2/work/tests/test_skill_practice.py
#  Used by   : pytest.
#  Uses      : warp2/work/{loop,queue,sources,truth}.py, warp2/train/{bible,
#              proving}.py, warp2/store/store.py.
#  Description:
#    A skill nothing has proven is a gap, so it is found, raised as work, and
#    practised — and the practice only counts when something judged it.
#  User intention (Andrew):
#    Mastery first: a skill is repeated until it holds, and an unproven attempt
#    never counts toward it. A declared skill with no evidence behind it is the
#    thing this stops — WARP scored models on skills nothing anywhere described.
# ============================================================================
from __future__ import annotations

from warp2.store.store import Store
from warp2.train import bible
from warp2.train.proving import Proving, UNPROVEN
from warp2.work import sources, truth
from warp2.work.loop import Loop
from warp2.work.queue import WorkQueue


def test_unproven_skills_detector(tmp_path):
    store = Store(tmp_path / "store")
    proving = Proving(store)

    # Initial open skills for a learner who has proven nothing
    items = sources.unproven_skills(store, proving=proving, fleet=["test_weaver"], limit=5)
    assert len(items) > 0
    for it in items:
        assert it["kind"] == "practice"
        assert it["target"].startswith("skill:")
        assert "practice" in it["id"]
        assert "passes practice verification" in it["verification"]


def test_practice_work_settlement_and_mastery(tmp_path):
    root = tmp_path / "tree"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    passing_code = bible.SYNTAX.passes
    mock_worker = lambda item, sliced: {
        "outcome": "ok",
        "value": {
            "model": "test_weaver",
            "files": {
                "state/practice/syntax.py": passing_code,
            },
        },
    }

    loop = Loop(root, state, run_id="practice_test", worker=mock_worker)
    # Register the practice work unit
    loop.queue.offer(
        "practice:test_weaver:syntax",
        "practice",
        "skill:syntax",
        verification="test_weaver passes practice verification for syntax",
        rank=0.5,
    )

    report = loop.pass_once()
    assert report["item"] == "work:practice:test_weaver:syntax"
    assert report["did"] == "ok"
    assert report["proved"].get("passed") is True
    assert report["settled"].get("passed") is True

    # Verify model standing progressed
    standing = loop.proving.standing("test_weaver", "syntax")
    assert standing["passes"] == 1
    assert standing["score"] > 0.0
    assert standing["in_a_row"] == 1
    loop.close()


def test_practice_rejection_on_broken_code(tmp_path):
    root = tmp_path / "tree"
    state = tmp_path / "state"
    root.mkdir(parents=True)
    state.mkdir(parents=True)

    failing_code = bible.SYNTAX.fails
    mock_worker = lambda item, sliced: {
        "outcome": "ok",
        "value": {
            "model": "test_weaver",
            "files": {
                "state/practice/syntax.py": failing_code,
            },
        },
    }

    loop = Loop(root, state, run_id="practice_fail_test", worker=mock_worker)
    loop.queue.offer(
        "practice:test_weaver:syntax",
        "practice",
        "skill:syntax",
        verification="test_weaver passes practice verification for syntax",
        rank=0.5,
    )

    report = loop.pass_once()
    assert report["item"] == "work:practice:test_weaver:syntax"
    assert report["proved"].get("passed") is False
    assert report["settled"].get("passed") is False

    standing = loop.proving.standing("test_weaver", "syntax")
    assert standing["passes"] == 0
    assert standing["failures_in_a_row"] == 1
    # Intention (2026-09-25): the failure entered the train / try again /
    # switch models cycle — counted against the file, with who made it.
    item = "work:practice:test_weaver:syntax"
    assert loop.store.current(subject=item, attr="refused_model")[0]["value"] == "test_weaver"
    assert loop.store.current(subject=item, attr="practice_path")[0]["value"] == "state/practice/syntax.py"
    assert loop.mistakes.repeats("state/practice/syntax.py") >= 1
    loop.close()
