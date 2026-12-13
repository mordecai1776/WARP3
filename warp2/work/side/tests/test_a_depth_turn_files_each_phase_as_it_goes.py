# WARP3/warp2/work/side/tests/test_a_depth_turn_files_each_phase_as_it_goes.py
#
# ============================================================================
#  Pathway   : WARP3/warp2/work/side/tests/test_a_depth_turn_files_each_phase_as_it_goes.py
#  Used by   : pytest; CHECK_FIXES.bat.
#  Uses      : warp2/work/side/depth_lessons.py, warp2/work/side/depth_rounds.py,
#              warp2/work/side/tests/test_depth_lessons.py (FakeHub, _init), projects/behemoth_eye/eye/warp_pictures.py,
#              projects/behemoth_eye/eye/relations/spilled.py.
#  Description:
#    A depth turn writes one line per phase to state/visual_learning/depth_rounds.jsonl as it goes - loaded, each
#    frame's lesson, each save - with the node count, every relation table's shape and bytes, the frame's bytes,
#    the process memory, and what it cannot carry. A spilled table's size is read without bringing it back.
#  Asked by Codex 873 (carried by Muse 3576), not Andrew's word. BUILD_LOG 2883.
#  User intention (Andrew, 2026-12-03 16:03): "anything we can do to make thing better".
# ============================================================================
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import torch

ROOT = Path(__file__).resolve().parents[4]
for extra in (ROOT, ROOT / "projects", Path(__file__).resolve().parent):
    sys.path.insert(0, str(extra))

from test_depth_lessons import FakeHub, _init  # noqa: E402


def _turn(tmp_path, monkeypatch) -> list:
    """Intention: one real depth turn on a small Eye; the phase lines it wrote."""
    from warp2.ask import depth_frames
    from warp2.work.side import depth_lessons
    from behemoth_eye.eye.warp_pictures import EyePictures
    hub = FakeHub()
    monkeypatch.setattr(depth_frames.HypersimFrames, "__init__", lambda self, state, get=None, fetch=None: _init(self, state, hub))
    model = EyePictures(tmp_path / "state", device="cpu")

    class Learning:
        """Intention: the picture model the step asks for, the small Eye made here."""

        def __init__(self, root, state):
            """Intention: nothing to load; the model is made above."""

        def _model(self):
            """Intention: the small Eye."""
            return model

    import warp2.ask.visual as visual
    monkeypatch.setattr(visual, "VisualLearning", Learning)
    depth_lessons.DepthLessonsStep(SimpleNamespace(root=ROOT, state=tmp_path / "state")).body()
    path = tmp_path / "state" / "visual_learning" / "depth_rounds.jsonl"
    assert path.exists(), "the depth turn wrote no phase lines"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_each_phase_is_written_with_nodes_tables_frame_and_memory(tmp_path, monkeypatch):
    """Intention: loaded comes first, a lesson's line carries its frame's bytes, the saves follow; every line has
    the pid, the round, node counts, tables, memory keys and the named gaps."""
    lines = _turn(tmp_path, monkeypatch)
    phases = [line["phase"] for line in lines]
    assert phases[0] == "loaded", phases
    assert any(p in ("train", "train_again") for p in phases), phases
    assert "save_depth" in phases, phases
    lesson = next(line for line in lines if line["phase"] in ("train", "train_again"))
    assert lesson["frame_bytes"] > 0, lesson
    for line in lines:
        for key in ("pid", "round", "concept_nodes", "action_nodes", "tables", "tables_bytes", "private_mb",
                    "peak_private_mb", "not_carried"):
            assert key in line, (key, line)
        assert "exit_code" in line["not_carried"]


def test_a_spilled_tables_size_is_read_without_bringing_it_back(tmp_path, monkeypatch):
    """Intention: sizes() of a spilled set says each table's shape and bytes, not in memory, and leaves it spilled."""
    from behemoth_eye.eye.relations import spilled
    monkeypatch.setattr(spilled, "spill_folder", lambda: tmp_path)
    monkeypatch.setattr(spilled, "disk_has_room", lambda needed: True)
    tables = spilled.SpilledTables({"ii": torch.zeros(30, 30), "c": torch.zeros(30, 30)})
    assert tables.spill() > 0
    sizes = {s["name"]: s for s in tables.sizes()}
    assert sizes["ii"]["shape"] == [30, 30] and sizes["ii"]["bytes"] == 30 * 30 * 4
    assert sizes["ii"]["in_memory"] is False
    assert tables.spilled(), "reading the sizes brought the tables back"
