# WARP3/warp2/work/side/tests/test_every_step_runs.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_every_step_runs.py
#  Used by   : pytest.
#  Uses      : warp2/work/loop.py, warp2/work/side/turns.py (ORDER, SideTurns),
#              warp2/ask/media.py (stubbed: no pictures are made or trained),
#              warp2/chat_learning/datasets.py (stubbed: the hub has nothing).
#  Description:
#    Every side step Loop.run can hand a turn to is run once, for real, on a
#    small tree. None may raise. A step that raises on every turn looks, from
#    the loop, like a step that simply had a bad turn.
#  User intention (Andrew, 2026-09-18):
#    "make sure all of the parts are wired in and working", and "when fixing
#    loose ends, build the prevention into the system so they cannot recur".
# ============================================================================
from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from warp2.work.loop import Loop
from warp2.work.side.turns import ORDER, SideTurns


# Intention: the real picture project and the pairs that stand in the Eye's
# place, copied, because image practice finds both from the tree it runs on.
# Only code is copied, never state.
REAL_PROJECTS = Path(__file__).resolve().parents[4] / "projects"
COPIED = ("centering_image", "behemoth_eye")


# Intention: MEASURED 2026-09-19. `hunt_proofs` passed a `root=` the proof
# detector does not take, so it raised TypeError on every turn it was ever
# given. test_every_real_step_is_whole only checked that each step HAS a body;
# nothing ever ran one. This runs each one.
@pytest.mark.parametrize("verb", [cls.verb for cls in ORDER])
def test_every_side_step_runs_without_raising(tmp_path, monkeypatch, verb):
    """Intention: one real turn of each step on a tiny tree returns a dict."""
    import warp2.ask.media as media
    monkeypatch.setattr(media, "make_project_image", lambda *a, **k: {})
    monkeypatch.setattr(media, "train_on_image", lambda *a, **k: {"trained": True})
    # Intention: THE HUB IS STOOD IN FOR (2026-11-27, BUILD_LOG 2293). The
    # dataset search (warp2/refine/sources.py Sources.get) reached
    # huggingface.co, so refine_datasets failed here on every machine kept
    # offline by conftest.py. A hub that has nothing is the stand-in: the
    # step then builds from what the warp already holds, as it does live.
    from warp2.chat_learning import datasets
    monkeypatch.setattr(datasets, "get_json", lambda *a, **k: [])
    root = tmp_path / "tree"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "thing.py").write_text("# Intention: x.\ndef hold(n):\n    return n\n",
                                           encoding="utf-8")
    for name in COPIED:
        shutil.copytree(REAL_PROJECTS / name, root / "projects" / name,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "state", "runs"))
    # Intention: the pairs are pop networks, and the pop network lives in the
    # adaptive layers project — copied. The settings it was tested at are the
    # Eye's own file now (pairs/pop_config.toml, 2026-10-09 fix 4.10), so they
    # come with the Eye.
    popular = REAL_PROJECTS / "adaptive_layers_by_attention"
    shutil.copytree(popular / "src", root / "projects" / "adaptive_layers_by_attention" / "src",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    machine = Loop(root, tmp_path / "state", run_id=f"runs-{verb}")
    try:
        for name in ("centering_image", "game_builder"):
            machine.projects.open(name, intention="a project the side steps use", source="test")
        step = next(s for s in SideTurns(machine, score=200).steps if s.verb == verb)
        assert isinstance(step(), dict)
    finally:
        machine.close()
